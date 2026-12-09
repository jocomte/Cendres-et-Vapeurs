"""baseline : schéma créé par database/mysql/schema.sql

Le schéma de référence de l'équipe (tables, contraintes, triggers, procédure enforce_min_role)
est chargé par MySQL au premier `docker compose up`. Cette révision ne crée rien : elle sert de
point de départ. Sur une base déjà initialisée : `alembic stamp head`, puis
`alembic revision --autogenerate -m "..."` pour les évolutions suivantes.

Revision ID: 0001
Revises:
"""

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
