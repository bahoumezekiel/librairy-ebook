"""
Aperçus de partage, à l'usage des robots d'aperçu.

WhatsApp, Facebook ou LinkedIn n'exécutent pas JavaScript : collée dans une conversation,
une adresse du site ne montrerait ni titre, ni couverture, ni prix — juste l'adresse nue.
Nginx dirige donc ces seuls robots vers les vues ci-dessous, qui rendent une page légère
portant les balises Open Graph. Un visiteur, lui, reçoit l'application comme d'habitude.

Le contenu annoncé est celui de la page réelle : même titre, même couverture, même prix.
Promettre autre chose que ce que le lecteur trouvera serait une tromperie, et les robots
qui la détectent cessent d'afficher les aperçus du domaine.
"""

from django.conf import settings
from django.shortcuts import get_object_or_404, render
from django.utils.text import Truncator
from django.views.decorators.cache import cache_control

from config.formats import money

from .models import Book

# Au-delà, WhatsApp et Facebook coupent la description eux-mêmes, souvent en plein mot.
DESCRIPTION_LENGTH = 200

# Une heure : assez pour absorber une adresse partagée dans un groupe sans réinterroger la
# base à chaque membre, assez peu pour qu'un prix corrigé soit repris le jour même.
CACHE_SECONDS = 3600


def _absolute(path):
    """Adresse complète : les robots d'aperçu refusent les adresses relatives."""
    return f"{settings.FRONTEND_URL.rstrip('/')}{path}"


def _price_label(book):
    """« Gratuit », ou le prix réellement demandé, promotion comprise."""
    return "Gratuit" if book.is_free else f"{money(book.effective_price)} FCFA"


@cache_control(public=True, max_age=CACHE_SECONDS)
def site_preview(request):
    """Aperçu de la plateforme, pour une adresse partagée sans livre précis."""
    return render(
        request,
        "catalog/share.html",
        {
            "title": "FasoLib — la bibliothèque numérique du Burkina Faso",
            "description": (
                "Des livres techniques en data, cybersécurité et développement, "
                "achetés en mobile money et lisibles même sans connexion."
            ),
            "url": _absolute("/"),
            "image": _absolute("/icons/icon-512.png"),
            "og_type": "website",
        },
    )


@cache_control(public=True, max_age=CACHE_SECONDS)
def book_preview(request, slug):
    """Aperçu d'un livre publié : couverture, titre, auteur et prix."""
    book = get_object_or_404(Book, slug=slug, is_published=True)
    return render(
        request,
        "catalog/share.html",
        {
            "title": f"{book.title} — {book.author}",
            "description": (
                f"{_price_label(book)} · {Truncator(book.description).chars(DESCRIPTION_LENGTH)}"
            ),
            "url": _absolute(f"/livres/{book.slug}"),
            "image": book.cover.url,
            "og_type": "book",
        },
    )
