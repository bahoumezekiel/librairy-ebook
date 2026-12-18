"""Tests de la relance des commandes restées sans paiement."""

from datetime import timedelta

import pytest
from django.core import mail
from django.utils import timezone

from apps.orders.models import Order
from apps.orders.tasks import remind_abandoned_orders, send_order_reminder

pytestmark = pytest.mark.django_db


@pytest.fixture
def book(make_book):
    return make_book(title="Sécurité des réseaux", price=5000)


@pytest.fixture
def pending(user, book):
    return Order.objects.create(user=user, book=book, amount=5000)


def aged(order, hours):
    """Vieillit une commande : `created_at` est posé par la base à la création."""
    Order.objects.filter(pk=order.pk).update(created_at=timezone.now() - timedelta(hours=hours))
    return order


# --- Quand la relance part --------------------------------------------------------


def test_a_forgotten_order_is_followed_up(pending):
    aged(pending, hours=3)

    remind_abandoned_orders()

    assert len(mail.outbox) == 1
    pending.refresh_from_db()
    assert pending.reminded_at is not None


def test_the_message_carries_what_the_client_needs(pending):
    aged(pending, hours=3)

    remind_abandoned_orders()

    corps = mail.outbox[0].body
    assert "Sécurité des réseaux" in corps
    assert "5\u00a0000 FCFA" in corps
    assert "/livres/securite-des-reseaux" in corps
    assert mail.outbox[0].to == [pending.user.email]


# --- Quand elle ne part pas -------------------------------------------------------


def test_an_order_placed_a_moment_ago_is_left_alone(pending):
    """Le client est peut-être encore devant son téléphone."""
    aged(pending, hours=1)

    remind_abandoned_orders()

    assert mail.outbox == []


def test_a_client_is_never_written_to_twice(pending):
    aged(pending, hours=3)

    remind_abandoned_orders()
    remind_abandoned_orders()

    assert len(mail.outbox) == 1


@pytest.mark.parametrize("status", [Order.Status.PAID, Order.Status.FAILED, Order.Status.CANCELLED])
def test_only_an_order_still_waiting_is_followed_up(pending, status):
    aged(pending, hours=3)
    Order.objects.filter(pk=pending.pk).update(status=status)

    remind_abandoned_orders()

    assert mail.outbox == []


def test_a_closed_order_is_too_late_to_rescue(pending):
    """Au-delà de deux jours la commande expire : la relance n'aurait rien à reprendre."""
    aged(pending, hours=50)

    remind_abandoned_orders()

    assert mail.outbox == []


def test_a_client_who_already_owns_the_book_is_spared(pending, user, book, make_purchase):
    """Il a pu l'acheter depuis, par une autre commande."""
    aged(pending, hours=3)
    make_purchase(user, book)

    remind_abandoned_orders()

    assert mail.outbox == []


# --- L'envoi lui-même --------------------------------------------------------------


def test_an_order_paid_between_the_queue_and_the_send_is_dropped(pending):
    """La tâche est relancée en cas d'échec : l'état est revérifié à chaque tentative."""
    Order.objects.filter(pk=pending.pk).update(status=Order.Status.PAID)

    send_order_reminder(pending.pk)

    assert mail.outbox == []


def test_a_deleted_order_does_not_break_the_send():
    send_order_reminder("00000000-0000-0000-0000-000000000000")

    assert mail.outbox == []
