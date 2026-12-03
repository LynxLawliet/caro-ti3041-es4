from decimal import Decimal, InvalidOperation

from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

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


@register.filter(is_safe=True)
def texto_legal(valor):
    """Convierte texto simple editable en HTML seguro.

    "## Título" -> <h2>, líneas con "- " -> lista, líneas seguidas -> párrafo.
    Todo el contenido se escapa, así que el administrador no puede insertar HTML.
    """
    html, parrafo, items = [], [], []

    def cerrar_parrafo():
        if parrafo:
            html.append("<p>" + " ".join(parrafo) + "</p>")
            parrafo.clear()

    def cerrar_lista():
        if items:
            html.append("<ul>" + "".join(f"<li>{item}</li>" for item in items) + "</ul>")
            items.clear()

    for linea in str(valor or "").splitlines():
        linea = linea.strip()
        if not linea:
            cerrar_parrafo()
            cerrar_lista()
        elif linea.startswith("## "):
            cerrar_parrafo()
            cerrar_lista()
            html.append(f"<h2>{escape(linea[3:].strip())}</h2>")
        elif linea.startswith("- "):
            cerrar_parrafo()
            items.append(escape(linea[2:].strip()))
        else:
            cerrar_lista()
            parrafo.append(escape(linea))
    cerrar_parrafo()
    cerrar_lista()
    return mark_safe("".join(html))
