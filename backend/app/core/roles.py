from enum import IntEnum


class Role(IntEnum):
    """Niveaux d'accès numériques : comparer deux rôles = comparer deux entiers."""
    INVITE = 0   # lecture seule, pas de compte (pas de jeton)
    USER = 1     # achat, vote, notes de quart
    EDITOR = 2   # gestion du catalogue, télégraphe
    ADMIN = 3    # contrôle total


ROLE_BY_NAME = {"user": Role.USER, "editor": Role.EDITOR, "admin": Role.ADMIN}


def role_of(user) -> Role:
    """Rôle d'un utilisateur de la base. Pas d'utilisateur ou rôle inconnu = Invité (on échoue fermé)."""
    if user is None:
        return Role.INVITE
    return ROLE_BY_NAME.get(user.role, Role.INVITE)
