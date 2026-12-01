"""Données de départ (reprises du front). Lancer : python -m app.db.seed  — idempotent."""
from datetime import date, time

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import ActivityLog, CalendarEvent, Product, PromoCode

PRODUCTS = [
    ("Masque filtrant au charbon", "Survie", "Double cartouche, joint en cuir huilé. Tient 40 heures de brume soufrée.", 48, 14),
    ("Bidon d'eau purifiée 5 L", "Vivres", "Filtrée trois fois à la chaudière centrale, scellée à la cire.", 22, 60),
    ("Engrenage de laiton n°7", "Mécanique", "48 dents usinées à la main. Compatible pompes de la Guilde.", 15, 120),
    ("Lampe à huile de schiste", "Éclairage", "Verre trempé, mèche réglable, 9 heures d'autonomie.", 34, 22),
    ("Bobine de fil de cuivre", "Mécanique", "50 mètres gainés de toile. Monnaie d'échange courante.", 19, 45),
    ("Ration lyophilisée", "Vivres", "Lentilles et lichen fumé. Se conserve un hiver entier.", 9, 200),
    ("Valve de surpression", "Mécanique", "Tarée à 6 bars. Empêche votre chaudière de vous emporter.", 57, 6),
    ("Graines de lichen azuré", "Culture", "Pousse sans soleil. Sachet de 200 graines.", 6, 80),
]
PROMOS = [("VAPEUR10", "pct", 10), ("CUIVRE5", "abs", 5), ("CONSEIL20", "pct", 20)]
KINDS = {  # type -> (titre, heure)
    "rav": ("Ravitaillement — convoi nord", time(7)), "mnt": ("Maintenance de la chaudière B", time(10)),
    "cvf": ("Couvre-feu renforcé", time(21)), "cns": ("Séance du Grand Conseil", time(15)),
    "alr": ("Exercice d'alerte soufre", time(18)), "fil": ("Inspection des filtres à air", time(9)),
}
EVENTS = {2: ["rav"], 3: ["mnt"], 6: ["cvf"], 7: ["cvf"], 9: ["rav", "fil"], 12: ["mnt", "cns", "alr"], 13: ["cvf"],
          14: ["cvf"], 16: ["rav"], 17: ["mnt"], 19: ["alr", "fil", "mnt"], 20: ["cvf"], 21: ["cvf"], 23: ["rav", "fil"],
          24: ["mnt"], 26: ["cns", "rav", "alr", "mnt"], 27: ["cvf"], 28: ["cvf"]}


def seed() -> None:
    with SessionLocal() as db:
        if not db.scalar(select(Product.id).limit(1)):
            db.add_all(Product(name=n, category=c, description=d, base_price=p, current_price=p,
                               previous_price=p, stock=s) for n, c, d, p, s in PRODUCTS)
        if not db.scalar(select(PromoCode.id).limit(1)):
            db.add_all(PromoCode(code=c, type=t, value=v) for c, t, v in PROMOS)
        if not db.scalar(select(CalendarEvent.id).limit(1)):
            for d, kinds in EVENTS.items():
                for k in kinds:
                    db.add(CalendarEvent(day=date(2026, 2, d), kind=k, title=KINDS[k][0], at=KINDS[k][1]))
        if not db.scalar(select(ActivityLog.id).limit(1)):
            db.add(ActivityLog(actor="Système", text="Le comptoir ouvre ses portes.", kind="info"))
        db.commit()
    print("Seed terminé.")


if __name__ == "__main__":
    seed()
