from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Avg, Count, DecimalField, ExpressionWrapper, F, Q, Sum, Value
from django.db.models.functions import Coalesce, TruncDate
from django.core.mail import send_mail
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages
from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.utils.text import slugify

from . import despacho as calculo_despacho
from . import finanzas, graficos
from .forms import ConsultaClienteForm, ProductoForm, RespuestaConsultaForm, SolicitudDespachoForm
from .models import (
    Categoria,
    ConfiguracionDespacho,
    ConsultaCliente,
    ContenidoSitio,
    DetallePedido,
    Pedido,
    Producto,
    RegistroAdministrativo,
    SolicitudDespacho,
    ZonaDespacho,
)
from .terminos import TERMINOS_POR_DEFECTO

CATEGORIA_VISUAL = {
    "herramientas-manuales": "🔨",
    "herramientas-electricas": "⚡",
    "accesorios-para-herramientas": "⚙",
    "abrasivos": "◈",
    "fijaciones": "⊕",
    "medicion": "📏",
    "refuerzo-de-taludes": "⛰",
    "geosinteticos": "▦",
    "acero-para-hormigon": "▤",
    "mezclas-asfalticas": "▰",
    "equipos-para-obra-civil": "⚒",
    "iluminacion": "✦",
    "adhesivos-y-sellantes": "◉",
    "plomeria": "◌",
    "seguridad-industrial": "⛑",
}

CONTENIDO_POR_DEFECTO = {
    'marca': 'Ferretería Caro-Kahn',
    'home_etiqueta': 'Todo para obra, hogar y mantenimiento',
    'home_titulo': 'Materiales y herramientas que impulsan cada proyecto.',
    'home_descripcion': 'Desde herramientas manuales hasta materiales para construcción, en Ferretería Caro-Kahn encontrarás soluciones confiables para obra, remodelación y mantenimiento diario.',
    'home_cta': 'Explorar catálogo',
    'catalogo_etiqueta': 'Soluciones para tus proyectos',
    'catalogo_titulo': 'Nuestro catálogo técnico',
    'catalogo_descripcion': 'Encuentra herramientas, materiales y accesorios para cada trabajo.',
    'home_beneficios_etiqueta': '¿Por qué elegirnos?',
    'home_beneficios_titulo': 'Más que herramientas, soluciones para cada trabajo.',
    'beneficio_1_titulo': 'Amplio stock',
    'beneficio_1_descripcion': 'Disponibilidad para obra, mantenimiento y uso doméstico.',
    'beneficio_2_titulo': 'Calidad profesional',
    'beneficio_2_descripcion': 'Productos pensados para un uso frecuente y exigente.',
    'beneficio_3_titulo': 'Compra rápida',
    'beneficio_3_descripcion': 'Proceso simple para comparar, agregar y confirmar compras.',
    'home_cta_etiqueta': 'Tu proyecto empieza aquí',
    'home_cta_titulo': 'Encuentra lo que necesitas para construir con confianza.',
    'lista_hero_titulo': 'Materiales y soluciones profesionales para tus proyectos',
    'lista_hero_descripcion': 'Encuentra herramientas, materiales y accesorios con información clara de stock, precios y compra directa.',
    'lista_testimonios_titulo': 'Una compra pensada para profesionales',
    'testimonio_1_texto': 'Encontrar el producto, revisar el stock y agregarlo al carrito es rápido y claro.',
    'testimonio_1_autor': 'Cliente de obra',
    'testimonio_1_rol': 'Compras para construcción',
    'testimonio_2_texto': 'La información del catálogo ayuda a comparar opciones antes de tomar una decisión.',
    'testimonio_2_autor': 'Profesional independiente',
    'testimonio_2_rol': 'Herramientas y mantenimiento',
    'lista_cta_titulo': '¿Listo para empezar tu próximo proyecto?',
    'lista_cta_descripcion': 'Selecciona tus productos, revisa tu carrito y completa tu compra.',
    'footer_descripcion': 'Tu aliado estratégico en materiales y soluciones de construcción profesional.',
    'terminos_texto': TERMINOS_POR_DEFECTO,
}

def index(request):
    productos = _productos_disponibles()
    destacados = productos[:4]
    conteo_categorias = {}
    for producto in productos:
        nombre = producto['categoria'].strip()
        conteo_categorias[nombre] = conteo_categorias.get(nombre, 0) + 1

    categorias = []
    for nombre, cantidad in sorted(
        conteo_categorias.items(),
        key=lambda categoria: categoria[0].casefold(),
    ):
        estilo = slugify(nombre)
        icono = CATEGORIA_VISUAL.get(estilo, "✳")
        categorias.append({
            "nombre": nombre,
            "cantidad": cantidad,
            "estilo": estilo if estilo in CATEGORIA_VISUAL else "general",
            "icono": icono,
        })

    # Carrusel: variedad de categorías (rotando una por categoría, máx. 8)
    por_categoria = {}
    for producto in productos:
        por_categoria.setdefault(producto['categoria'].strip(), []).append(producto)
    carrusel = []
    ronda = 0
    while len(carrusel) < 8 and any(len(lista_cat) > ronda for lista_cat in por_categoria.values()):
        for lista_cat in por_categoria.values():
            if len(lista_cat) > ronda and len(carrusel) < 8:
                carrusel.append(lista_cat[ronda])
        ronda += 1

    contexto = {
        'productos_destacados': destacados,
        'productos_carrusel': carrusel,
        'categorias': categorias,
        'total_productos': len(productos),
    }
    return render(request, 'catalogo/home.html', contexto)

def cargar_contenido():
    contenido_sitio = {
        registro.clave: registro.valor
        for registro in ContenidoSitio.objects.all()
    }
    return {**CONTENIDO_POR_DEFECTO, **contenido_sitio}


def _producto_a_dict(producto):
    return {
        'id': producto.pk,
        'nombre': producto.nombre,
        'categoria': producto.categoria.nombre,
        'precio': int(producto.precio),
        'stock': producto.stock,
        'imagen_url': producto.imagen_url,
        'imagen_archivo': producto.imagen_archivo,
        'descripcion': producto.descripcion,
        'visible': producto.visible,
    }


def _productos_disponibles():
    return [
        _producto_a_dict(producto)
        for producto in Producto.objects.filter(visible=True)
        .select_related('categoria')
        .order_by('pk')
    ]

