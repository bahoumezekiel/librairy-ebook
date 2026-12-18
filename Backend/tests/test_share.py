"""Tests des aperçus de partage servis aux robots (WhatsApp, Facebook, LinkedIn)."""

import pytest
from django.urls import reverse

pytestmark = pytest.mark.django_db


def meta(html, prop):
    """Contenu d'une balise Open Graph, tel qu'il part vers le robot."""
    marqueur = f'property="{prop}" content="'
    debut = html.index(marqueur) + len(marqueur)
    return html[debut : html.index('"', debut)]


# --- Aperçu d'un livre --------------------------------------------------------


def test_a_shared_book_carries_its_cover_and_price(client, make_book):
    book = make_book(title="Réseaux en pratique", author="Awa Traoré", price=5000)

    response = client.get(f"/livres/{book.slug}")
    html = response.content.decode()

    assert response.status_code == 200
    assert meta(html, "og:title") == "Réseaux en pratique — Awa Traoré"
    assert meta(html, "og:image") == book.cover.url
    assert meta(html, "og:url").endswith(f"/livres/{book.slug}")
    # Espace insécable entre les milliers, comme sur le site : un prix ne se coupe pas.
    assert meta(html, "og:description").startswith("5\u00a0000 FCFA · ")


def test_a_free_book_says_so(client, make_book):
    response = client.get(f"/livres/{make_book().slug}")

    assert meta(response.content.decode(), "og:description").startswith("Gratuit · ")


def test_a_trailing_slash_is_accepted(client, make_book):
    """Les robots normalisent parfois l'adresse partagée en y ajoutant une barre."""
    assert client.get(f"/livres/{make_book().slug}/").status_code == 200


def test_an_unpublished_book_has_no_preview(client, make_book):
    book = make_book(is_published=False)

    assert client.get(f"/livres/{book.slug}").status_code == 404


def test_an_unknown_book_has_no_preview(client):
    assert client.get("/livres/livre-qui-nexiste-pas").status_code == 404


def test_a_long_description_is_cut_before_the_robot_cuts_it(client, make_book):
    book = make_book(description="Le réseau. " * 100)

    description = meta(client.get(f"/livres/{book.slug}").content.decode(), "og:description")

    assert description.endswith("…")
    assert len(description) < 250


def test_a_title_cannot_break_out_of_the_attribute(client, make_book):
    """Une apostrophe ou un guillemet dans un titre ne doit pas déborder de la balise."""
    book = make_book(title='Le "grand" livre <b>', author="Awa")

    html = client.get(f"/livres/{book.slug}").content.decode()

    assert '"grand"' not in html
    assert "<b>" not in html
    assert meta(html, "og:title") == "Le &quot;grand&quot; livre &lt;b&gt; — Awa"


# --- Aperçu du site ------------------------------------------------------------


def test_the_site_itself_has_a_preview(client):
    html = client.get(reverse("site-preview")).content.decode()

    assert meta(html, "og:title").startswith("FasoLib")
    assert meta(html, "og:image").startswith("http")
    assert meta(html, "og:type") == "website"


def test_previews_are_cacheable(client, make_book):
    """Une adresse partagée dans un groupe est demandée autant de fois qu'il a de membres."""
    response = client.get(f"/livres/{make_book().slug}")

    assert "max-age=3600" in response.headers["Cache-Control"]
