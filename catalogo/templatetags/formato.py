from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


@register.filter
def clp(valor):
    """Formatea un monto como peso chileno: 14344470 -> $14.344.470."""
    try:
        numero = int(round(Decimal(str(valor or 0))))
    except (InvalidOperation, TypeError, ValueError):
        return valor
    return f"${numero:,}".replace(",", ".")


@register.filter
def miles(valor):
    """Separador de miles chileno sin signo: 1250 -> 1.250."""
    try:
        return f"{int(valor or 0):,}".replace(",", ".")
    except (TypeError, ValueError):
        return valor