def lista(request):
    productos = _productos_disponibles()
    busqueda = request.GET.get('q', request.GET.get('nombre', '')).strip()
    categoria_seleccionada = request.GET.get('categoria', '').strip()

    if busqueda:
        texto_busqueda = busqueda.casefold()
        productos = [
            producto for producto in productos
            if texto_busqueda in producto['nombre'].casefold()
        ]

    if categoria_seleccionada:
        categoria_normalizada = categoria_seleccionada.casefold()
        productos = [
            producto for producto in productos
            if producto['categoria'].casefold() == categoria_normalizada
        ]

    # Cálculos para el resumen
    todos_los_productos = _productos_disponibles()
    total_registros = len(productos)
    productos_con_stock = sum(1 for p in productos if p['stock'] > 0)
    categorias = sorted({p['categoria'] for p in todos_los_productos})
    
    contexto = {
        'productos': productos,
        'total_registros': total_registros,
        'productos_con_stock': productos_con_stock,
        'categorias': categorias,
        'busqueda': busqueda,
        'categoria_seleccionada': categoria_seleccionada,
    }
    return render(request, 'catalogo/lista.html', contexto)

def admin_landing(request):
    """Panel de administración: indicadores, inventario en tabla y textos del sitio."""
    if not request.user.is_authenticated or not request.user.is_staff:
        messages.error(request, 'Debes iniciar sesión con una cuenta administradora.')
        return redirect(f"{reverse('login')}?next={reverse('admin_landing')}")

    if request.method == 'POST' and request.POST.get('accion') == 'guardar_contenido':
        contenido = cargar_contenido()
        for campo in CONTENIDO_POR_DEFECTO:
            ContenidoSitio.objects.update_or_create(
                clave=campo,
                defaults={
                    'valor': request.POST.get(campo, contenido.get(campo, '')),
                    'actualizado_por': request.user,
                },
            )
        RegistroAdministrativo.registrar(
            usuario=request.user,
            accion=RegistroAdministrativo.Accion.ACTUALIZACION,
            modelo="ContenidoSitio",
            resumen="Se actualizaron los textos visibles de la página.",
        )
        messages.success(request, 'Los textos visibles de la Landingpage fueron actualizados.')
        return redirect(f"{reverse('admin_landing')}#contenido-admin")

    productos = Producto.objects.select_related('categoria').order_by('nombre')
    kpis = Producto.objects.aggregate(
        total_productos=Count('id'),
        total_visibles=Count('id', filter=Q(visible=True)),
        total_criticos=Count('id', filter=Q(stock__lte=5)),
        total_agotados=Count('id', filter=Q(stock=0)),
    )
    kpis.update(Pedido.objects.filter(estado=Pedido.Estado.CONFIRMADO).aggregate(
        total_vendido=Sum('total'),
        pedidos_confirmados=Count('id'),
    ))
    return render(request, 'catalogo/admin_landing.html', {
        'productos': productos,
        'categorias': Categoria.objects.order_by('nombre'),
        'kpis': kpis,
    })


def detalle(request, producto_id):
    productos = _productos_disponibles()
    producto = next((p for p in productos if p['id'] == producto_id), None)
    if not producto:
        raise Http404("Producto no encontrado en la ferretería")

    # Registrar en sesión los últimos 3 productos visualizados
    ultimos_vistos = request.session.get('ultimos_vistos', [])
    if producto_id in ultimos_vistos:
        ultimos_vistos.remove(producto_id)
    ultimos_vistos.insert(0, producto_id)
    request.session['ultimos_vistos'] = ultimos_vistos[:3]
    request.session.modified = True

    return render(request, 'catalogo/detalle.html', {'producto': producto})


def _obtener_carrito(request):
    return request.session.get('carrito', {})


def _guardar_carrito(request, carrito):
    request.session['carrito'] = carrito
    request.session.modified = True


def agregar_al_carrito(request, producto_id):
    if request.method != 'POST':
        return redirect('detalle', producto_id=producto_id)

    producto = next(
        (producto for producto in _productos_disponibles() if producto['id'] == producto_id),
        None,
    )
    if not producto:
        raise Http404('Producto no encontrado en la ferretería')
    if producto['stock'] <= 0:
        messages.error(request, 'Este producto no tiene stock disponible.')
        return redirect('detalle', producto_id=producto_id)

    try:
        cantidad_solicitada = int(request.POST.get('cantidad', ''))
    except (TypeError, ValueError):
        cantidad_solicitada = 0

    if cantidad_solicitada < 1:
        messages.error(request, 'Ingresa una cantidad entera de al menos 1.')
        return redirect('detalle', producto_id=producto_id)

    carrito = _obtener_carrito(request)
    clave_producto = str(producto_id)
    item_existente = carrito.get(clave_producto, {})
    try:
        cantidad_existente = int(item_existente.get('cantidad', 0))
    except (TypeError, ValueError):
        messages.error(request, 'No se pudo validar la cantidad que ya está en el carrito.')
        return redirect('carrito')

    if cantidad_existente < 0:
        messages.error(request, 'No se pudo validar la cantidad que ya está en el carrito.')
        return redirect('carrito')

    cantidad_total = cantidad_existente + cantidad_solicitada
    if cantidad_total <= producto['stock']:
        carrito[clave_producto] = {
            'id': producto['id'],
            'nombre': producto['nombre'],
            'precio': producto['precio'],
            'cantidad': cantidad_total,
            'imagen_url': producto.get('imagen_url', ''),
        }
        _guardar_carrito(request, carrito)
        messages.success(request, f"Se añadieron {cantidad_solicitada} unidad(es) de {producto['nombre']} al carrito.")
        return redirect('carrito')
    else:
        disponibles = max(producto['stock'] - cantidad_existente, 0)
        messages.warning(request, f'Solo puedes añadir {disponibles} unidad(es) más de este producto.')
    return redirect('detalle', producto_id=producto_id)


def carrito(request):
    items = _items_con_subtotales(request)
    total = sum(item['subtotal'] for item in items)
    return render(request, 'catalogo/carrito.html', {'items_carrito': items, 'total_carrito': total})


def _items_con_subtotales(request):
    items = []
    for item in _obtener_carrito(request).values():
        item_con_subtotal = dict(item)
        item_con_subtotal['subtotal'] = item['precio'] * item['cantidad']
        items.append(item_con_subtotal)
    return items


def vaciar_carrito(request):
    if request.method == 'POST':
        request.session.pop('carrito', None)
        messages.success(request, 'El carrito temporal fue vaciado.')
    return redirect('carrito')


