"""Mise en forme commune aux messages adressés aux clients."""


def money(amount):
    """Montant en francs CFA, avec une espace tous les trois chiffres : « 5 000 »."""
    return f"{amount:,}".replace(",", "\u00a0")
