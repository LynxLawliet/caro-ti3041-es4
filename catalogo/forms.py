import re

from django import forms
from django.core.validators import validate_email
from django.utils import timezone

from . import despacho
from .models import ConsultaCliente, Pedido, Producto, SolicitudDespacho, ZonaDespacho


class ProductoForm(forms.ModelForm):
    """
    Formulario vinculado al modelo Producto para la gestión y validación
    de altas y modificaciones en el catálogo de Ferretería Caro-Kahn.
    """
    class Meta:
        model = Producto
        fields = [
            'nombre',
            'categoria',
            'precio',
            'costo',
            'stock',
            'imagen_url',
            'descripcion',
            'visible',
        ]
        labels = {
            'nombre': 'Nombre del producto',
            'categoria': 'Categoría',
            'precio': 'Precio de venta ($CLP, IVA incluido)',
            'costo': 'Costo neto de compra ($CLP, sin IVA)',
            'stock': 'Stock disponible',
            'imagen_url': 'URL de imagen (opcional)',
            'descripcion': 'Descripción técnica',
            'visible': 'Visible en catálogo público',
        }
        help_texts = {
            'precio': 'Precio final al público, con IVA incluido (sin decimales ni signos).',
            'costo': 'Lo que pagas al proveedor por unidad, sin IVA. Se usa para calcular márgenes y utilidades.',
            'stock': 'Cantidad de unidades en inventario para venta o cotización.',
            'imagen_url': 'Enlace público directo (JPG, PNG o WebP).',
            'visible': 'Desmarca esta casilla para ocultar el producto del catálogo público.',
        }
        widgets = {
            'nombre': forms.TextInput(attrs={
                'class': 'campo-formulario',
                'placeholder': 'Ej. Martillo de carpintero 16 oz',
                'autocomplete': 'off',
            }),
            'categoria': forms.Select(attrs={
                'class': 'campo-formulario campo-select',
            }),
            'precio': forms.NumberInput(attrs={
                'class': 'campo-formulario',
                'placeholder': 'Ej. 5990',
                'min': '0',
                'step': '1',
            }),
            'costo': forms.NumberInput(attrs={
                'class': 'campo-formulario',
                'placeholder': 'Ej. 3250',
                'min': '0',
                'step': '1',
            }),
            'stock': forms.NumberInput(attrs={
                'class': 'campo-formulario',
                'placeholder': 'Ej. 15',
                'min': '0',
                'step': '1',
            }),
            'imagen_url': forms.URLInput(attrs={
                'class': 'campo-formulario',
                'placeholder': 'https://...',
            }),
            'descripcion': forms.Textarea(attrs={
                'class': 'campo-formulario campo-textarea',
                'rows': 4,
                'placeholder': 'Especificaciones técnicas, medidas, composición o usos recomendados...',
            }),
            'visible': forms.CheckboxInput(attrs={
                'class': 'campo-checkbox',
            }),
        }

    def clean_nombre(self):
        nombre = self.cleaned_data.get('nombre', '').strip()
        if not nombre:
            raise forms.ValidationError('El nombre del producto no puede estar vacío.')
        if len(nombre) < 3:
            raise forms.ValidationError('El nombre debe contener al menos 3 caracteres.')
        return nombre

    def clean_precio(self):
        precio = self.cleaned_data.get('precio')
        if precio is None or precio < 0:
            raise forms.ValidationError('El precio debe ser un número entero mayor o igual a 0.')
        return precio

    def clean_stock(self):
        stock = self.cleaned_data.get('stock')
        if stock is None or stock < 0:
            raise forms.ValidationError('El stock no puede ser un valor negativo.')
        return stock

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Opcional: si no se informa, queda en 0 y el producto no suma costo de venta.
        self.fields['costo'].required = False

    def clean_costo(self):
        costo = self.cleaned_data.get('costo')
        if costo is None:
            return 0
        if costo < 0:
            raise forms.ValidationError('El costo no puede ser negativo.')
        return costo