def actualizar_cantidad_carrito(request, producto_id):
    if request.method == 'POST':
        carrito = _obtener_carrito(request)
        clave_producto = str(producto_id)
        if clave_producto not in carrito:
            messages.error(request, 'El producto no está en el carrito.')
            return redirect('carrito')

        producto = next(
            (producto for producto in _productos_disponibles() if producto['id'] == producto_id),
            None,
        )
        try:
            cantidad = int(request.POST.get('cantidad', 0))
        except (TypeError, ValueError):
            cantidad = 0

        if cantidad <= 0:
            carrito.pop(clave_producto, None)
            _guardar_carrito(request, carrito)
            messages.info(request, 'Producto eliminado del carrito.')
        elif not producto:
            messages.error(request, 'Producto no encontrado en la ferretería.')
        elif cantidad > producto['stock']:
            messages.warning(request, f"Solo hay {producto['stock']} unidad(es) disponibles.")
        else:
            carrito[clave_producto]['cantidad'] = cantidad
            _guardar_carrito(request, carrito)
            messages.success(request, 'Cantidad actualizada.')
    return redirect('carrito')


def eliminar_del_carrito(request, producto_id):
    if request.method == 'POST':
        carrito = _obtener_carrito(request)
        if carrito.pop(str(producto_id), None) is not None:
            _guardar_carrito(request, carrito)
            messages.success(request, 'Producto eliminado del carrito.')
    return redirect('carrito')


def login(request):
    if request.method == 'POST':
        usuario = request.POST.get('usuario', '').strip()
        contrasena = request.POST.get('contrasena', '')
        usuario_django = authenticate(request, username=usuario, password=contrasena)
        if usuario_django and usuario_django.is_staff:
            auth_login(request, usuario_django)
            request.session['usuario_ficticio'] = usuario_django.get_username()
            messages.success(request, f'Bienvenido/a, {usuario_django.get_username()}.')
            return redirect(request.POST.get('next') or 'admin_landing')

        usuario_registrado = request.session.get('usuario_registrado')
        if (
            usuario
            and usuario_registrado
            and usuario == usuario_registrado.get('usuario')
            and contrasena == usuario_registrado.get('contrasena')
        ):
            request.session['usuario_ficticio'] = usuario
            messages.success(request, f'Bienvenido/a, {usuario}.')
            return redirect(request.POST.get('next') or 'carrito')
        messages.error(request, 'El usuario o la contraseña no son válidos.')
    return render(request, 'catalogo/login.html', {'modo': 'login'})


def registro(request):
    valores = {}
    if request.method == 'POST':
        usuario = request.POST.get('usuario', '').strip()
        correo = request.POST.get('correo', '').strip()
        contrasena = request.POST.get('contrasena', '')
        confirmacion = request.POST.get('confirmacion', '')
        valores = {'usuario': usuario, 'correo': correo}
        correo_valido = True
        if correo:
            try:
                validate_email(correo)
            except ValidationError:
                correo_valido = False
        if not usuario or not contrasena:
            messages.error(request, 'Completa el usuario y la contraseña.')
        elif not correo:
            messages.error(request, 'Ingresa tu correo electrónico.')
        elif not correo_valido:
            messages.error(request, 'Ingresa un correo electrónico válido (ej. nombre@correo.cl).')
        elif contrasena != confirmacion:
            messages.error(request, 'Las contraseñas no coinciden.')
        else:
            request.session['usuario_registrado'] = {
                'usuario': usuario,
                'correo': correo,
                'contrasena': contrasena,
            }
            request.session['usuario_ficticio'] = usuario
            messages.success(request, f'Cuenta simulada creada para {usuario}.')
            return redirect(request.POST.get('next') or 'lista')
    return render(request, 'catalogo/login.html', {'modo': 'registro', 'valores': valores})


def logout(request):
    auth_logout(request)
    request.session.pop('usuario_ficticio', None)
    messages.success(request, 'La sesión simulada fue cerrada.')
    return redirect('lista')


def comprar(request, producto_id):
    if not request.session.get('usuario_ficticio'):
        messages.info(request, 'Inicia sesión para comprar este producto.')
        return redirect(f"{reverse('login')}?next={reverse('comprar', args=[producto_id])}")

    if request.method != 'POST':
        return redirect('detalle', producto_id=producto_id)

    producto = next(
        (producto for producto in _productos_disponibles() if producto['id'] == producto_id),
        None,
    )
    if not producto:
        raise Http404('Producto no encontrado en la ferretería')
    if producto['stock'] <= 0:
        messages.error(request, 'Este producto no tiene stock disponible.')
        return redirect('lista')

    try:
        cantidad = int(request.POST.get('cantidad', ''))
    except (TypeError, ValueError):
        cantidad = 0
    if cantidad < 1:
        messages.error(request, 'Ingresa una cantidad entera de al menos 1.')
        return redirect('detalle', producto_id=producto_id)
    if cantidad > producto['stock']:
        messages.warning(request, f"Solo hay {producto['stock']} unidad(es) disponibles.")
        return redirect('detalle', producto_id=producto_id)

    carrito = _obtener_carrito(request)
    carrito[str(producto_id)] = {
        'id': producto['id'],
        'nombre': producto['nombre'],
        'precio': producto['precio'],
        'cantidad': cantidad,
        'imagen_url': producto.get('imagen_url', ''),
    }
    _guardar_carrito(request, carrito)
    messages.success(request, f"{cantidad} unidad(es) de {producto['nombre']} lista(s) para finalizar la compra.")
    return redirect('checkout')


def pedido_confirmado(request):
    items = request.session.get('ultimo_pedido', [])
    total = sum(item['subtotal'] for item in items)
    return render(request, 'catalogo/pedido_confirmado.html', {
        'items_carrito': items,
        'total_carrito': total,
    })


def checkout(request):
    if not request.session.get('usuario_ficticio'):
        messages.info(request, 'Inicia sesión para finalizar la compra simulada.')
        return redirect(f"{reverse('login')}?next={reverse('checkout')}")

    items = _items_con_subtotales(request)
    if not items:
        messages.info(request, 'Tu carrito está vacío.')
        return redirect('carrito')

    total = sum(item['subtotal'] for item in items)
    if request.method == 'POST':
        usuario = request.user if request.user.is_authenticated else None
        with transaction.atomic():
            productos = {
                producto.pk: producto
                for producto in Producto.objects.filter(
                    pk__in=[item['id'] for item in items],
                    visible=True,
                ).select_for_update()
            }
            for item in items:
                producto = productos.get(item['id'])
                if producto is None or item['cantidad'] > producto.stock:
                    messages.error(
                        request,
                        f"El stock de {item['nombre']} cambió y ya no alcanza para completar el pedido.",
                    )
                    return redirect('carrito')

            for item in items:
                producto = productos[item['id']]
                producto.stock -= item['cantidad']
                producto.save(update_fields=('stock', 'actualizado_en'))

            Pedido.registrar_compra(
                items,
                nombre_cliente=request.session['usuario_ficticio'],
                usuario=usuario,
            )

        request.session['ultimo_pedido'] = items
        request.session.pop('carrito', None)
        messages.success(request, 'Pedido confirmado correctamente (simulación).')
        return redirect('pedido_confirmado')

    return render(request, 'catalogo/checkout.html', {'items_carrito': items, 'total_carrito': total})


