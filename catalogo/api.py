from rest_framework import viewsets

from .models import Producto
from .permissions import LecturaPublicaEscrituraPersonal
from .serializers import ProductoSerializer


class ProductoViewSet(viewsets.ModelViewSet):
    """
    API del catálogo (Etapa 3: lectura pública, escritura con JWT del personal).
    GET    /api/productos/       -> listado completo (200)
    POST   /api/productos/       -> crea un producto (201) o 400 si los datos son inválidos
    GET    /api/productos/<id>/  -> detalle (200) o 404 si no existe
    PUT    /api/productos/<id>/  -> reemplaza todos los campos (200), 400 o 404
    PATCH  /api/productos/<id>/  -> modifica campos parciales (200), 400 o 404
    DELETE /api/productos/<id>/  -> elimina (204) o 404

    La validación la hace ProductoSerializer; si falla, DRF responde 400 con el detalle por campo.
    POST, PUT, PATCH y DELETE exigen el header `Authorization: Bearer <access>` (401 sin token, 403 si
    la cuenta no es del personal). El token se obtiene en POST /api/token/ y se renueva en /api/token/refresh/.
    """

    queryset = Producto.objects.select_related('categoria').order_by('pk')
    serializer_class = ProductoSerializer
    permission_classes = [LecturaPublicaEscrituraPersonal]
