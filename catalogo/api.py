from rest_framework import viewsets

from .models import Producto
from .serializers import ProductoSerializer


class ProductoViewSet(viewsets.ReadOnlyModelViewSet):
    """
    API del catálogo (Etapa 1: solo lectura).
    GET /api/productos/       -> listado completo (200)
    GET /api/productos/<id>/  -> detalle (200) o 404 si no existe
    """

    queryset = Producto.objects.select_related('categoria').order_by('pk')
    serializer_class = ProductoSerializer