def _es_administrador(request):
    """Verifica si el usuario actual posee permisos de staff/administrador."""
    return getattr(request.user, 'is_authenticated', False) and getattr(request.user, 'is_staff', False)


def crear_producto(request):
    """
    Vista para crear un nuevo registro instanciando el formulario vacío.
    Restringida exclusivamente a usuarios con rol de administrador (staff).
    Tras guardarse exitosamente con POST, redirige a la vista del listado principal.
    """
    if not _es_administrador(request):
        messages.error(request, 'Acceso restringido: Se requieren permisos de administrador para agregar productos.')
        return redirect('lista')

    if request.method == 'POST':
        form = ProductoForm(request.POST)
        if form.is_valid():
            producto = form.save()
            messages.success(request, f'Producto "{producto.nombre}" agregado exitosamente.')
            return redirect('lista')
    else:
        form = ProductoForm()

    contexto = {
        'form': form,
        'modo': 'crear',
        'titulo_accion': 'Agregar nuevo producto',
        'subtitulo_accion': 'Completa el formulario para registrar un nuevo material o herramienta en el catálogo técnico.',
        'boton_texto': 'Guardar producto',
        'contenido': cargar_contenido(),
    }
    return render(request, 'catalogo/formulario_producto.html', contexto)


def editar_producto(request, id):
    """
    Vista para editar un registro existente pasando la instancia específica
    (identificada por su ID) al formulario.
    Restringida exclusivamente a usuarios con rol de administrador (staff).
    Tras guardarse exitosamente con POST, redirige a la vista del listado principal.
    """
    if not _es_administrador(request):
        messages.error(request, 'Acceso restringido: Se requieren permisos de administrador para editar productos.')
        return redirect('lista')

    producto = get_object_or_404(Producto, pk=id)
    if request.method == 'POST':
        form = ProductoForm(request.POST, instance=producto)
        if form.is_valid():
            producto = form.save()
            messages.success(request, f'Producto "{producto.nombre}" actualizado exitosamente.')
            return redirect('lista')
    else:
        form = ProductoForm(instance=producto)

    contexto = {
        'form': form,
        'producto': producto,
        'modo': 'editar',
        'titulo_accion': f'Editar producto: {producto.nombre}',
        'subtitulo_accion': 'Modifica los valores del producto y confirma los cambios para actualizar el inventario.',
        'boton_texto': 'Guardar cambios',
        'contenido': cargar_contenido(),
    }
    return render(request, 'catalogo/formulario_producto.html', contexto)


def eliminar_producto(request, id):
    """
    Vista para eliminar el objeto de la base de datos previa confirmación.
    Restringida exclusivamente a usuarios con rol de administrador (staff).
    Tras confirmarse exitosamente con POST, redirige a la vista del listado principal.
    """
    if not _es_administrador(request):
        messages.error(request, 'Acceso restringido: Se requieren permisos de administrador para eliminar productos.')
        return redirect('lista')

    producto = get_object_or_404(Producto, pk=id)
    if request.method == 'POST':
        nombre = producto.nombre
        carrito = request.session.get('carrito', {})
        if str(id) in carrito:
            carrito.pop(str(id), None)
            request.session['carrito'] = carrito
            request.session.modified = True
        producto.delete()
        messages.success(request, f'Producto "{nombre}" eliminado exitosamente del catálogo.')
        return redirect('lista')

    contexto = {
        'producto': producto,
        'contenido': cargar_contenido(),
    }
    return render(request, 'catalogo/eliminar_producto.html', contexto)


def _orden_desde_get(request, permitidos, por_defecto, direccion_defecto='asc'):
    """Lee ?orden=...&dir=... y devuelve (clave, direccion) validados contra una lista blanca."""
    orden = request.GET.get('orden', por_defecto)
    if orden not in permitidos:
        orden = por_defecto
    direccion = request.GET.get('dir', direccion_defecto)
    if direccion not in ('asc', 'desc'):
        direccion = direccion_defecto
    return orden, direccion


ORDEN_RESUMEN = {
    'nombre': 'nombre',
    'productos': 'total_productos',
    'stock': 'stock_total',
    'valor': 'valor_costo',
    'precio': 'promedio_precio',
}


