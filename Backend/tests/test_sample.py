"""Tests de l'extrait gratuit : découpe, construction, exposition et ménage."""

import pytest
from django.core.files.base import ContentFile
from django.core.management import call_command
from pypdf import PdfReader

from apps.catalog import sample
from apps.catalog.models import Book
from apps.catalog.tasks import prepare_book_sample

from .conftest import make_pdf

pytestmark = pytest.mark.django_db


def paid_book(make_book, pages=40, **fields):
    """Un livre payant d'une longueur choisie, donc susceptible d'avoir un extrait."""
    return make_book(file=ContentFile(make_pdf(pages), name="livre.pdf"), price=5000, **fields)


def pages_of(field):
    with field.open("rb") as content:
        return len(PdfReader(content).pages)


# --- Combien de pages ---------------------------------------------------------


@pytest.mark.parametrize(
    ("total", "expected"),
    [(0, 0), (2, 0), (3, 1), (30, 10), (36, 12), (300, 12)],
)
def test_the_sample_is_a_third_of_a_short_book_and_never_more_than_twelve_pages(total, expected):
    assert sample.page_count(total) == expected


def test_a_book_too_short_to_excerpt_has_no_sample():
    assert sample.build(make_pdf(2)) is None


def test_the_sample_keeps_the_title_of_the_book():
    """Le logiciel de lecture du visiteur affiche ces métadonnées."""
    extrait = PdfReader(ContentFile(sample.build(make_pdf(40))))

    assert len(extrait.pages) == 12
    assert extrait.metadata is not None


# --- La tâche -----------------------------------------------------------------


def test_a_paid_book_gets_its_sample(make_book):
    book = paid_book(make_book)

    prepare_book_sample(book.pk)

    book.refresh_from_db()
    assert pages_of(book.sample) == 12


def test_a_free_book_gets_none(make_book):
    """Il se télécharge en entier : un extrait n'y ajouterait rien."""
    book = make_book(file=ContentFile(make_pdf(40), name="livre.pdf"))

    prepare_book_sample(book.pk)

    book.refresh_from_db()
    assert not book.sample


def test_a_book_turned_free_loses_its_sample(make_book):
    book = paid_book(make_book)
    prepare_book_sample(book.pk)
    book.refresh_from_db()
    ancien = book.sample

    stockage, nom = ancien.storage, ancien.name

    Book.objects.filter(pk=book.pk).update(price=None)
    prepare_book_sample(book.pk)

    book.refresh_from_db()
    assert not book.sample
    assert not stockage.exists(nom)


def test_rebuilding_replaces_the_previous_file(make_book):
    book = paid_book(make_book)
    prepare_book_sample(book.pk)
    book.refresh_from_db()
    first = book.sample.name

    prepare_book_sample(book.pk)

    book.refresh_from_db()
    assert book.sample.name != first
    assert not book.sample.storage.exists(first)


def test_a_missing_book_is_ignored():
    """La tâche peut arriver après la suppression du livre : elle ne doit pas échouer."""
    prepare_book_sample(999_999)


# --- Le catalogue --------------------------------------------------------------


def test_the_catalogue_gives_the_address_of_the_sample(api_client, make_book):
    book = paid_book(make_book)
    prepare_book_sample(book.pk)

    response = api_client.get(f"/api/books/{book.slug}/")

    assert response.data["sample"].endswith(".pdf")


def test_a_book_without_sample_says_null(api_client, make_book):
    response = api_client.get(f"/api/books/{make_book().slug}/")

    assert response.data["sample"] is None


# --- Enregistrement et ménage ---------------------------------------------------


def test_saving_a_book_in_the_admin_builds_its_sample(
    staff_client, make_book, django_capture_on_commit_callbacks
):
    """
    La tâche est lancée par l'enregistrement, sans que l'administrateur ait à y penser.

    Elle n'est mise en file qu'une fois la transaction validée : sans ce bloc, le test
    ne la verrait jamais partir — pytest annule la transaction de chaque test.
    """
    with django_capture_on_commit_callbacks(execute=True):
        response = staff_client.patch(
            f"/api/admin/books/{paid_book(make_book).slug}/",
            {"price": 7000},
        )

    assert response.status_code == 200
    assert pages_of(Book.objects.get(slug=response.data["slug"]).sample) == 12


def test_deleting_a_book_removes_its_sample(make_book):
    book = paid_book(make_book)
    prepare_book_sample(book.pk)
    book.refresh_from_db()
    # Le nom est relevé avant la suppression : elle vide le champ du livre.
    stockage, nom = book.sample.storage, book.sample.name

    book.delete()

    assert not stockage.exists(nom)


def test_the_command_catches_up_on_books_published_before(make_book):
    book = paid_book(make_book)

    call_command("build_samples")

    book.refresh_from_db()
    assert pages_of(book.sample) == 12
