from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models, transaction


class ContenidoSitio(models.Model):
    clave = models.SlugField(max_length=100, unique=True)
    valor = models.TextField(blank=True)
    actualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="contenidos_sitio_actualizados",
        null=True,
        blank=True,
    )
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("clave",)
        verbose_name = "contenido del sitio"
        verbose_name_plural = "contenidos del sitio"

    def __str__(self):
        return self.clave


class RegistroAdministrativo(models.Model):
    class Accion(models.TextChoices):
        CREACION = "creacion", "Creación"
        ACTUALIZACION = "actualizacion", "Actualización"
        ELIMINACION = "eliminacion", "Eliminación"

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="acciones_administrativas",
        null=True,
        blank=True,
    )
    accion = models.CharField(max_length=15, choices=Accion.choices)
    modelo = models.CharField(max_length=100)
    objeto_id = models.CharField(max_length=100, blank=True)
    resumen = models.TextField()
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-creado_en",)
        verbose_name = "registro administrativo"
        verbose_name_plural = "registros administrativos"

    def __str__(self):
        return f"{self.get_accion_display()} — {self.modelo} {self.objeto_id}".strip()

    @classmethod
    def registrar(cls, *, usuario, accion, modelo, objeto_id="", resumen):
        return cls.objects.create(
            usuario=usuario if getattr(usuario, "is_authenticated", False) else None,
            accion=accion,
            modelo=modelo,
            objeto_id=str(objeto_id),
            resumen=resumen,
        )


class Categoria(models.Model):
    nombre = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ("nombre",)
        verbose_name = "categoría"
        verbose_name_plural = "categorías"

    def __str__(self):
        return self.nombre


class Producto(models.Model):
    nombre = models.CharField(max_length=200)
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.PROTECT,
        related_name="productos",
    )
    precio = models.DecimalField(
        max_digits=12,
        decimal_places=0,
        validators=[MinValueValidator(0)],
    )
    stock = models.PositiveIntegerField(default=0)
    # Costo neto unitario de compra al proveedor (sin IVA). El precio de venta se guarda con IVA incluido.
    costo = models.DecimalField(
        max_digits=12,
        decimal_places=0,
        default=0,
        validators=[MinValueValidator(0)],
        help_text="Costo neto unitario de compra (sin IVA).",
    )
    imagen_url = models.URLField(blank=True)
    imagen_archivo = models.CharField(max_length=255, blank=True)
    descripcion = models.TextField(blank=True)
    visible = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("nombre",)
        verbose_name = "producto"
        verbose_name_plural = "productos"

    def __str__(self):
        return self.nombre


