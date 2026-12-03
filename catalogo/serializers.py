from rest_framework import serializers

from .models import Categoria, Producto


class ProductoSerializer(serializers.ModelSerializer):
    """Convierte Producto a JSON y valida los datos que llegan a la API."""

    # La categoría se expone y se recibe por su nombre (ej. "Herramientas manuales").
    categoria = serializers.SlugRelatedField(
        slug_field='nombre',
        queryset=Categoria.objects.all(),
        error_messages={
            'does_not_exist': 'La categoría "{value}" no existe.',
            'invalid': 'La categoría no es válida.',
        },
    )
    # El modelo guarda el precio como DecimalField sin decimales; en JSON se entrega como entero.
    precio = serializers.IntegerField(
        min_value=0,
        error_messages={'min_value': 'El precio no puede ser negativo.'},
    )
    stock = serializers.IntegerField(
        min_value=0,
        error_messages={'min_value': 'El stock no puede ser negativo.'},
    )

    class Meta:
        model = Producto
        fields = [
            'id',
            'nombre',
            'categoria',
            'precio',
            'stock',
            'descripcion',
            'imagen_url',
            'visible',
            'creado_en',
            'actualizado_en',
        ]
        read_only_fields = ['id', 'creado_en', 'actualizado_en']

    def validate_nombre(self, value):
        nombre = value.strip()
        if len(nombre) < 3:
            raise serializers.ValidationError('El nombre debe tener al menos 3 caracteres.')
        return nombre