def reporte_resumen(request):
    """
    Reporte 1: Inventario y resultados por categoría (solo administradores).
    - Inventario: annotate por categoría (productos, stock, agotados, críticos, valor a costo y a precio).
    - Ventas: aggregate/annotate sobre DetallePedido de pedidos confirmados (ingresos, costo de venta).
    - Resultados: IVA débito/crédito, margen bruto, IDPC según régimen y utilidad neta estimada (finanzas.py).
    - Gráficos SVG descargables; las tablas se exportan a CSV desde el panel Imprimir / Descargar.
    """
    if not _es_administrador(request):
        messages.error(request, 'Acceso restringido: Los reportes son de uso exclusivo para administradores.')
        return redirect('lista')

    q = request.GET.get('q', '').strip()
    solo_con_stock = request.GET.get('con_stock') == '1'
    orden, direccion = _orden_desde_get(request, ORDEN_RESUMEN, 'nombre')
    regimen = request.GET.get('regimen', finanzas.REGIMEN_POR_DEFECTO)
    if regimen not in finanzas.REGIMENES:
        regimen = finanzas.REGIMEN_POR_DEFECTO
    desde = parse_date(request.GET.get('desde', '').strip() or '')
    hasta = parse_date(request.GET.get('hasta', '').strip() or '')
    try:
        gastos_operacionales = max(int(request.GET.get('gastos', 0) or 0), 0)
    except (TypeError, ValueError):
        gastos_operacionales = 0

    monto = DecimalField(max_digits=16, decimal_places=0)

    # --- Inventario por categoría (annotate) ---
    categorias = Categoria.objects.all()
    if q:
        categorias = categorias.filter(nombre__icontains=q)
    categorias = categorias.annotate(
        total_productos=Count('productos'),
        stock_total=Coalesce(Sum('productos__stock'), 0),
        agotados=Count('productos', filter=Q(productos__stock=0)),
        criticos=Count('productos', filter=Q(productos__stock__gt=0, productos__stock__lte=5)),
        promedio_precio=Avg('productos__precio'),
        valor_costo=Coalesce(Sum(F('productos__costo') * F('productos__stock'), output_field=monto), Value(0, output_field=monto)),
        valor_venta=Coalesce(Sum(F('productos__precio') * F('productos__stock'), output_field=monto), Value(0, output_field=monto)),
    )
    if solo_con_stock:
        categorias = categorias.filter(stock_total__gt=0)
    prefijo = '-' if direccion == 'desc' else ''
    categorias_reporte = list(categorias.order_by(f'{prefijo}{ORDEN_RESUMEN[orden]}', 'nombre'))
    ids = [c.pk for c in categorias_reporte]

    metricas_globales = Producto.objects.filter(categoria_id__in=ids).aggregate(
        gran_total_productos=Count('id'),
        gran_total_stock=Coalesce(Sum('stock'), 0),
        promedio_precio_global=Avg('precio'),
        total_agotados=Count('id', filter=Q(stock=0)),
        valor_costo=Coalesce(Sum(F('costo') * F('stock'), output_field=monto), Value(0, output_field=monto)),
        valor_venta=Coalesce(Sum(F('precio') * F('stock'), output_field=monto), Value(0, output_field=monto)),
    )

    # --- Ventas por categoría (pedidos confirmados, en el rango de fechas) ---
    lineas = DetallePedido.objects.filter(
        pedido__estado=Pedido.Estado.CONFIRMADO,
        producto__categoria_id__in=ids,
    )
    if desde:
        lineas = lineas.filter(pedido__creado_en__date__gte=desde)
    if hasta:
        lineas = lineas.filter(pedido__creado_en__date__lte=hasta)
    ventas_por_categoria = {
        fila['producto__categoria']: fila
        for fila in lineas.values('producto__categoria').annotate(
            unidades=Sum('cantidad'),
            ventas_brutas=Sum(F('cantidad') * F('precio_unitario'), output_field=monto),
            costo_venta=Sum(F('cantidad') * F('costo_unitario'), output_field=monto),
        )
    }

    valor_total = metricas_globales['valor_costo'] or 0
    for cat in categorias_reporte:
        venta = ventas_por_categoria.get(cat.pk, {})
        cat.participacion = finanzas.margen_porcentual(cat.valor_costo, valor_total)
        cat.unidades_vendidas = venta.get('unidades') or 0
        cat.ventas_brutas = venta.get('ventas_brutas') or 0
        cat.ventas_netas = finanzas.neto_desde_bruto(cat.ventas_brutas)
        cat.costo_venta = venta.get('costo_venta') or 0
        cat.margen_bruto = cat.ventas_netas - cat.costo_venta
        cat.margen_pct = finanzas.margen_porcentual(cat.margen_bruto, cat.ventas_netas)

    resultados = finanzas.estado_resultados(
        sum(c.ventas_brutas for c in categorias_reporte),
        sum(c.costo_venta for c in categorias_reporte),
        gastos_operacionales,
        regimen,
    )
    resultados['unidades_vendidas'] = sum(c.unidades_vendidas for c in categorias_reporte)

    con_ventas = [c for c in categorias_reporte if c.ventas_brutas]
    graficos_svg = {
        'resultados_categoria': graficos.barras_agrupadas(
            [c.nombre for c in con_ventas],
            [
                ('Ingresos netos', '#20292d', [c.ventas_netas for c in con_ventas]),
                ('Costo de venta', '#c84a3a', [c.costo_venta for c in con_ventas]),
                ('Margen bruto', '#2e8b57', [c.margen_bruto for c in con_ventas]),
            ],
            'Ingresos netos vs costo de venta por categoría',
        ) if con_ventas else '',
        'cascada': graficos.cascada(
            [
                ('Ventas netas', resultados['ventas_netas'], 'total'),
                ('Costo de venta', resultados['costo_venta'], 'resta'),
                ('Gastos operac.', resultados['gastos_operacionales'], 'resta'),
                ('Impuesto renta', resultados['impuesto_renta'], 'resta'),
                ('Utilidad neta', resultados['utilidad_neta'], 'total'),
            ],
            'Estado de resultados: de las ventas a la utilidad neta',
        ),
        'inventario': graficos.dona(
            [(c.nombre, c.valor_costo) for c in sorted(categorias_reporte, key=lambda c: -c.valor_costo) if c.valor_costo],
            'Valor del inventario a costo por categoría',
            centro=graficos._clp(valor_total),
        ) if valor_total else '',
    }

    contexto = {
        'categorias_reporte': categorias_reporte,
        'metricas_globales': metricas_globales,
        'resultados': resultados,
        'graficos': graficos_svg,
        'regimenes': finanzas.REGIMENES,
        'regimen': regimen,
        'regimen_nombre': finanzas.REGIMENES[regimen]['nombre'],
        'tasa_iva_pct': int(finanzas.TASA_IVA * 100),
        'gastos': gastos_operacionales,
        'desde': desde.isoformat() if desde else '',
        'hasta': hasta.isoformat() if hasta else '',
        'q': q,
        'solo_con_stock': solo_con_stock,
        'orden': orden,
        'direccion': direccion,
        'titulo_reporte': 'Inventario y resultados por categoría',
        'subtitulo_reporte': 'Dónde está invertido el inventario, cuánto vende cada categoría y qué queda después de IVA, costos e impuestos.',
        'contenido': cargar_contenido(),
    }
    return render(request, 'catalogo/reporte_resumen.html', contexto)


ORDEN_CRITICO = {
    'stock': 'stock',
    'nombre': 'nombre',
    'categoria': 'categoria__nombre',
    'precio': 'precio',
}


def reporte_critico(request):
    """
    Vista del Reporte 2 (Filtrado):
    Restringida exclusivamente a administradores.
    Lista los productos con stock igual o menor al umbral (filter) y permite un doble filtro
    (umbral + categoría). El orden (order_by) puede ser por stock, nombre, categoría o precio.
    """
    if not _es_administrador(request):
        messages.error(request, 'Acceso restringido: El reporte de stock crítico es de uso exclusivo para administradores.')
        return redirect('lista')

    try:
        umbral = int(request.GET.get('umbral', 5))
        if umbral < 0:
            umbral = 5
    except (TypeError, ValueError):
        umbral = 5

    categoria_id = request.GET.get('categoria', '').strip()
    categoria_id = int(categoria_id) if categoria_id.isdigit() else None
    orden, direccion = _orden_desde_get(request, ORDEN_CRITICO, 'stock')

    productos_criticos = Producto.objects.filter(stock__lte=umbral).select_related('categoria')
    if categoria_id is not None:
        productos_criticos = productos_criticos.filter(categoria_id=categoria_id)

    campo = ORDEN_CRITICO[orden]
    prefijo = '-' if direccion == 'desc' else ''
    criterios = [f'{prefijo}{campo}']
    if campo != 'nombre':
        criterios.append('nombre')
    productos_criticos = productos_criticos.order_by(*criterios)

    total_criticos = productos_criticos.count()
    total_agotados = productos_criticos.filter(stock=0).count()

    contexto = {
        'productos_criticos': productos_criticos,
        'umbral': umbral,
        'categorias': Categoria.objects.all(),
        'categoria_id': categoria_id,
        'orden': orden,
        'direccion': direccion,
        'total_criticos': total_criticos,
        'total_agotados': total_agotados,
        'titulo_reporte': 'Reporte de Stock Crítico y Reposición',
        'subtitulo_reporte': f'Listado prioritario de artículos con inventario igual o inferior a {umbral} unidades.',
        'contenido': cargar_contenido(),
    }
    return render(request, 'catalogo/reporte_critico.html', contexto)


