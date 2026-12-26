"""
Set up the catalog's real section taxonomy: Pittura, Arti applicate, Film — matching the
editor's "Istruzioni all'uso" for volume 1 (Dec 2026 realignment; replaces an earlier
5-category Pittura/Disegno/Scultura/Arti applicate/Cinema attempt, which replaced the
placeholder "Dipinti"/"Opere su carta" categories seed_demo.py created early on, before any
real classification scheme was settled).

Usage:
    python manage.py setup_categorie

Safe to re-run: every category is get_or_create'd by slug. Existing works keep whatever
tipo_opera they're already assigned — this command only makes sure the three real categories
exist and are visible in the public nav, deactivates the retired disegno/scultura/cinema
categories (reassigning works off them is still a one-off data decision, not something this
command does blindly — see the warning below), and keeps "Da classificare" (the import's
default holding bucket for anything not yet reviewed) out of the public nav without deleting
it, since works may still be pointing at it.
"""
from django.core.management.base import BaseCommand

from catalogo.models import TipoOpera

CATEGORIE = [
    ("pittura", "Pittura", 1),
    ("arti-applicate", "Arti applicate", 2),
    ("film", "Film", 3),
]
RETIRED = ("disegno", "scultura", "cinema")


class Command(BaseCommand):
    help = "Creates/updates the real TipoOpera section taxonomy and hides 'Da classificare' from the public nav."

    def handle(self, *args, **options):
        for slug, nome, ordine in CATEGORIE:
            obj, created = TipoOpera.objects.update_or_create(
                slug=slug, defaults={"nome": nome, "ordine": ordine, "attivo": True},
            )
            self.stdout.write(f"{'creata' if created else 'aggiornata'}: {obj.nome} ({obj.slug})")

        da_classificare, _ = TipoOpera.objects.get_or_create(
            slug="da-classificare", defaults={"nome": "Da classificare", "ordine": 999},
        )
        if da_classificare.attivo:
            da_classificare.attivo = False
            da_classificare.save(update_fields=["attivo"])
            self.stdout.write("'Da classificare' nascosta dalla navigazione pubblica (resta visibile/assegnabile in admin).")

        for old_slug in ("dipinti", "opere-su-carta", *RETIRED):
            old = TipoOpera.objects.filter(slug=old_slug).first()
            if old is None:
                continue
            if old.attivo:
                old.attivo = False
                old.save(update_fields=["attivo"])
                self.stdout.write(f"'{old.nome}' ({old_slug}) disattivata (categoria superata).")
            if old.opere.exists():
                self.stdout.write(self.style.WARNING(
                    f"Attenzione: '{old.nome}' ({old_slug}) ha ancora {old.opere.count()} opere assegnate — "
                    f"riassegnale a una delle nuove categorie da /admin/."
                ))