class Pedido(models.Model):
    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente"
        CONFIRMADO = "confirmado", "Confirmado"
        CANCELADO = "cancelado", "Cancelado"

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="pedidos",
        null=True,
        blank=True,
    )
    nombre_cliente = models.CharField(max_length=150, blank=True)
    estado = models.CharField(
        max_length=12,
        choices=Estado.choices,
        default=Estado.PENDIENTE,
    )
    total = models.DecimalField(
        max_digits=12,
        decimal_places=0,
        default=0,
        validators=[MinValueValidator(0)],
    )
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-creado_en",)
        verbose_name = "pedido"
        verbose_name_plural = "pedidos"

    def __str__(self):
        return f"Pedido #{self.pk or 'nuevo'}"

    @classmethod
    @transaction.atomic
    def registrar_compra(cls, items, nombre_cliente="", usuario=None):
        if not items:
            raise ValueError("No se puede registrar una compra sin productos.")

        productos = {
            producto.pk: producto
            for producto in Producto.objects.filter(
                pk__in=[item.get("id") for item in items]
            )
        }
        detalles = []
        total = Decimal("0")

        for item in items:
            try:
                cantidad_decimal = Decimal(str(item["cantidad"]))
                precio = Decimal(str(item["precio"]))
            except (KeyError, TypeError, ValueError, InvalidOperation) as error:
                raise ValueError(
                    "Los datos de los productos de la compra no son válidos."
                ) from error

            nombre_producto = str(item["nombre"]).strip()
            if (
                not cantidad_decimal.is_finite()
                or cantidad_decimal != cantidad_decimal.to_integral_value()
                or not precio.is_finite()
                or precio < 0
                or precio != precio.to_integral_value()
                or not nombre_producto
            ):
                raise ValueError("Los datos de los productos de la compra no son válidos.")

            cantidad = int(cantidad_decimal)
            if cantidad < 1:
                raise ValueError("Los datos de los productos de la compra no son válidos.")

            total += precio * cantidad
            producto = productos.get(item.get("id"))
            detalles.append(
                DetallePedido(
                    producto=producto,
                    nombre_producto=nombre_producto,
                    cantidad=cantidad,
                    precio_unitario=precio,
                    costo_unitario=producto.costo if producto else 0,
                )
            )

        pedido = cls.objects.create(
            usuario=usuario,
            nombre_cliente=nombre_cliente,
            estado=cls.Estado.CONFIRMADO,
            total=total,
        )
        for detalle in detalles:
            detalle.pedido = pedido
        DetallePedido.objects.bulk_create(detalles)
        return pedido

    @classmethod
    def obtener_historial(cls, usuario=None, nombre_cliente=""):
        pedidos = cls.objects.prefetch_related("detalles")
        if usuario is not None:
            return pedidos.filter(usuario=usuario)
        if nombre_cliente:
            return pedidos.filter(nombre_cliente=nombre_cliente)
        return pedidos.none()


class DetallePedido(models.Model):
    pedido = models.ForeignKey(
        Pedido,
        on_delete=models.CASCADE,
        related_name="detalles",
    )
    producto = models.ForeignKey(
        Producto,
        on_delete=models.SET_NULL,
        related_name="detalles_pedido",
        null=True,
        blank=True,
    )
    nombre_producto = models.CharField(max_length=200)
    cantidad = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
    )
    precio_unitario = models.DecimalField(
        max_digits=12,
        decimal_places=0,
        validators=[MinValueValidator(0)],
    )
    # Costo neto del producto al momento de la venta (para calcular el costo de venta histórico).
    costo_unitario = models.DecimalField(
        max_digits=12,
        decimal_places=0,
        default=0,
        validators=[MinValueValidator(0)],
    )

    class Meta:
        ordering = ("pk",)
        verbose_name = "detalle de pedido"
        verbose_name_plural = "detalles de pedido"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(cantidad__gte=1),
                name="detalle_pedido_cantidad_positiva",
            ),
        ]

    def __str__(self):
        return f"{self.nombre_producto} x {self.cantidad}"

    @property
    def subtotal(self):
        return self.precio_unitario * self.cantidad


class ConsultaCliente(models.Model):
    nombre = models.CharField(max_length=150)
    correo = models.EmailField()
    mensaje = models.TextField()
    producto_interes = models.ForeignKey(
        Producto,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="consultas",
    )
    fecha = models.DateTimeField(auto_now_add=True)
    respuesta = models.TextField(blank=True)
    respondida_en = models.DateTimeField(null=True, blank=True)
    respondida_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="consultas_respondidas",
    )

    class Meta:
        ordering = ("-fecha",)
        verbose_name = "consulta de cliente"
        verbose_name_plural = "consultas de clientes"

    def __str__(self):
        return f"Consulta de {self.nombre} ({self.correo})"

    @property
    def respondida(self):
        return self.respondida_en is not None



