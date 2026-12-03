from django.db import migrations

# Distancias aproximadas por ruta desde el centro de Santiago. Son un punto de partida:
# el administrador puede corregirlas o agregar comunas desde el Django Admin.
ZONAS = [
    ("Santiago", "3.0"), ("Independencia", "4.0"), ("Recoleta", "4.0"), ("Estación Central", "5.0"),
    ("Quinta Normal", "5.0"), ("Providencia", "6.0"), ("Conchalí", "7.0"), ("San Miguel", "7.0"),
    ("Ñuñoa", "8.0"), ("Lo Prado", "8.0"), ("San Joaquín", "8.0"), ("Macul", "9.0"),
    ("Renca", "9.0"), ("Cerro Navia", "9.0"), ("La Cisterna", "10.0"), ("Huechuraba", "11.0"),
    ("Vitacura", "11.0"), ("Cerrillos", "11.0"), ("La Reina", "12.0"), ("Las Condes", "13.0"),
    ("Peñalolén", "14.0"), ("Maipú", "14.0"), ("Pudahuel", "14.0"), ("Quilicura", "14.0"),
    ("La Florida", "15.0"), ("San Bernardo", "17.0"), ("Lo Barnechea", "20.0"),
    ("Puente Alto", "22.0"), ("Colina", "28.0"), ("Lampa", "30.0"),
]


def cargar_zonas(apps, schema_editor):
    Zona = apps.get_model("catalogo", "ZonaDespacho")
    for comuna, km in ZONAS:
        Zona.objects.get_or_create(comuna=comuna, defaults={"km": km})


def quitar_zonas(apps, schema_editor):
    apps.get_model("catalogo", "ZonaDespacho").objects.filter(
        comuna__in=[comuna for comuna, _ in ZONAS]
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("catalogo", "0007_despacho"),
    ]

    operations = [
        migrations.RunPython(cargar_zonas, quitar_zonas),
    ]
