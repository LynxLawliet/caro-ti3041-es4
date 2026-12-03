from decimal import ROUND_HALF_UP, Decimal

import django.core.validators
from django.db import migrations, models

IVA = Decimal("1.19")
# Supuesto inicial: el costo neto de compra es el 65 % del precio neto de venta
# (margen bruto de 35 % sobre el neto). Se debe ajustar con los costos reales
# desde el formulario de edición de cada producto.
RAZON_COSTO_ESTIMADA = Decimal("0.65")


def _costo_estimado(precio_con_iva):
    neto = Decimal(precio_con_iva) / IVA
    return (neto * RAZON_COSTO_ESTIMADA).quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def estimar_costos(apps, schema_editor):
    Producto = apps.get_model("catalogo", "Producto")
    DetallePedido = apps.get_model("catalogo", "DetallePedido")
    for producto in Producto.objects.filter(costo=0):
        producto.costo = _costo_estimado(producto.precio)
        producto.save(update_fields=["costo"])
    for detalle in DetallePedido.objects.filter(costo_unitario=0).select_related("producto"):
        if detalle.producto_id:
            detalle.costo_unitario = detalle.producto.costo
        else:
            detalle.costo_unitario = _costo_estimado(detalle.precio_unitario)
        detalle.save(update_fields=["costo_unitario"])


class Migration(migrations.Migration):

    dependencies = [
        ("catalogo", "0005_consulta_respuesta"),
    ]

    operations = [
        migrations.AddField(
            model_name="producto",
            name="costo",
            field=models.DecimalField(
                decimal_places=0, default=0, max_digits=12,
                help_text="Costo neto unitario de compra (sin IVA).",
                validators=[django.core.validators.MinValueValidator(0)],
            ),
        ),
        migrations.AddField(
            model_name="detallepedido",
            name="costo_unitario",
            field=models.DecimalField(
                decimal_places=0, default=0, max_digits=12,
                validators=[django.core.validators.MinValueValidator(0)],
            ),
        ),
        migrations.RunPython(estimar_costos, migrations.RunPython.noop),
    ]