class ConsultaClienteForm(forms.ModelForm):
    """
    Formulario vinculado a ConsultaCliente para canalizar dudas,
    cotizaciones y requerimientos técnicos de los clientes.
    """
    class Meta:
        model = ConsultaCliente
        fields = [
            'nombre',
            'correo',
            'producto_interes',
            'mensaje',
        ]
        labels = {
            'nombre': 'Nombre completo',
            'correo': 'Correo electrónico',
            'producto_interes': 'Producto de interés (opcional)',
            'mensaje': 'Consulta o requerimiento técnico',
        }
        help_texts = {
            'correo': 'Te responderemos a esta dirección de correo a la brevedad.',
            'producto_interes': 'Selecciona el artículo si deseas consultar disponibilidad o ficha técnica.',
            'mensaje': 'Describe tu duda o requerimiento técnico (mínimo 10 caracteres).',
        }
        widgets = {
            'nombre': forms.TextInput(attrs={
                'class': 'campo-formulario',
                'placeholder': 'Ej. Carlos Miranda Lagos',
                'autocomplete': 'name',
            }),
            'correo': forms.EmailInput(attrs={
                'class': 'campo-formulario',
                'placeholder': 'ejemplo@correo.cl',
                'autocomplete': 'email',
            }),
            'producto_interes': forms.Select(attrs={
                'class': 'campo-formulario campo-select',
            }),
            'mensaje': forms.Textarea(attrs={
                'class': 'campo-formulario campo-textarea',
                'rows': 5,
                'placeholder': 'Escribe aquí tu consulta o requerimiento técnico...',
            }),
        }

    def clean_nombre(self):
        nombre = self.cleaned_data.get('nombre', '').strip()
        if not nombre:
            raise forms.ValidationError('El nombre no puede estar vacío.')
        if len(nombre) < 3:
            raise forms.ValidationError('El nombre debe tener al menos 3 caracteres.')
        return nombre

    def clean_correo(self):
        correo = self.cleaned_data.get('correo', '').strip()
        if not correo:
            raise forms.ValidationError('El correo electrónico es obligatorio.')
        try:
            validate_email(correo)
        except forms.ValidationError:
            raise forms.ValidationError('Por favor ingresa un correo electrónico con formato válido.')
        return correo

    def clean_mensaje(self):
        mensaje = self.cleaned_data.get('mensaje', '').strip()
        if not mensaje:
            raise forms.ValidationError('El mensaje no puede estar vacío.')
        if len(mensaje) < 10:
            raise forms.ValidationError('El mensaje debe contener al menos 10 caracteres para procesar tu solicitud.')
        return mensaje


class RespuestaConsultaForm(forms.Form):
    """Respuesta del administrador a una consulta técnica de un cliente."""
    respuesta = forms.CharField(
        label='Respuesta al cliente',
        min_length=10,
        max_length=4000,
        help_text='Se enviará al correo del cliente y quedará guardada en la consulta (mínimo 10 caracteres).',
        widget=forms.Textarea(attrs={
            'class': 'campo-formulario campo-textarea',
            'rows': 8,
            'placeholder': 'Escribe aquí la respuesta técnica...',
        }),
    )


