"""
Cálculo del costo de despacho a domicilio.

    costo = tarifa fija + (km × tarifa por km) + (kg × tarifa por kg)

- Los kilos se estiman como unidades × peso promedio de un producto de ferretería
  (herramientas y materiales livianos: la variación entre pedidos es baja).
- Las tarifas están en pesos chilenos con IVA incluido (Ley N° 19.496: precio final al
  consumidor). El desglose neto / IVA 19 % usa los mismos parámetros que `finanzas.py`.
- Hay una cobertura máxima (km) y una carga máxima (kg) por viaje, definidas por el
  administrador en `ConfiguracionDespacho`.
"""
from decimal import Decimal, InvalidOperation

from . import finanzas


class DespachoInvalido(ValueError):
    """Los datos del despacho están fuera de la cobertura o no son válidos."""


def unidades_en_carrito(carrito):
    """Cantidad total de unidades del carrito guardado en sesión."""
    total = 0
    for item in (carrito or {}).values():
        try:
            total += max(int(item.get('cantidad', 0)), 0)
        except (TypeError, ValueError, AttributeError):
            continue
    return total


def calcular_despacho(km, unidades, config):
    try:
        km = Decimal(str(km))
        if not km.is_finite():
            raise InvalidOperation
    except (InvalidOperation, ValueError, TypeError):
        raise DespachoInvalido("Ingresa una distancia válida en kilómetros.")
    if km <= 0 or km > config.km_maximo:
        raise DespachoInvalido(
            f"La distancia debe ser mayor a 0 y de hasta {config.km_maximo} km, que es la cobertura máxima de despacho."
        )

    try:
        unidades = int(unidades)
    except (TypeError, ValueError):
        raise DespachoInvalido("Indica cuántas unidades llevarás para estimar el peso de la carga.")
    if unidades < 1:
        raise DespachoInvalido("Indica al menos 1 unidad para estimar el peso de la carga.")

    peso = (Decimal(unidades) * config.peso_promedio_kg).quantize(Decimal("0.01"))
    if peso > config.peso_maximo_kg:
        raise DespachoInvalido(
            f"El peso estimado ({peso} kg) supera la carga máxima de {config.peso_maximo_kg.normalize():f} kg por despacho. "
            "Divide el pedido o contáctanos para coordinar el traslado."
        )

    fijo = finanzas.redondear(config.tarifa_fija)
    por_km = finanzas.redondear(km * config.tarifa_por_km)
    por_peso = finanzas.redondear(peso * config.tarifa_por_kg)
    total = fijo + por_km + por_peso
    neto = finanzas.neto_desde_bruto(total)
    return {
        'km': km,
        'unidades': unidades,
        'peso_kg': peso,
        'fijo': fijo,
        'por_km': por_km,
        'por_peso': por_peso,
        'total': total,
        'neto': neto,
        'iva': total - neto,
    }