class ConfiguracionDespacho(models.Model):
    """Tarifas del despacho a domicilio (una sola fila, editable desde el administrador).

    Todos los montos están en pesos chilenos con IVA incluido.
    Costo = tarifa fija + (km × tarifa por km) + (kg × tarifa por kg).
    El peso se estima como unidades × peso promedio de un producto de ferretería.
    """

    tarifa_fija = models.DecimalField(
        "tarifa fija por despacho ($, IVA incl.)", max_digits=12, decimal_places=0,
        default=2990, validators=[MinValueValidator(0)],
    )
    tarifa_por_km = models.DecimalField(
        "tarifa por kilómetro ($/km, IVA incl.)", max_digits=12, decimal_places=0,
        default=250, validators=[MinValueValidator(0)],
    )
    tarifa_por_kg = models.DecimalField(
        "tarifa por kilo de carga ($/kg, IVA incl.)", max_digits=12, decimal_places=0,
        default=90, validators=[MinValueValidator(0)],
    )
    peso_promedio_kg = models.DecimalField(
        "peso promedio por unidad (kg)", max_digits=6, decimal_places=2,
        default=Decimal("2.00"), validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Promedio de una herramienta o material de la ferretería; se usa para estimar la carga.",
    )
    km_maximo = models.PositiveIntegerField(
        "distancia máxima de cobertura (km)", default=40, validators=[MinValueValidator(1)],
    )
    peso_maximo_kg = models.DecimalField(
        "carga máxima por despacho (kg)", max_digits=7, decimal_places=2,
        default=Decimal("120.00"), validators=[MinValueValidator(Decimal("1"))],
        help_text="Capacidad del vehículo de reparto liviano.",
    )

    class Meta:
        verbose_name = "configuración de despacho"
        verbose_name_plural = "configuración de despacho"

    def __str__(self):
        return "Tarifas de despacho"

    @classmethod
    def obtener(cls):
        configuracion = cls.objects.order_by("pk").first()
        if configuracion is None:
            configuracion = cls.objects.create()
        return configuracion


class ZonaDespacho(models.Model):
    """Comuna con cobertura y su distancia aproximada desde la tienda."""

    comuna = models.CharField(max_length=100, unique=True)
    km = models.DecimalField(
        "distancia desde la tienda (km)", max_digits=5, decimal_places=1,
        validators=[MinValueValidator(Decimal("0.1"))],
    )
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ("comuna",)
        verbose_name = "zona de despacho"
        verbose_name_plural = "zonas de despacho"

    def __str__(self):
        return f"{self.comuna} ({self.km} km)"


class SolicitudDespacho(models.Model):
    class Estado(models.TextChoices):
        SOLICITADO = "solicitado", "Solicitado"
        PROGRAMADO = "programado", "Programado"
        EN_RUTA = "en_ruta", "En ruta"
        ENTREGADO = "entregado", "Entregado"
        CANCELADO = "cancelado", "Cancelado"

    # Cuenta con la que se inició sesión (misma convención que Pedido.nombre_cliente).
    cuenta = models.CharField(max_length=150)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="solicitudes_despacho",
    )
    correo = models.EmailField(blank=True)
    pedido = models.ForeignKey(
        Pedido, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="solicitudes_despacho",
    )
    nombre_contacto = models.CharField(max_length=150)
    telefono = models.CharField(max_length=20)
    direccion = models.CharField(max_length=255)
    comuna = models.ForeignKey(
        ZonaDespacho, on_delete=models.PROTECT, related_name="solicitudes",
    )
    referencia = models.CharField(max_length=255, blank=True)
    fecha_preferida = models.DateField(null=True, blank=True)
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.SOLICITADO)
    observaciones = models.TextField("observaciones internas", blank=True)

    # Cálculo guardado al momento de la solicitud (no cambia si luego se editan las tarifas).
    unidades = models.PositiveIntegerField()
    km = models.DecimalField(max_digits=5, decimal_places=1)
    peso_kg = models.DecimalField(max_digits=8, decimal_places=2)
    costo_fijo = models.DecimalField(max_digits=12, decimal_places=0)
    costo_km = models.DecimalField(max_digits=12, decimal_places=0)
    costo_peso = models.DecimalField(max_digits=12, decimal_places=0)
    total = models.DecimalField(max_digits=12, decimal_places=0)
    neto = models.DecimalField(max_digits=12, decimal_places=0)
    iva = models.DecimalField(max_digits=12, decimal_places=0)

    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-creado_en",)
        verbose_name = "solicitud de despacho"
        verbose_name_plural = "solicitudes de despacho"

    def __str__(self):
        return f"Despacho #{self.pk or 'nuevo'} · {self.cuenta}"