class SolicitudDespachoForm(forms.ModelForm):
    """Solicitud de despacho a domicilio asociada a la cuenta con la que se inició sesión.

    El costo nunca viene del formulario: se calcula en el servidor (kilómetros de la comuna
    elegida + kilos estimados por las unidades + tarifa fija) en `clean()`.
    """

    unidades = forms.IntegerField(
        label='Unidades a despachar',
        min_value=1,
        max_value=500,
        help_text='Sirve para estimar el peso de la carga (unidades × peso promedio de un producto).',
        widget=forms.NumberInput(attrs={'class': 'campo-formulario', 'min': 1}),
    )
    fecha_preferida = forms.DateField(
        label='Fecha preferida (opcional)',
        required=False,
        widget=forms.DateInput(attrs={'class': 'campo-formulario', 'type': 'date'}),
        help_text='Despachamos de lunes a sábado; la fecha final se confirma contigo.',
    )

    class Meta:
        model = SolicitudDespacho
        fields = [
            'nombre_contacto', 'telefono', 'direccion', 'comuna',
            'referencia', 'fecha_preferida', 'pedido', 'unidades',
        ]
        labels = {
            'nombre_contacto': 'Nombre de quien recibe',
            'telefono': 'Teléfono de contacto',
            'direccion': 'Dirección de entrega',
            'comuna': 'Comuna',
            'referencia': 'Referencias para llegar (opcional)',
            'pedido': 'Pedido asociado (opcional)',
        }
        help_texts = {
            'telefono': 'Formato chileno, por ejemplo +56 9 1234 5678.',
            'direccion': 'Calle, número y depto u oficina.',
        }
        widgets = {
            'nombre_contacto': forms.TextInput(attrs={'class': 'campo-formulario', 'autocomplete': 'name'}),
            'telefono': forms.TextInput(attrs={'class': 'campo-formulario', 'autocomplete': 'tel', 'placeholder': '+56 9 1234 5678'}),
            'direccion': forms.TextInput(attrs={'class': 'campo-formulario', 'autocomplete': 'street-address'}),
            'comuna': forms.Select(attrs={'class': 'campo-formulario campo-select'}),
            'referencia': forms.TextInput(attrs={'class': 'campo-formulario'}),
            'pedido': forms.Select(attrs={'class': 'campo-formulario campo-select'}),
        }

    def __init__(self, *args, cuenta='', config=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.config = config
        self.calculo = None
        self.fields['comuna'].queryset = ZonaDespacho.objects.filter(activa=True)
        self.fields['comuna'].empty_label = 'Selecciona tu comuna'
        self.fields['comuna'].label_from_instance = lambda zona: f'{zona.comuna} · {zona.km} km'
        self.fields['pedido'].required = False
        self.fields['pedido'].empty_label = 'Sin pedido asociado'
        self.fields['pedido'].queryset = Pedido.objects.filter(nombre_cliente=cuenta) if cuenta else Pedido.objects.none()
        self.fields['pedido'].label_from_instance = (
            lambda pedido: f'Pedido #{pedido.pk} · ${int(pedido.total):,} · {pedido.creado_en:%d-%m-%Y}'.replace(',', '.')
        )

    def clean_nombre_contacto(self):
        nombre = self.cleaned_data.get('nombre_contacto', '').strip()
        if len(nombre) < 3:
            raise forms.ValidationError('Indica el nombre completo de quien recibirá el despacho.')
        return nombre

    def clean_telefono(self):
        digitos = re.sub(r'\D', '', self.cleaned_data.get('telefono', ''))
        if len(digitos) == 11 and digitos.startswith('56'):
            digitos = digitos[2:]
        if not re.fullmatch(r'[2-9]\d{8}', digitos):
            raise forms.ValidationError('Ingresa un teléfono chileno válido, por ejemplo +56 9 1234 5678.')
        return f'+56{digitos}'

    def clean_direccion(self):
        direccion = self.cleaned_data.get('direccion', '').strip()
        if len(direccion) < 5:
            raise forms.ValidationError('Ingresa la dirección completa (calle y número).')
        return direccion

    def clean_fecha_preferida(self):
        fecha = self.cleaned_data.get('fecha_preferida')
        if fecha is None:
            return fecha
        if fecha < timezone.localdate():
            raise forms.ValidationError('La fecha preferida no puede ser anterior a hoy.')
        if fecha.weekday() == 6:
            raise forms.ValidationError('No realizamos despachos los domingos. Elige un día de lunes a sábado.')
        return fecha

    def clean(self):
        datos = super().clean()
        zona = datos.get('comuna')
        unidades = datos.get('unidades')
        if zona is not None and unidades is not None and self.config is not None:
            try:
                self.calculo = despacho.calcular_despacho(zona.km, unidades, self.config)
            except despacho.DespachoInvalido as error:
                self.add_error('unidades', str(error))
        return datos