ORDEN_VENTAS = {
    'fecha': 'creado_en',
    'total': 'total',
    'cliente': 'nombre_cliente',
    'estado': 'estado',
}


def ventas(request):
    """
    Vista de ventas (solo administradores): lista los pedidos con doble filtro
    (estado y cliente, más rango de fechas opcional), ordenamiento y totales calculados
    con aggregate/annotate. El total vendido solo suma pedidos confirmados.
    """
    if not _es_administrador(request):
        messages.error(request, 'Acceso restringido: Las ventas son de uso exclusivo para administradores.')
        return redirect('lista')

    estado = request.GET.get('estado', '').strip()
    if estado not in Pedido.Estado.values:
        estado = ''
    cliente = request.GET.get('cliente', '').strip()
    desde = parse_date(request.GET.get('desde', '').strip() or '')
    hasta = parse_date(request.GET.get('hasta', '').strip() or '')
    orden, direccion = _orden_desde_get(request, ORDEN_VENTAS, 'fecha', 'desc')

    pedidos = Pedido.objects.all()
    if estado:
        pedidos = pedidos.filter(estado=estado)
    if cliente:
        pedidos = pedidos.filter(nombre_cliente__icontains=cliente)
    if desde:
        pedidos = pedidos.filter(creado_en__date__gte=desde)
    if hasta:
        pedidos = pedidos.filter(creado_en__date__lte=hasta)

    prefijo = '-' if direccion == 'desc' else ''
    listado = pedidos.prefetch_related('detalles').order_by(f'{prefijo}{ORDEN_VENTAS[orden]}', '-pk')

    confirmados = Q(estado=Pedido.Estado.CONFIRMADO)
    totales = pedidos.aggregate(
        cantidad_pedidos=Count('id'),
        cantidad_confirmados=Count('id', filter=confirmados),
        total_vendido=Sum('total', filter=confirmados),
        ticket_promedio=Avg('total', filter=confirmados),
    )

    contexto = {
        'pedidos': listado,
        'totales': totales,
        'estados': Pedido.Estado.choices,
        'estado': estado,
        'cliente': cliente,
        'desde': desde.isoformat() if desde else '',
        'hasta': hasta.isoformat() if hasta else '',
        'orden': orden,
        'direccion': direccion,
        'titulo_reporte': 'Ventas y Pedidos',
        'subtitulo_reporte': 'Pedidos registrados en el sitio, con el total vendido calculado desde la base de datos.',
        'contenido': cargar_contenido(),
    }
    return render(request, 'catalogo/ventas.html', contexto)


ORDEN_VENTAS_PRODUCTOS = {
    'fecha': 'pedido__creado_en',
    'producto': 'nombre_producto',
    'categoria': 'categoria_nombre',
    'cantidad': 'cantidad',
    'subtotal': 'importe',
}


PALETA_GRAFICOS = [
    '#f9b313', '#20292d', '#2e8b57', '#c84a3a', '#3b7dd8', '#8a5a00', '#7a8a8f', '#9b59b6',
    '#17a2a2', '#e67e22', '#5d6d7e', '#c0392b', '#27ae60', '#2c3e8f', '#b7950b',
]


def _con_porcentaje(filas, campo, referencia):
    """Agrega a cada fila el % de `campo` respecto de `referencia` (para dibujar barras)."""
    for fila in filas:
        valor = fila[campo] or 0
        fila['porcentaje'] = round(float(valor) * 100 / float(referencia), 1) if referencia else 0
    return filas


