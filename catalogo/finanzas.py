"""
Parámetros tributarios chilenos usados en los reportes financieros.

- IVA: 19 % sobre el valor neto (D.L. N° 825, art. 14). Los precios de venta del catálogo
  se registran con IVA incluido, como exige la Ley N° 19.496 para el precio al consumidor.
  Neto = bruto / 1,19 · IVA débito = bruto − neto.
- IVA a pagar (Formulario 29) = débito fiscal (ventas) − crédito fiscal (compras).
- Impuesto de Primera Categoría (IDPC), año comercial 2026:
    * Régimen general / semi integrado (art. 14 A LIR): 27 %.
    * Régimen Pro Pyme General (art. 14 D N° 3 LIR): 12,5 % transitorio (Ley N° 21.755,
      años comerciales 2025 a 2027).
    * Régimen Pro Pyme Transparente (art. 14 D N° 8 LIR): exento de IDPC (tributan los dueños).
  Fuentes: sii.cl (preguntas frecuentes de renta, Circular N° 53 de 2025).

Los cálculos son estimaciones de gestión, no reemplazan la contabilidad ni la declaración al SII.
"""
from decimal import ROUND_HALF_UP, Decimal

TASA_IVA = Decimal("0.19")

REGIMENES = {
    'general': {'nombre': 'Régimen General (14 A)', 'tasa': Decimal("0.27")},
    'propyme': {'nombre': 'Pro Pyme General (14 D N°3)', 'tasa': Decimal("0.125")},
    'transparente': {'nombre': 'Pro Pyme Transparente (14 D N°8)', 'tasa': Decimal("0")},
}
REGIMEN_POR_DEFECTO = 'propyme'


def redondear(valor):
    return Decimal(valor or 0).quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def neto_desde_bruto(bruto):
    """Valor sin IVA a partir de un monto con IVA incluido."""
    return redondear(Decimal(bruto or 0) / (1 + TASA_IVA))


def iva_de_neto(neto):
    return redondear(Decimal(neto or 0) * TASA_IVA)


def margen_porcentual(utilidad, base):
    base = Decimal(base or 0)
    if not base:
        return Decimal("0")
    return (Decimal(utilidad or 0) * 100 / base).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def estado_resultados(ventas_brutas, costo_venta, gastos_operacionales, regimen):
    """
    Estado de resultados simplificado del período y liquidación estimada de IVA.
    El crédito fiscal se estima con el IVA del costo de lo vendido (no de todas las compras del mes).
    Los gastos operacionales se tratan como no afectos a IVA (ej. remuneraciones), por lo que no generan crédito.
    """
    ventas_brutas = redondear(ventas_brutas)
    ventas_netas = neto_desde_bruto(ventas_brutas)
    iva_debito = ventas_brutas - ventas_netas
    costo_venta = redondear(costo_venta)
    gastos = redondear(gastos_operacionales)
    utilidad_bruta = ventas_netas - costo_venta
    resultado_operacional = utilidad_bruta - gastos
    tasa = REGIMENES[regimen]['tasa']
    impuesto_renta = redondear(max(resultado_operacional, Decimal("0")) * tasa)
    utilidad_neta = resultado_operacional - impuesto_renta
    iva_credito = iva_de_neto(costo_venta)
    iva_a_pagar = iva_debito - iva_credito
    return {
        'ventas_brutas': ventas_brutas,
        'iva_debito': iva_debito,
        'ventas_netas': ventas_netas,
        'costo_venta': costo_venta,
        'utilidad_bruta': utilidad_bruta,
        'margen_bruto_pct': margen_porcentual(utilidad_bruta, ventas_netas),
        'gastos_operacionales': gastos,
        'resultado_operacional': resultado_operacional,
        'tasa_renta_pct': (tasa * 100).normalize(),
        'impuesto_renta': impuesto_renta,
        'utilidad_neta': utilidad_neta,
        'margen_neto_pct': margen_porcentual(utilidad_neta, ventas_netas),
        'iva_credito': iva_credito,
        'iva_a_pagar': max(iva_a_pagar, Decimal("0")),
        'remanente_credito': max(-iva_a_pagar, Decimal("0")),
    }
