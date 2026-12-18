"""
Tâches Celery des commandes.

Traitement des notifications, rattrapage des paiements en attente, et relance des
commandes restées sans paiement.
"""

from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.core.mail import EmailMessage
from django.db.models import Exists, OuterRef
from django.utils import timezone

from apps.library.models import Purchase
from config.formats import money

from .gateway import GatewayError
from .models import Order, Payment, WebhookEvent
from .services import sync_payment

# Délai laissé à la notification avant que la tâche de rattrapage n'interroge Genius Pay.
PENDING_GRACE = timedelta(minutes=5)
# Au-delà, une commande toujours en attente est considérée comme abandonnée. Elle reste
# payable si le prestataire confirme plus tard le paiement (voir `sync_payment`).
ORDER_TIMEOUT = timedelta(hours=48)

# Délai avant de relancer une commande sans paiement : assez long pour ne pas bousculer un
# client encore devant son téléphone, assez court pour qu'il se souvienne de son achat.
REMINDER_DELAY = timedelta(hours=2)

REMINDER_SUBJECT = "FasoLib – votre commande vous attend"

REMINDER_BODY = """Bonjour {prenom},

Votre commande du livre « {titre} » n'a pas été réglée.
Elle vous attend encore : reprenez-la en suivant ce lien.

{lien}

Montant : {montant} FCFA

Si vous avez changé d'avis, ignorez simplement ce message — nous ne vous
écrirons pas une seconde fois à ce sujet.

L'équipe FasoLib
"""


@shared_task(autoretry_for=(GatewayError,), retry_backoff=True, max_retries=5)
def process_webhook_event(event_pk, reference):
    """Traite une notification : relit le paiement concerné, puis marque l'événement traité."""
    payment = Payment.objects.filter(reference=reference).first()
    if payment:
        sync_payment(payment)
    WebhookEvent.objects.filter(pk=event_pk).update(processed_at=timezone.now())


@shared_task
def sync_pending_payments():
    """
    Rattrape les notifications perdues en relisant les paiements restés en attente,
    puis clôt les commandes abandonnées, qui ne sont plus interrogées ensuite.
    """
    now = timezone.now()
    stale = Payment.objects.filter(
        order__status=Order.Status.PENDING, order__created_at__lt=now - PENDING_GRACE
    )
    for payment in stale:
        try:
            sync_payment(payment)
        except GatewayError:
            continue  # déjà journalisé par la passerelle ; nouvel essai au prochain passage
    Order.objects.filter(status=Order.Status.PENDING, created_at__lt=now - ORDER_TIMEOUT).update(
        status=Order.Status.EXPIRED
    )


@shared_task
def remind_abandoned_orders():
    """
    Relance, une fois et une seule, les commandes restées sans paiement.

    Rien ne part vers un client qui possède déjà le livre : il a pu l'acheter depuis, par
    une autre commande. Rien ne part non plus pour une commande déjà close, qu'une
    relance n'aurait aucun moyen de reprendre.
    """
    now = timezone.now()
    forgotten = Order.objects.filter(
        status=Order.Status.PENDING,
        reminded_at__isnull=True,
        created_at__lt=now - REMINDER_DELAY,
        created_at__gt=now - ORDER_TIMEOUT,
    ).filter(~Exists(Purchase.objects.filter(user=OuterRef("user"), book=OuterRef("book"))))

    for order_pk in forgotten.values_list("pk", flat=True):
        # L'horodatage fait office de verrou : posé avant l'envoi, et seulement s'il
        # était vide, il garantit qu'aucun second passage n'écrira au même client.
        if Order.objects.filter(pk=order_pk, reminded_at__isnull=True).update(reminded_at=now):
            send_order_reminder.delay(order_pk)


@shared_task(autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def send_order_reminder(order_pk):
    """
    Écrit au client pour lui rappeler sa commande.

    L'état est revérifié à l'envoi : entre la mise en file et la tentative — nouvel essai
    compris — le paiement a pu aboutir, et la relance n'aurait plus lieu d'être.
    """
    order = Order.objects.select_related("user", "book").filter(pk=order_pk).first()
    if order is None or order.status != Order.Status.PENDING:
        return
    EmailMessage(
        subject=REMINDER_SUBJECT,
        body=REMINDER_BODY.format(
            prenom=order.user.first_name,
            titre=order.book.title,
            lien=f"{settings.FRONTEND_URL}/livres/{order.book.slug}",
            montant=money(order.amount),
        ),
        to=[order.user.email],
    ).send()
