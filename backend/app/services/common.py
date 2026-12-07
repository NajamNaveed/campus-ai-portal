"""Helpers shared by all services."""
from app.core.errors import AccessDenied
from app.models import Role, User


def ensure_role(actor: User, *roles: Role) -> None:
    """Defense in depth: services re-check the role even though routers already did.
    The AI agent's tools call services directly, so this check must live here."""
    if actor.role not in roles:
        raise AccessDenied("role not allowed")


def pct(part: float, whole: float) -> float | None:
    return round(part / whole * 100, 1) if whole else None
