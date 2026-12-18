"""
Tests des promotions.

Le fil conducteur : le prix barré est un prix réellement pratiqué, et le client paie
exactement ce qui lui est annoncé.
"""

from datetime import timedelta

import pytest
from django.db import IntegrityError
from django.utils import timezone

from apps.catalog.models import Book
from apps.catalog.validators import MIN_PRICE
from apps.orders.models import Order

pytestmark = pytest.mark.django_db

DEMAIN = timezone.now() + timedelta(days=1)
HIER = timezone.now() - timedelta(days=1)


def en_promo(make_book, price=5000, promo=3500, fin=None, **fields):
    return make_book(price=price, promo_price=promo, promo_ends_at=fin or DEMAIN, **fields)


# --- Le modèle ----------------------------------------------------------------


def test_a_book_without_promotion_is_charged_its_price(make_book):
    book = make_book(price=5000)

    assert book.is_on_sale is False
    assert book.effective_price == 5000


def test_a_running_promotion_sets_the_price(make_book):
    book = en_promo(make_book)

    assert book.is_on_sale is True
    assert book.effective_price == 3500


def test_an_expired_promotion_is_forgotten(make_book):
    """Rien à nettoyer : la date suffit, et le prix habituel redevient le prix."""
    book = en_promo(make_book, fin=HIER)

    assert book.is_on_sale is False
    assert book.effective_price == 5000


# --- La base de données refuse une promotion bancale ---------------------------


@pytest.mark.parametrize(
    "fields",
    [
        {"promo_price": 3500, "promo_ends_at": None},
        {"promo_price": None, "promo_ends_at": DEMAIN},
        {"promo_price": 5000, "promo_ends_at": DEMAIN},
        {"promo_price": 6000, "promo_ends_at": DEMAIN},
    ],
    ids=["sans date", "sans prix", "prix égal", "prix supérieur"],
)
def test_the_database_refuses_an_incomplete_promotion(make_book, fields):
    with pytest.raises(IntegrityError):
        make_book(price=5000, **fields)


# --- L'administration ----------------------------------------------------------


def test_an_administrator_sets_a_promotion(staff_client, make_book):
    book = make_book(price=5000)

    response = staff_client.patch(
        f"/api/admin/books/{book.slug}/",
        {"promo_price": 3500, "promo_ends_at": DEMAIN.isoformat()},
    )

    assert response.status_code == 200
    assert Book.objects.get(pk=book.pk).effective_price == 3500


@pytest.mark.parametrize(
    ("payload", "champ"),
    [
        ({"promo_price": 3500}, "promo_price"),
        ({"promo_ends_at": DEMAIN.isoformat()}, "promo_price"),
        ({"promo_price": 5000, "promo_ends_at": DEMAIN.isoformat()}, "promo_price"),
        ({"promo_price": MIN_PRICE - 1, "promo_ends_at": DEMAIN.isoformat()}, "promo_price"),
        ({"promo_price": 3500, "promo_ends_at": HIER.isoformat()}, "promo_ends_at"),
    ],
    ids=["sans date", "sans prix", "pas moins cher", "sous le minimum", "déjà finie"],
)
def test_an_impossible_promotion_is_refused_with_a_reason(staff_client, make_book, payload, champ):
    book = make_book(price=5000)

    response = staff_client.patch(f"/api/admin/books/{book.slug}/", payload)

    assert response.status_code == 400
    assert champ in response.data["errors"]


def test_a_free_book_cannot_be_on_sale(staff_client, make_book):
    response = staff_client.patch(
        f"/api/admin/books/{make_book().slug}/",
        {"promo_price": 3500, "promo_ends_at": DEMAIN.isoformat()},
    )

    assert response.status_code == 400


def test_lowering_the_price_under_a_running_promotion_is_refused(staff_client, make_book):
    """Le contrôle porte sur l'état qu'aura le livre, et non sur le seul champ envoyé."""
    book = en_promo(make_book)

    response = staff_client.patch(f"/api/admin/books/{book.slug}/", {"price": 3000})

    assert response.status_code == 400
    assert "promo_price" in response.data["errors"]


# --- Le catalogue ---------------------------------------------------------------


def test_the_catalogue_announces_a_running_promotion(api_client, make_book):
    book = en_promo(make_book)

    promo = api_client.get(f"/api/books/{book.slug}/").data["promo"]

    assert promo["price"] == 3500
    assert promo["ends_at"] is not None


@pytest.mark.parametrize(
    "fields", [{}, {"promo_price": 3500, "promo_ends_at": HIER}], ids=["sans promo", "promo finie"]
)
def test_the_catalogue_announces_nothing_else(api_client, make_book, fields):
    book = make_book(price=5000, **fields)

    response = api_client.get(f"/api/books/{book.slug}/")

    assert response.data["promo"] is None
    assert response.data["price"] == 5000


def test_sorting_by_price_follows_the_promotion(api_client, make_book):
    en_promo(make_book, title="Remisé", price=9000, promo=1000)
    make_book(title="Petit prix", price=2000)

    listed = api_client.get("/api/books/?sort=price_asc").data["results"]

    assert [book["title"] for book in listed] == ["Remisé", "Petit prix"]


# --- Le paiement ------------------------------------------------------------------


def test_the_client_is_charged_the_promotional_price(user_client, make_book, fake_gateway):
    book = en_promo(make_book)

    response = user_client.post("/api/orders/", {"book": book.slug})

    assert response.status_code == 201
    assert response.data["amount"] == 3500


def test_a_promotion_that_ends_mid_payment_does_not_change_the_amount(
    user_client, make_book, fake_gateway
):
    """Le montant est figé à la commande : c'est lui que le prestataire confirmera."""
    book = en_promo(make_book)
    user_client.post("/api/orders/", {"book": book.slug})

    Book.objects.filter(pk=book.pk).update(promo_ends_at=HIER)

    assert Order.objects.get(book=book).amount == 3500