def ventas_productos(request):
    """
    Ventas descompuestas por producto (solo administradores).
    Cada fila es un producto vendido dentro de un pedido (DetallePedido), lo que permite
    buscar por nombre y categoría y calcular los materiales más comprados.
    Los totales, rankings y series se calculan con aggregate/annotate del ORM.
    """
    if not _es_administrador(request):
        messages.error(request, 'Acceso restringido: Las ventas son de uso exclusivo para administradores.')
        return redirect('lista')

    q = request.GET.get('q', '').strip()
    categoria_id = request.GET.get('categoria', '').strip()
    categoria_id = int(categoria_id) if categoria_id.isdigit() else None
    estado = request.GET.get('estado', Pedido.Estado.CONFIRMADO).strip()
    if estado not in Pedido.Estado.values and estado != 'todos':
        estado = Pedido.Estado.CONFIRMADO
    desde = parse_date(request.GET.get('desde', '').strip() or '')
    hasta = parse_date(request.GET.get('hasta', '').strip() or '')
    orden, direccion = _orden_desde_get(request, ORDEN_VENTAS_PRODUCTOS, 'fecha', 'desc')

    subtotal = ExpressionWrapper(
        F('cantidad') * F('precio_unitario'),
        output_field=DecimalField(max_digits=14, decimal_places=0),
    )
    lineas = DetallePedido.objects.annotate(
        importe=subtotal,
        categoria_nombre=Coalesce('producto__categoria__nombre', Value('Sin categoría')),
    )
    if estado != 'todos':
        lineas = lineas.filter(pedido__estado=estado)
    if q:
        lineas = lineas.filter(nombre_producto__icontains=q)
    if categoria_id is not None:
        lineas = lineas.filter(producto__categoria_id=categoria_id)
    if desde:
        lineas = lineas.filter(pedido__creado_en__date__gte=desde)
    if hasta:
        lineas = lineas.filter(pedido__creado_en__date__lte=hasta)

    totales = lineas.aggregate(
        unidades=Sum('cantidad'),
        ingresos=Sum('importe'),
        lineas=Count('id'),
        pedidos=Count('pedido', distinct=True),
        productos_distintos=Count('nombre_producto', distinct=True),
    )
    ingresos_totales = totales['ingresos'] or 0
    totales['ticket_linea'] = (ingresos_totales / totales['lineas']) if totales['lineas'] else 0

    # Ranking de materiales más comprados (por unidades)
    top_productos = list(
        lineas.values('nombre_producto', 'categoria_nombre')
        .annotate(unidades=Sum('cantidad'), ingresos=Sum('importe'), pedidos=Count('pedido', distinct=True))
        .order_by('-unidades', '-ingresos', 'nombre_producto')[:10]
    )
    _con_porcentaje(top_productos, 'unidades', top_productos[0]['unidades'] if top_productos else 0)

    # Participación de cada categoría en los ingresos
    por_categoria = list(
        lineas.values('categoria_nombre')
        .annotate(unidades=Sum('cantidad'), ingresos=Sum('importe'), productos=Count('nombre_producto', distinct=True))
        .order_by('-ingresos', 'categoria_nombre')
    )
    _con_porcentaje(por_categoria, 'ingresos', ingresos_totales)
    # Gráfico de dona: cada categoría ocupa un tramo de un conic-gradient de CSS
    tramos, acumulado = [], 0.0
    for indice, fila in enumerate(por_categoria):
        fila['color'] = PALETA_GRAFICOS[indice % len(PALETA_GRAFICOS)]
        fin = acumulado + fila['porcentaje']
        tramos.append(f"{fila['color']} {acumulado:.1f}% {fin:.1f}%")
        acumulado = fin
    dona_gradiente = ', '.join(tramos)

    # Evolución diaria de ingresos (últimos 30 días con ventas)
    por_dia = list(
        lineas.annotate(dia=TruncDate('pedido__creado_en'))
        .values('dia')
        .annotate(ingresos=Sum('importe'), unidades=Sum('cantidad'))
        .order_by('-dia')[:30]
    )[::-1]
    _con_porcentaje(por_dia, 'ingresos', max((d['ingresos'] or 0 for d in por_dia), default=0))

    prefijo = '-' if direccion == 'desc' else ''
    listado = lineas.select_related('pedido').order_by(f'{prefijo}{ORDEN_VENTAS_PRODUCTOS[orden]}', '-pk')

    contexto = {
        'lineas': listado,
        'totales': totales,
        'top_productos': top_productos,
        'por_categoria': por_categoria,
        'por_dia': por_dia,
        'dona_gradiente': dona_gradiente,
        'categorias': Categoria.objects.order_by('nombre'),
        'estados': Pedido.Estado.choices,
        'q': q,
        'categoria_id': categoria_id,
        'estado': estado,
        'desde': desde.isoformat() if desde else '',
        'hasta': hasta.isoformat() if hasta else '',
        'orden': orden,
        'direccion': direccion,
        'titulo_reporte': 'Productos vendidos',
        'subtitulo_reporte': 'Cada pedido descompuesto en sus productos: qué materiales se compran más y en qué categorías.',
        'contenido': cargar_contenido(),
    }
    return render(request, 'catalogo/ventas_productos.html', contexto)


def contacto(request):
    """
    Vista para canalizar consultas y cotizaciones de clientes.
    Procesa ConsultaClienteForm vía POST, guarda en la base de datos y
    administra el contador de visitas a la sección mediante request.session.
    """
    # Funcionalidad de request.session: contador de visitas a la vista de contacto
    visitas = request.session.get('contador_visitas_contacto', 0) + 1
    request.session['contador_visitas_contacto'] = visitas
    request.session.modified = True

    # Recuperar los últimos productos visualizados guardados en sesión
    ultimos_vistos_ids = request.session.get('ultimos_vistos', [])
    ultimos_vistos = Producto.objects.filter(pk__in=ultimos_vistos_ids, visible=True)

    if request.method == 'POST':
        form = ConsultaClienteForm(request.POST)
        if form.is_valid():
            consulta = form.save()
            messages.success(
                request,
                f'¡Gracias por contactarnos, {consulta.nombre}! Tu consulta ha sido enviada exitosamente. '
                'Un asesor técnico de Ferretería Caro-Kahn responderá a tu correo a la brevedad.',
            )
            return redirect('contacto')
        else:
            messages.error(request, 'Por favor corrige los errores señalados a continuación en el formulario.')
    else:
        # Preseleccionar producto de interés si viene en el parámetro ?producto=ID
        initial_data = {}
        producto_id = request.GET.get('producto')
        if producto_id:
            try:
                initial_data['producto_interes'] = int(producto_id)
            except (ValueError, TypeError):
                pass
        form = ConsultaClienteForm(initial=initial_data)

    contexto = {
        'form': form,
        'visitas': visitas,
        'ultimos_vistos': ultimos_vistos,
        'titulo_pagina': 'Contacto y Asesoría Técnica',
        'subtitulo_pagina': 'Envíanos tus consultas técnicas, solicitudes de cotización o requerimientos de materiales.',
        'contenido': cargar_contenido(),
    }
    return render(request, 'catalogo/contacto.html', contexto)


def admin_consultas(request):
    """Bandeja de consultas técnicas de clientes, solo para administradores."""
    if not _es_administrador(request):
        messages.error(request, 'Debes iniciar sesión con una cuenta administradora.')
        return redirect(f"{reverse('login')}?next={reverse('admin_consultas')}")

    estado = request.GET.get('estado', 'pendientes')
    consultas = ConsultaCliente.objects.select_related('producto_interes', 'respondida_por')
    total_pendientes = consultas.filter(respondida_en__isnull=True).count()
    total_respondidas = consultas.filter(respondida_en__isnull=False).count()
    if estado == 'respondidas':
        consultas = consultas.filter(respondida_en__isnull=False)
    elif estado == 'todas':
        pass
    else:
        estado = 'pendientes'
        consultas = consultas.filter(respondida_en__isnull=True)

    contexto = {
        'consultas': consultas,
        'estado': estado,
        'total_pendientes': total_pendientes,
        'total_respondidas': total_respondidas,
        'total_todas': total_pendientes + total_respondidas,
        'contenido': cargar_contenido(),
    }
    return render(request, 'catalogo/admin_consultas.html', contexto)


