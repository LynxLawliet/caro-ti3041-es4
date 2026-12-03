from django.contrib import admin

from .forms import ProductoForm
from .models import ConfiguracionDespacho, ConsultaCliente, Producto, SolicitudDespacho, ZonaDespacho


@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    form = ProductoForm  # el costo es opcional (queda en 0 si no se informa)
    list_display = ("nombre", "categoria", "precio", "costo", "stock", "visible")
    list_display_links = ("nombre",)
    list_editable = ("precio", "stock", "visible")
    list_filter = ("categoria", "visible")
    search_fields = ("nombre", "descripcion")

    def has_module_permission(self, request):
        return request.user.is_staff

    def has_view_permission(self, request, obj=None):
        return request.user.is_staff

    def has_add_permission(self, request):
        return request.user.is_staff

    def has_change_permission(self, request, obj=None):
        return request.user.is_staff

    def has_delete_permission(self, request, obj=None):
        return request.user.is_staff


@admin.register(ConsultaCliente)
class ConsultaClienteAdmin(admin.ModelAdmin):
    list_display = ("nombre", "correo", "producto_interes", "fecha", "respondida_en")
    list_filter = ("fecha", "producto_interes")
    search_fields = ("nombre", "correo", "mensaje")
    readonly_fields = ("fecha", "respondida_en", "respondida_por")
    ordering = ("-fecha",)

    def has_module_permission(self, request):
        return request.user.is_staff

    def has_view_permission(self, request, obj=None):
        return request.user.is_staff



class _PermisosPersonal:
    """El personal (is_staff) gestiona estos modelos, igual que el catálogo."""

    def has_module_permission(self, request):
        return request.user.is_staff

    def has_view_permission(self, request, obj=None):
        return request.user.is_staff

    def has_add_permission(self, request):
        return request.user.is_staff

    def has_change_permission(self, request, obj=None):
        return request.user.is_staff

    def has_delete_permission(self, request, obj=None):
        return request.user.is_staff


@admin.register(ConfiguracionDespacho)
class ConfiguracionDespachoAdmin(_PermisosPersonal, admin.ModelAdmin):
    """Una sola fila con las tarifas: costo = fija + km × tarifa/km + kg × tarifa/kg."""
    list_display = ("__str__", "tarifa_fija", "tarifa_por_km", "tarifa_por_kg", "peso_promedio_kg", "km_maximo", "peso_maximo_kg")

    def has_add_permission(self, request):
        return request.user.is_staff and not ConfiguracionDespacho.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ZonaDespacho)
class ZonaDespachoAdmin(_PermisosPersonal, admin.ModelAdmin):
    list_display = ("comuna", "km", "activa")
    list_editable = ("km", "activa")
    list_filter = ("activa",)
    search_fields = ("comuna",)


@admin.register(SolicitudDespacho)
class SolicitudDespachoAdmin(_PermisosPersonal, admin.ModelAdmin):
    list_display = ("id", "cuenta", "nombre_contacto", "comuna", "fecha_preferida", "total", "estado", "creado_en")
    list_display_links = ("id", "cuenta")
    list_editable = ("estado",)
    list_filter = ("estado", "comuna")
    search_fields = ("cuenta", "nombre_contacto", "direccion", "telefono", "correo")
    date_hierarchy = "creado_en"
    readonly_fields = (
        "cuenta", "usuario", "correo", "pedido", "unidades", "km", "peso_kg",
        "costo_fijo", "costo_km", "costo_peso", "neto", "iva", "total", "creado_en", "actualizado_en",
    )
