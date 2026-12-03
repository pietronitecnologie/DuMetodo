from typing import Any

from django import template

register = template.Library()


@register.filter
def get_item(d: Any, chiave: str) -> Any:
    return d.get(chiave, "") if hasattr(d, "get") else ""


@register.filter
def html_pulito(valore: Any) -> Any:
    """HTML scritto da un utente (es. la firma delle email), ripulito prima di mostrarlo."""
    from django.utils.safestring import mark_safe

    from metodo.configurazione.registro import pulisci_html

    return mark_safe(pulisci_html(str(valore or "")))  # noqa: S308 - ripulito da nh3


@register.filter
def ore(valore: Any) -> str:
    """Ore decimali in formato sessagesimale: 7.5 → «7:30» (vuoto se manca)."""
    from metodo.core.esporta import hhmm

    try:
        return hhmm(valore)
    except (ArithmeticError, ValueError, TypeError):
        return str(valore)
