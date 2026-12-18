"""Tâche du catalogue : l'extrait gratuit d'un livre payant."""

import logging

from celery import shared_task
from django.core.files.base import ContentFile

from . import sample
from .models import Book

logger = logging.getLogger(__name__)


def _content(book):
    """L'extrait que ce livre doit publier, ou `None` s'il ne doit pas en avoir."""
    # Un livre gratuit se télécharge en entier : un extrait n'y ajouterait rien. L'EPUB
    # attend son tour : en tirer un extrait lisible demande de reconstruire l'archive.
    if book.is_free or book.format != Book.Format.PDF:
        return None
    with book.file.open("rb") as source:
        return sample.build(source.read())


@shared_task(autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def prepare_book_sample(book_pk):
    """
    Construit, remplace ou retire l'extrait d'un livre, selon ce qu'il est devenu.

    Lancée après tout enregistrement qui peut changer la donne : création, nouveau
    fichier, passage de gratuit à payant ou l'inverse. Elle peut être relancée sans
    risque — elle reconstruit d'abord, et ne retire l'ancien fichier qu'ensuite.
    """
    book = Book.objects.filter(pk=book_pk).first()
    if book is None:
        return

    previous = book.sample.name
    content = _content(book)
    if content is None:
        book.sample = ""
    else:
        book.sample.save("extrait.pdf", ContentFile(content), save=False)

    # Une seule colonne est écrite : une modification faite au même moment dans
    # l'administration n'est pas écrasée par cette tâche.
    Book.objects.filter(pk=book_pk).update(sample=book.sample.name)

    if previous and previous != book.sample.name:
        try:
            book.sample.storage.delete(previous)
        except Exception:  # noqa: BLE001 - stockage indisponible, quelle que soit l'erreur
            # L'extrait à jour est déjà en ligne : l'ancien fichier resté en place ne
            # justifie pas de faire échouer la tâche.
            logger.warning("Ancien extrait « %s » non supprimé du stockage", previous)
