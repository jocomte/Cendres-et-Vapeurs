from enum import IntEnum


class Role(IntEnum):
    """Niveaux d'accès numériques (= colonne roles.level de la base MySQL)."""
    INVITE = 0   # lecture seule
    USER = 1     # achat, vote, notes de quart
    EDITOR = 2   # gestion du catalogue, télégraphe
    ADMIN = 3    # contrôle total


# Codes de la table `roles` (database/mysql/schema.sql)
ROLE_BY_NAME = {"invite": Role.INVITE, "user": Role.USER, "editor": Role.EDITOR, "admin": Role.ADMIN}
# Identifiants de la table `roles` (database/mysql/seed.sql)
ROLE_ID = {"invite": 1, "user": 2, "editor": 3, "admin": 4}


def role_code(user) -> str | None:
    """Code du rôle d'un utilisateur ('user', 'admin'…) ou None."""
    if user is None:
        return None
    role = getattr(user, "role", None)
    return getattr(role, "code", role)  # objet RoleRecord ou simple chaîne


def role_of(user) -> Role:
    """Rôle d'un utilisateur de la base. Pas d'utilisateur ou rôle inconnu = Invité (on échoue fermé)."""
    return ROLE_BY_NAME.get(role_code(user), Role.INVITE)