def responder_consulta(request, id):
    """Permite al administrador responder una consulta; guarda y envía la respuesta por correo."""
    if not _es_administrador(request):
        messages.error(request, 'Debes iniciar sesión con una cuenta administradora.')
        return redirect(f"{reverse('login')}?next={reverse('admin_consultas')}")

    consulta = get_object_or_404(ConsultaCliente.objects.select_related('producto_interes'), pk=id)

    if request.method == 'POST':
        form = RespuestaConsultaForm(request.POST)
        if form.is_valid():
            texto = form.cleaned_data['respuesta'].strip()
            consulta.respuesta = texto
            consulta.respondida_en = timezone.now()
            consulta.respondida_por = request.user
            consulta.save(update_fields=['respuesta', 'respondida_en', 'respondida_por'])
            RegistroAdministrativo.registrar(
                usuario=request.user,
                accion=RegistroAdministrativo.Accion.ACTUALIZACION,
                modelo="ConsultaCliente",
                objeto_id=consulta.pk,
                resumen=f"Se respondió la consulta de {consulta.nombre} ({consulta.correo}).",
            )
            marca = cargar_contenido().get('marca', 'Ferretería Caro-Kahn')
            cuerpo = (
                f"Hola {consulta.nombre},\n\n{texto}\n\n"
                f"--- Tu consulta original ---\n{consulta.mensaje}\n\n"
                f"Saludos cordiales,\nEquipo técnico de {marca}"
            )
            try:
                send_mail(
                    subject=f"Respuesta a tu consulta técnica — {marca}",
                    message=cuerpo,
                    from_email=None,
                    recipient_list=[consulta.correo],
                )
                messages.success(request, f'Respuesta enviada a {consulta.correo}.')
            except Exception:
                messages.warning(
                    request,
                    'La respuesta quedó guardada, pero no se pudo enviar el correo. '
                    'Revisa la configuración de correo o contacta al cliente manualmente.',
                )
            return redirect('admin_consultas')
        messages.error(request, 'Escribe una respuesta de al menos 10 caracteres.')
    else:
        form = RespuestaConsultaForm()

    contexto = {
        'consulta': consulta,
        'form': form,
        'contenido': cargar_contenido(),
    }
    return render(request, 'catalogo/responder_consulta.html', contexto)


def terminos(request):
    """Términos y condiciones: el texto se edita desde el Panel de administración."""
    registro = ContenidoSitio.objects.filter(clave='terminos_texto').first()
    return render(request, 'catalogo/terminos.html', {
        'actualizado': registro.actualizado_en if registro else None,
    })


def _cuenta_actual(request):
    """Cuenta con la que se inició sesión (misma convención que el checkout)."""
    cuenta = request.session.get('usuario_ficticio')
    if not cuenta and request.user.is_authenticated:
        cuenta = request.user.get_username()
    return cuenta or ''


def _redirigir_a_login(request, nombre_ruta):
    messages.info(request, 'Inicia sesión para solicitar o revisar tus despachos.')
    return redirect(f"{reverse('login')}?next={reverse(nombre_ruta)}")


def despacho(request):
    """Calculadora pública: tarifa fija + km de la comuna + kg de carga estimada."""
    config = ConfiguracionDespacho.obtener()
    zonas = ZonaDespacho.objects.filter(activa=True)
    unidades_carrito = calculo_despacho.unidades_en_carrito(_obtener_carrito(request))

    comuna_id = request.GET.get('comuna', '').strip()
    km_manual = request.GET.get('km', '').strip()
    unidades = request.GET.get('unidades', '').strip() or str(unidades_carrito or 1)

    resultado = error = zona = None
    if comuna_id or km_manual:
        km = km_manual
        if comuna_id:
            zona = zonas.filter(pk=comuna_id).first() if comuna_id.isdigit() else None
            if zona is None:
                error = 'Elige una comuna de la lista o ingresa la distancia en kilómetros.'
            else:
                km = zona.km
        if error is None:
            try:
                resultado = calculo_despacho.calcular_despacho(km, unidades, config)
            except calculo_despacho.DespachoInvalido as problema:
                error = str(problema)

    referencia = []
    for una_zona in zonas:
        try:
            referencia.append({
                'zona': una_zona,
                'costo': calculo_despacho.calcular_despacho(una_zona.km, 5, config)['total'],
            })
        except calculo_despacho.DespachoInvalido:
            continue

    return render(request, 'catalogo/despacho.html', {
        'config': config,
        'zonas': zonas,
        'zona': zona,
        'comuna_id': comuna_id,
        'km': km_manual,
        'unidades': unidades,
        'resultado': resultado,
        'error': error,
        'referencia': referencia,
        'peso_ejemplo': (config.peso_promedio_kg * 5).normalize(),
    })


def solicitar_despacho(request):
    """Formulario de despacho: queda asociado a la cuenta con la que se inició sesión."""
    cuenta = _cuenta_actual(request)
    if not cuenta:
        return _redirigir_a_login(request, 'despacho_solicitar')

    config = ConfiguracionDespacho.obtener()
    registrada = request.session.get('usuario_registrado') or {}
    correo = registrada.get('correo', '') or getattr(request.user, 'email', '')

    if request.method == 'POST':
        form = SolicitudDespachoForm(request.POST, cuenta=cuenta, config=config)
        if form.is_valid():
            calculo = form.calculo
            solicitud = form.save(commit=False)
            solicitud.cuenta = cuenta
            solicitud.usuario = request.user if request.user.is_authenticated else None
            solicitud.correo = correo
            solicitud.km = calculo['km']
            solicitud.peso_kg = calculo['peso_kg']
            solicitud.costo_fijo = calculo['fijo']
            solicitud.costo_km = calculo['por_km']
            solicitud.costo_peso = calculo['por_peso']
            solicitud.total = calculo['total']
            solicitud.neto = calculo['neto']
            solicitud.iva = calculo['iva']
            solicitud.save()
            messages.success(
                request,
                f'Recibimos tu solicitud de despacho a {solicitud.comuna.comuna}. '
                'Te contactaremos para confirmar la fecha.',
            )
            return redirect('despacho_solicitudes')
        messages.error(request, 'Revisa los datos señalados en el formulario.')
    else:
        unidades = calculo_despacho.unidades_en_carrito(_obtener_carrito(request)) or 1
        inicial = {'nombre_contacto': cuenta, 'unidades': request.GET.get('unidades') or unidades}
        if request.GET.get('comuna', '').isdigit():
            inicial['comuna'] = int(request.GET['comuna'])
        form = SolicitudDespachoForm(initial=inicial, cuenta=cuenta, config=config)

    return render(request, 'catalogo/despacho_solicitar.html', {
        'form': form,
        'cuenta': cuenta,
        'correo': correo,
        'config': config,
    })


def despacho_solicitudes(request):
    """Solicitudes de despacho de la cuenta con sesión iniciada."""
    cuenta = _cuenta_actual(request)
    if not cuenta:
        return _redirigir_a_login(request, 'despacho_solicitudes')
    solicitudes = SolicitudDespacho.objects.filter(cuenta=cuenta).select_related('comuna', 'pedido')
    return render(request, 'catalogo/despacho_solicitudes.html', {
        'solicitudes': solicitudes,
        'cuenta': cuenta,
    })
