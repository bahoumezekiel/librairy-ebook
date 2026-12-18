"""
Construit les extraits gratuits manquants.

À lancer une fois, après la mise en place de la fonction : les livres déjà en ligne n'ont
pas d'extrait, et rien ne les fait repasser par l'administration. Ensuite, chaque
enregistrement s'en charge tout seul.
"""

from django.core.management.base import BaseCommand

from apps.catalog.models import Book
from apps.catalog.tasks import prepare_book_sample


class Command(BaseCommand):
    help = "Met en file la construction de l'extrait des livres payants qui n'en ont pas."

    def handle(self, *args, **options):
        pending = list(
            Book.objects.filter(sample="", price__isnull=False, format=Book.Format.PDF)
            .order_by("pk")
            .values_list("pk", flat=True)
        )
        for pk in pending:
            prepare_book_sample.delay(pk)
        self.stdout.write(
            f"{len(pending)} extrait(s) demandé(s) — leur construction revient au worker."
        )
