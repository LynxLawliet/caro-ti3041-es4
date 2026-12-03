from rest_framework import permissions, viewsets

from .models import Producto
from .serializers import ProductoSerializer


class ProductoViewSet(viewsets.ModelViewSet):
    """
    API del catálogo (Etapa 2: lectura y escritura).
    GET    /api/productos/       -> listado completo (200)
    POST   /api/productos/       -> crea un producto (201) o 400 si los datos son inválidos
    GET    /api/productos/<id>/  -> detalle (200) o 404 si no existe
    PUT    /api/productos/<id>/  -> reemplaza todos los campos (200), 400 o 404
    PATCH  /api/productos/<id>/  -> modifica campos parciales (200), 400 o 404
    DELETE /api/productos/<id>/  -> elimina (204) o 404

    La validación la hace ProductoSerializer; si falla, DRF responde 400 con el detalle por campo.
    """

    queryset = Producto.objects.select_related('categoria').order_by('pk')
    serializer_class = ProductoSerializer
    # Etapa 2: escritura abierta para poder probarla sin token.
    # La Etapa 3 quita esta línea para exigir JWT (401) en POST/PUT/PATCH/DELETE.
    permission_classes = [permissions.AllowAny]
