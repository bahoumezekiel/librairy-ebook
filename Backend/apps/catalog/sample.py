"""
Extrait gratuit : les premières pages d'un livre payant.

Un lecteur qui peut juger du style et du niveau achète ; un lecteur à qui l'on ne montre
qu'une couverture hésite. L'extrait est donc public, et rangé avec les couvertures.

Il est volontairement court. Au-delà, l'extrait remplace le livre au lieu de le vendre.
"""

from io import BytesIO

from pypdf import PdfReader, PdfWriter

# Assez pour juger d'un livre, trop peu pour se passer de l'acheter.
MAX_PAGES = 12

# Et jamais plus du tiers d'un livre court : douze pages sur trente, c'est déjà le lire.
FRACTION = 3


def page_count(total):
    """Nombre de pages de l'extrait ; zéro si le livre est trop court pour en tirer un."""
    return min(MAX_PAGES, total // FRACTION)


def build(content):
    """Renvoie les premières pages d'un PDF, ou `None` s'il est trop court pour un extrait."""
    reader = PdfReader(BytesIO(content))
    pages = page_count(len(reader.pages))
    if not pages:
        return None

    writer = PdfWriter()
    for page in reader.pages[:pages]:
        writer.add_page(page)
    # Titre et auteur suivent l'extrait : c'est ce qu'affichera le logiciel de lecture
    # du visiteur, et ce qu'il retrouvera s'il enregistre le fichier.
    writer.add_metadata(reader.metadata or {})

    extrait = BytesIO()
    writer.write(extrait)
    return extrait.getvalue()
