from decimal import Decimal

from django.conf import settings
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.contrib import admin
from django.contrib.sessions.models import Session
from django.utils import timezone

from .forms import ConsultaClienteForm, ProductoForm
from .models import (
    Categoria,
    ConsultaCliente,
    ContenidoSitio,
    DetallePedido,
    Pedido,
    Producto,
    RegistroAdministrativo,
)
from .views import cargar_contenido


class LandingPageTests(TestCase):
    def test_landingpage_usa_hojas_de_estilo_modulares(self):
        response = self.client.get(reverse("inicio"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "catalogo/css/base.css")
        self.assertContains(response, "catalogo/css/home.css")
        self.assertContains(response, "Soluciones por categoría")
        self.assertNotContains(response, "<style")

    def test_cada_categoria_tiene_estilo_propio_y_conteo_real(self):
        response = self.client.get(reverse("inicio"))
        categorias = response.context["categorias"]

        self.assertEqual(len(categorias), 15)
        self.assertEqual(
            len({categoria["estilo"] for categoria in categorias}),
            len(categorias),
        )
        self.assertEqual(
            sum(categoria["cantidad"] for categoria in categorias),
            response.context["total_productos"],
        )
        self.assertContains(response, "categoria-card--seguridad-industrial")

    def test_ctas_de_portada_enlazan_a_catalogo_y_carrito(self):
        response = self.client.get(reverse("inicio"))

        self.assertContains(response, 'class="boton-detalle" href="/catalogo/"')
        self.assertContains(response, 'class="boton-secundario-home" href="/catalogo/carrito/"')
        self.assertContains(response, 'class="panel-enlace" href="/catalogo/"')
        self.assertContains(response, 'class="enlace-seccion" href="/catalogo/"')
        self.assertEqual(
            self.client.get(reverse("lista")).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(reverse("carrito")).status_code,
            200,
        )

    def test_ficha_producto_carga_estilos_y_conserva_acciones(self):
        response = self.client.get(reverse("detalle", args=[2]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "catalogo/css/detalle.css")
        self.assertContains(
            response,
            f'action="{reverse("agregar_al_carrito", args=[2])}"',
        )
        self.assertContains(response, 'name="cantidad"')
        self.assertContains(response, "Volver al catálogo")
        self.assertNotContains(response, "<style")

    def test_catalogo_separa_enlace_de_detalle_y_formulario_de_carrito(self):
        response = self.client.get(reverse("lista"))

        self.assertContains(
            response,
            f'href="{reverse("detalle", args=[1])}">Ver detalle</a>',
        )
        self.assertContains(
            response,
            f'action="{reverse("agregar_al_carrito", args=[1])}"',
        )
        self.assertContains(response, ">Agregar al carrito</button>")


class AdministracionPaginaModelTests(TestCase):
    def test_panel_admin_muestra_menu_modular_y_secciones_navegables(self):
        usuario = get_user_model().objects.create_user(
            username="admin-panel",
            is_staff=True,
        )
        self.client.force_login(usuario)

        response = self.client.get(reverse("admin_landing"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "catalogo/css/admin.css")
        self.assertContains(response, 'aria-label="Secciones de administración"')
        self.assertContains(response, 'href="#productos-admin"')
        self.assertContains(response, 'id="contenido-admin"')
        self.assertContains(response, reverse("crear_producto"))
        # El inventario se muestra en tabla, sin un formulario por producto
        self.assertContains(response, 'class="admin-tabla"')
        self.assertNotContains(response, 'value="guardar_producto"')
        self.assertNotContains(response, "<style")

    def test_contenido_persistido_sobrescribe_valor_predeterminado(self):
        ContenidoSitio.objects.update_or_create(
            clave="marca",
            defaults={"valor": "Ferretería actualizada"},
        )

        self.assertEqual(
            cargar_contenido()["marca"],
            "Ferretería actualizada",
        )

    def test_registrar_accion_admin_asocia_usuario(self):
        usuario = get_user_model().objects.create_user(username="administrador")

        registro = RegistroAdministrativo.registrar(
            usuario=usuario,
            accion=RegistroAdministrativo.Accion.ACTUALIZACION,
            modelo="ContenidoSitio",
            objeto_id=12,
            resumen="Se editó la marca del sitio.",
        )

        self.assertEqual(registro.usuario, usuario)
        self.assertEqual(registro.objeto_id, "12")

    def test_indice_admin_muestra_solo_productos_del_catalogo(self):
        usuario = get_user_model().objects.create_superuser(
            username="superadmin-indice",
            email="superadmin@example.com",
            password="clave-segura",
        )
        self.client.force_login(usuario)

        response = self.client.get(reverse("admin:index"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.status_code, 200)
        self.assertIn(Producto, admin.site._registry)
        self.assertContains(
            response,
            reverse("admin:catalogo_producto_changelist"),
        )
        for modelo in (
            Categoria,
            ContenidoSitio,
            DetallePedido,
            Pedido,
            RegistroAdministrativo,
        ):
            with self.subTest(modelo=modelo.__name__):
                self.assertNotIn(modelo, admin.site._registry)

    def test_registros_json_se_importan_y_en_admin_solo_aparecen_productos(self):
        usuario = get_user_model().objects.create_superuser(
            username="superadmin-catalogo",
            email="catalogo@example.com",
            password="clave-segura",
        )
        self.client.force_login(usuario)

        productos = self.client.get(reverse("admin:catalogo_producto_changelist"))
        indice = self.client.get(reverse("admin:index"))

        self.assertEqual(Producto.objects.count(), 41)
        self.assertEqual(Categoria.objects.count(), 15)
        self.assertEqual(ContenidoSitio.objects.count(), 30)
        self.assertContains(productos, "Martillo de carpintero 16 oz")
        self.assertContains(indice, reverse("admin:catalogo_producto_changelist"))
        self.assertNotContains(indice, "categorías")
        self.assertNotContains(indice, "pedidos")
        self.assertNotContains(indice, "contenidos del sitio")

    def test_editar_producto_en_admin_actualiza_catalogo_publico(self):
        usuario = get_user_model().objects.create_superuser(
            username="superadmin-producto",
            email="producto@example.com",
            password="clave-segura",
        )
        self.client.force_login(usuario)
        producto = Producto.objects.get(pk=1)

        response = self.client.post(
            reverse("admin:catalogo_producto_change", args=[producto.pk]),
            {
                "nombre": "Martillo actualizado desde Admin",
                "categoria": str(producto.categoria_id),
                "precio": "8990",
                "stock": "21",
                "imagen_url": producto.imagen_url,
                "imagen_archivo": producto.imagen_archivo,
                "descripcion": "Actualizado en Django Admin",
                "visible": "on",
                "_save": "Guardar",
            },
        )

        self.assertEqual(response.status_code, 302)
        producto.refresh_from_db()
        self.assertEqual(producto.nombre, "Martillo actualizado desde Admin")
        pagina_catalogo = self.client.get(reverse("lista"))
        self.assertContains(pagina_catalogo, "Martillo actualizado desde Admin")

    def test_lista_admin_permite_editar_precio_stock_y_visibilidad(self):
        usuario = get_user_model().objects.create_superuser(
            username="superadmin-edicion-rapida",
            email="edicion-rapida@example.com",
            password="clave-segura",
        )
        self.client.force_login(usuario)
        producto = Producto.objects.get(pk=1)
        url = reverse("admin:catalogo_producto_changelist")
        pagina = self.client.get(url)

        self.assertContains(pagina, 'id="id_form-0-precio"')
        self.assertContains(pagina, 'id="id_form-0-stock"')
        self.assertContains(pagina, 'id="id_form-0-visible"')

        respuesta = self.client.post(url, {
            "form-TOTAL_FORMS": "1",
            "form-INITIAL_FORMS": "1",
            "form-MIN_NUM_FORMS": "0",
            "form-MAX_NUM_FORMS": "1000",
            "form-0-id": str(producto.pk),
            "form-0-precio": "9990",
            "form-0-stock": "19",
            "form-0-visible": "on",
            "_save": "Guardar",
        })

        self.assertEqual(respuesta.status_code, 302)
        producto.refresh_from_db()
        self.assertEqual(producto.precio, Decimal("9990"))
        self.assertEqual(producto.stock, 19)
        self.assertTrue(producto.visible)

    def test_usuario_staff_puede_hacer_crud_de_productos_en_admin(self):
        usuario = get_user_model().objects.create_user(
            username="staff-crud-productos",
            is_staff=True,
        )
        self.client.force_login(usuario)
        categoria = Categoria.objects.first()
        producto_url = reverse("admin:catalogo_producto_changelist")

        indice = self.client.get(reverse("admin:index"))
        self.assertContains(indice, producto_url)
        listado = self.client.get(producto_url)
        self.assertEqual(listado.status_code, 200)
        self.assertContains(listado, "Martillo de carpintero 16 oz")

        alta = self.client.post(
            reverse("admin:catalogo_producto_add"),
            {
                "nombre": "Producto creado desde Admin",
                "categoria": str(categoria.pk),
                "precio": "12500",
                "stock": "8",
                "imagen_url": "",
                "imagen_archivo": "",
                "descripcion": "Prueba de alta desde Django Admin",
                "visible": "on",
                "_save": "Guardar",
            },
        )
        self.assertEqual(alta.status_code, 302)
        producto = Producto.objects.get(nombre="Producto creado desde Admin")

        edicion = self.client.post(
            reverse("admin:catalogo_producto_change", args=[producto.pk]),
            {
                "nombre": "Producto editado desde Admin",
                "categoria": str(categoria.pk),
                "precio": "15000",
                "stock": "6",
                "imagen_url": "",
                "imagen_archivo": "",
                "descripcion": "Prueba de edición desde Django Admin",
                "visible": "on",
                "_save": "Guardar",
            },
        )
        self.assertEqual(edicion.status_code, 302)
        producto.refresh_from_db()
        self.assertEqual(producto.nombre, "Producto editado desde Admin")

        url_eliminar = reverse("admin:catalogo_producto_delete", args=[producto.pk])
        confirmacion = self.client.get(url_eliminar)
        self.assertEqual(confirmacion.status_code, 200)
        eliminacion = self.client.post(url_eliminar, {"post": "yes"})
        self.assertEqual(eliminacion.status_code, 302)
        self.assertFalse(Producto.objects.filter(pk=producto.pk).exists())

    def test_panel_guarda_contenido_y_registra_auditoria(self):
        usuario = get_user_model().objects.create_user(
            username="editor",
            password="clave",
            is_staff=True,
        )
        self.client.force_login(usuario)

        response = self.client.post(
            reverse("admin_landing"),
            {
                "accion": "guardar_contenido",
                "marca": "Nueva marca",
            },
        )

        # Patrón POST/Redirect/GET: vuelve a la sección de textos del panel
        self.assertRedirects(response, reverse("admin_landing") + "#contenido-admin", fetch_redirect_response=False)
        self.assertEqual(
            ContenidoSitio.objects.get(clave="marca").valor,
            "Nueva marca",
        )
        self.assertEqual(
            RegistroAdministrativo.objects.filter(usuario=usuario).count(),
            1,
        )

    def test_admin_catalogo_oculta_modelos_que_no_son_productos(self):
        usuario = get_user_model().objects.create_superuser(
            username="root",
            email="root@example.com",
            password="clave",
        )
        self.client.force_login(usuario)

        response = self.client.get(reverse("admin:index"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            reverse("admin:catalogo_producto_changelist"),
        )
        self.assertNotContains(response, "Contenido del sitio")
        self.assertNotContains(response, "Registro administrativo")


class CatalogoModelTests(TestCase):
    def test_registrar_compra_guarda_total_detalles_y_historial(self):
        usuario = get_user_model().objects.create_user(username='cliente')
        pedido = Pedido.registrar_compra(
            [{
                'id': 123,
                'nombre': 'Producto histórico',
                'precio': 1250,
                'cantidad': 2,
            }],
            nombre_cliente='cliente',
            usuario=usuario,
        )

        self.assertEqual(pedido.estado, Pedido.Estado.CONFIRMADO)
        self.assertEqual(pedido.total, Decimal('2500'))
        self.assertEqual(pedido.detalles.count(), 1)
        self.assertEqual(pedido.detalles.first().subtotal, Decimal('2500'))
        self.assertEqual(list(usuario.pedidos.all()), [pedido])

    def test_registrar_compra_vacia_falla_sin_guardar_pedido(self):
        with self.assertRaisesMessage(ValueError, 'sin productos'):
            Pedido.registrar_compra([])

        self.assertEqual(Pedido.objects.count(), 0)

    def test_registrar_compra_rechaza_cantidades_y_precios_fraccionarios(self):
        for cantidad, precio in ((1.5, 100), (1, 100.5)):
            with self.subTest(cantidad=cantidad, precio=precio):
                with self.assertRaisesMessage(ValueError, "no son válidos"):
                    Pedido.registrar_compra([{
                        "id": 123,
                        "nombre": "Producto de prueba",
                        "precio": precio,
                        "cantidad": cantidad,
                    }])

        self.assertEqual(Pedido.objects.count(), 0)

    def test_detalle_conserva_datos_del_producto_si_se_elimina(self):
        categoria = Categoria.objects.create(nombre='Categoría de prueba')
        producto = Producto.objects.create(
            nombre='Martillo de prueba',
            categoria=categoria,
            precio=Decimal('8990'),
            stock=4,
        )
        pedido = Pedido.objects.create(nombre_cliente='Cliente de prueba')
        detalle = DetallePedido.objects.create(
            pedido=pedido,
            producto=producto,
            nombre_producto=producto.nombre,
            cantidad=2,
            precio_unitario=producto.precio,
        )

        self.assertEqual(detalle.subtotal, Decimal('17980'))

        producto.delete()
        detalle.refresh_from_db()

        self.assertIsNone(detalle.producto)
        self.assertEqual(detalle.nombre_producto, 'Martillo de prueba')


class CheckoutHistorialTests(TestCase):
    def test_checkout_registra_pedido_permanente_al_confirmar(self):
        self.client.post(reverse('registro'), {
            'usuario': 'cliente-sesion',
            'contrasena': 'clave',
            'correo': 'cliente@example.com',
            'confirmacion': 'clave',
        })
        self.client.post(
            reverse('agregar_al_carrito', args=[1]),
            {'cantidad': 2},
        )

        response = self.client.post(reverse('checkout'))

        self.assertRedirects(response, reverse('pedido_confirmado'))
        pedido = Pedido.objects.get(nombre_cliente='cliente-sesion')
        self.assertEqual(pedido.total, Decimal('17980'))
        self.assertEqual(
            pedido.detalles.get().nombre_producto,
            'Martillo de carpintero 16 oz',
        )
        self.assertNotIn('carrito', self.client.session)

    def test_totales_coinciden_en_carrito_checkout_pedido_y_confirmacion(self):
        self.client.post(reverse('registro'), {
            'usuario': 'cliente-calculos',
            'contrasena': 'clave',
            'correo': 'cliente@example.com',
            'confirmacion': 'clave',
        })
        self.client.post(
            reverse('agregar_al_carrito', args=[1]),
            {'cantidad': 2},
        )
        self.client.post(
            reverse('agregar_al_carrito', args=[2]),
            {'cantidad': 3},
        )

        total_esperado = 8990 * 2 + 3990 * 3
        carrito = self.client.get(reverse('carrito'))
        checkout = self.client.get(reverse('checkout'))
        self.assertEqual(carrito.context['total_carrito'], total_esperado)
        self.assertEqual(checkout.context['total_carrito'], total_esperado)
        self.assertEqual(
            sum(item['subtotal'] for item in checkout.context['items_carrito']),
            total_esperado,
        )

        response = self.client.post(reverse('checkout'))

        self.assertRedirects(response, reverse('pedido_confirmado'))
        pedido = Pedido.objects.get(nombre_cliente='cliente-calculos')
        self.assertEqual(pedido.total, Decimal(total_esperado))
        self.assertEqual(
            sum(detalle.subtotal for detalle in pedido.detalles.all()),
            Decimal(total_esperado),
        )
        confirmacion = self.client.get(reverse('pedido_confirmado'))
        self.assertEqual(confirmacion.context['total_carrito'], total_esperado)

    def test_compra_directa_rechaza_cantidad_cero(self):
        self.client.post(reverse('registro'), {
            'usuario': 'cliente-cantidad',
            'contrasena': 'clave',
            'correo': 'cliente@example.com',
            'confirmacion': 'clave',
        })

        response = self.client.post(
            reverse('comprar', args=[1]),
            {'cantidad': '0'},
        )

        self.assertRedirects(response, reverse('detalle', args=[1]))
        self.assertNotIn('1', self.client.session.get('carrito', {}))
        self.assertEqual(Pedido.objects.count(), 0)

    def test_compra_directa_notifica_que_el_producto_esta_listo_para_checkout(self):
        self.client.post(reverse('registro'), {
            'usuario': 'cliente-compra-directa',
            'contrasena': 'clave',
            'correo': 'cliente@example.com',
            'confirmacion': 'clave',
        })

        response = self.client.post(
            reverse('comprar', args=[1]),
            {'cantidad': '2'},
            follow=True,
        )

        self.assertContains(
            response,
            '2 unidad(es) de Martillo de carpintero 16 oz lista(s) para finalizar la compra.',
        )
        self.assertEqual(self.client.session['carrito']['1']['cantidad'], 2)


class CarritoCantidadTests(TestCase):
    def test_carrito_se_persiste_en_la_base_de_datos(self):
        self.assertEqual(
            settings.SESSION_ENGINE,
            "django.contrib.sessions.backends.db",
        )

        respuesta = self.client.post(
            reverse("agregar_al_carrito", args=[1]),
            {"cantidad": "2"},
        )

        self.assertRedirects(respuesta, reverse("carrito"))
        session_key = self.client.cookies[settings.SESSION_COOKIE_NAME].value
        sesion_guardada = Session.objects.get(session_key=session_key)
        self.assertEqual(
            sesion_guardada.get_decoded()["carrito"]["1"]["cantidad"],
            2,
        )

    def test_agregar_al_carrito_va_al_carrito_y_suma_solo_el_producto_elegido(self):
        respuesta_martillo = self.client.post(
            reverse('agregar_al_carrito', args=[1]),
            {'cantidad': '2'},
        )
        self.assertRedirects(respuesta_martillo, reverse('carrito'))
        self.assertEqual(self.client.session['carrito']['1']['cantidad'], 2)

        respuesta_destornillador = self.client.post(
            reverse('agregar_al_carrito', args=[2]),
            {'cantidad': '3'},
        )
        self.assertRedirects(respuesta_destornillador, reverse('carrito'))
        self.assertEqual(self.client.session['carrito']['1']['cantidad'], 2)
        self.assertEqual(self.client.session['carrito']['2']['cantidad'], 3)

        self.client.post(
            reverse('agregar_al_carrito', args=[1]),
            {'cantidad': '4'},
        )
        carrito = self.client.session['carrito']
        self.assertEqual(carrito['1']['cantidad'], 6)
        self.assertEqual(carrito['2']['cantidad'], 3)

    def test_agregar_al_carrito_rechaza_cantidad_no_entera(self):
        respuesta = self.client.post(
            reverse('agregar_al_carrito', args=[1]),
            {'cantidad': '1.5'},
        )

        self.assertRedirects(respuesta, reverse('detalle', args=[1]))
        self.assertNotIn('1', self.client.session.get('carrito', {}))

    def test_carrito_muestra_botones_de_cantidad(self):
        session = self.client.session
        session['carrito'] = {
            '1': {
                'id': 1,
                'nombre': 'Producto de prueba',
                'precio': 100,
                'cantidad': 2,
            }
        }
        session.save()
        self.client.cookies[settings.SESSION_COOKIE_NAME] = session.session_key

        response = self.client.get(reverse('carrito'))

        self.assertContains(response, 'btn-menos')
        self.assertContains(response, 'btn-mas')

    def test_actualizar_cantidad_a_cero_elimina_producto(self):
        session = self.client.session
        session['carrito'] = {
            '1': {
                'id': 1,
                'nombre': 'Producto de prueba',
                'precio': 100,
                'cantidad': 1,
            }
        }
        session.save()
        self.client.cookies[settings.SESSION_COOKIE_NAME] = session.session_key

        response = self.client.post(reverse('actualizar_cantidad_carrito', args=[1]), {'cantidad': 0})

        self.assertEqual(response.status_code, 302)
        self.assertNotIn('1', self.client.session.get('carrito', {}))


class AdministracionAuthTests(TestCase):
    def setUp(self):
        get_user_model().objects.create_user(
            username='admin',
            password='clave-segura',
            is_staff=True,
        )

    def test_cuenta_admin_puede_iniciar_sesion_y_ver_enlace(self):
        response = self.client.post(reverse('login'), {
            'usuario': 'admin',
            'contrasena': 'clave-segura',
        })

        self.assertRedirects(response, reverse('admin_landing'))
        pagina = self.client.get(reverse('lista'))
        self.assertContains(pagina, reverse('admin_landing'))

    def test_usuario_sin_privilegios_no_ve_el_boton_de_administracion(self):
        usuario = get_user_model().objects.create_user(
            username='cliente-sin-permisos',
            password='clave-segura',
            is_staff=False,
        )
        self.client.force_login(usuario)

        pagina = self.client.get(reverse('lista'))

        self.assertNotContains(pagina, reverse('admin_landing'))
        self.assertNotContains(pagina, '>Administración</a>')

    def test_cuenta_no_autenticada_no_puede_entrar_al_panel(self):
        response = self.client.get(reverse('admin_landing'))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('admin_landing')}",
        )


class ProductoCRUDTests(TestCase):
    def setUp(self):
        self.categoria = Categoria.objects.create(nombre="Herramientas Manuales")
        self.producto = Producto.objects.create(
            nombre="Taladro Percutor 750W",
            categoria=self.categoria,
            precio=49990,
            stock=12,
            descripcion="Taladro con percutor de alta resistencia.",
            visible=True,
        )
        self.admin_user = get_user_model().objects.create_user(
            username="admin_crud",
            password="clave-admin",
            is_staff=True,
        )
        self.client.force_login(self.admin_user)

    def test_producto_form_valido(self):
        form_data = {
            'nombre': 'Llave Inglesa 10"',
            'categoria': self.categoria.id,
            'precio': 12990,
            'stock': 8,
            'imagen_url': 'https://ejemplo.com/llave.jpg',
            'descripcion': 'Herramienta de acero forjado.',
            'visible': True,
        }
        form = ProductoForm(data=form_data)
        self.assertTrue(form.is_valid())

    def test_producto_form_invalido_por_precio_o_stock_negativo(self):
        form = ProductoForm(data={
            'nombre': 'Sierra Circular',
            'categoria': self.categoria.id,
            'precio': -500,
            'stock': -2,
        })
        self.assertFalse(form.is_valid())
        self.assertIn('precio', form.errors)
        self.assertIn('stock', form.errors)

    def test_crear_producto_get_muestra_formulario_vacio(self):
        response = self.client.get(reverse('crear_producto'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'catalogo/formulario_producto.html')
        self.assertIsInstance(response.context['form'], ProductoForm)
        self.assertContains(response, 'Agregar nuevo producto')

    def test_crear_producto_post_exitoso_redirige_a_lista(self):
        response = self.client.post(reverse('crear_producto'), {
            'nombre': 'Huincha de medir 5m',
            'categoria': self.categoria.id,
            'precio': 4500,
            'stock': 20,
            'descripcion': 'Cinta métrica profesional con freno.',
            'visible': True,
        })
        self.assertRedirects(response, reverse('lista'))
        self.assertTrue(Producto.objects.filter(nombre='Huincha de medir 5m').exists())

    def test_editar_producto_get_carga_instancia(self):
        response = self.client.get(reverse('editar_producto', args=[self.producto.id]))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'catalogo/formulario_producto.html')
        self.assertEqual(response.context['form'].instance, self.producto)
        self.assertContains(response, self.producto.nombre)

    def test_editar_producto_post_exitoso_redirige_a_lista(self):
        response = self.client.post(reverse('editar_producto', args=[self.producto.id]), {
            'nombre': 'Taladro Percutor 750W Profesional',
            'categoria': self.categoria.id,
            'precio': 54990,
            'stock': 15,
            'descripcion': 'Edición mejorada.',
            'visible': True,
        })
        self.assertRedirects(response, reverse('lista'))
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.nombre, 'Taladro Percutor 750W Profesional')
        self.assertEqual(self.producto.precio, 54990)
        self.assertEqual(self.producto.stock, 15)

    def test_eliminar_producto_get_muestra_template_confirmacion(self):
        response = self.client.get(reverse('eliminar_producto', args=[self.producto.id]))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'catalogo/eliminar_producto.html')
        self.assertContains(response, '¿Estás seguro de que deseas eliminar este producto?')
        self.assertContains(response, self.producto.nombre)

    def test_eliminar_producto_post_exitoso_redirige_a_lista(self):
        producto_id = self.producto.id
        response = self.client.post(reverse('eliminar_producto', args=[producto_id]))
        self.assertRedirects(response, reverse('lista'))
        self.assertFalse(Producto.objects.filter(id=producto_id).exists())

    def test_catalogo_muestra_botones_editar_eliminar_y_agregar(self):
        response = self.client.get(reverse('lista'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse('crear_producto'))
        self.assertContains(response, reverse('editar_producto', args=[self.producto.id]))
        self.assertContains(response, reverse('eliminar_producto', args=[self.producto.id]))
        self.assertContains(response, 'Editar')
        self.assertContains(response, 'Eliminar')

    def test_usuario_casual_no_puede_crear_editar_ni_eliminar(self):
        self.client.logout()

        # Intento anónimo de acceder a formularios de creación, edición y eliminación
        resp_crear = self.client.get(reverse('crear_producto'))
        self.assertRedirects(resp_crear, reverse('lista'))

        resp_editar = self.client.get(reverse('editar_producto', args=[self.producto.id]))
        self.assertRedirects(resp_editar, reverse('lista'))

        resp_eliminar = self.client.get(reverse('eliminar_producto', args=[self.producto.id]))
        self.assertRedirects(resp_eliminar, reverse('lista'))

        # Intento de envío POST anónimo
        resp_post = self.client.post(reverse('crear_producto'), {'nombre': 'Intruso'})
        self.assertRedirects(resp_post, reverse('lista'))
        self.assertFalse(Producto.objects.filter(nombre='Intruso').exists())

        # Cliente autenticado sin privilegios de staff
        casual = get_user_model().objects.create_user(
            username="cliente_sin_privilegios",
            password="password123",
            is_staff=False,
        )
        self.client.force_login(casual)
        self.assertRedirects(self.client.get(reverse('crear_producto')), reverse('lista'))

        # En el catálogo, el usuario casual no ve los botones de administración
        resp_catalogo = self.client.get(reverse('lista'))
        self.assertNotContains(resp_catalogo, reverse('crear_producto'))
        self.assertNotContains(resp_catalogo, reverse('editar_producto', args=[self.producto.id]))
        self.assertNotContains(resp_catalogo, reverse('eliminar_producto', args=[self.producto.id]))


class ReportesTests(TestCase):
    def setUp(self):
        self.admin_user = get_user_model().objects.create_user(
            username="admin_reportes",
            password="clave-admin",
            is_staff=True,
        )
        self.client.force_login(self.admin_user)

        self.cat_test = Categoria.objects.create(nombre="Categoría Especial Analítica")
        self.p1 = Producto.objects.create(
            nombre="Producto Test Agotado",
            categoria=self.cat_test,
            precio=6000,
            stock=0,
            visible=True,
        )
        self.p2 = Producto.objects.create(
            nombre="Producto Test Crítico",
            categoria=self.cat_test,
            precio=4000,
            stock=3,
            visible=True,
        )
        self.p3 = Producto.objects.create(
            nombre="Producto Test Normal",
            categoria=self.cat_test,
            precio=14000,
            stock=15,
            visible=True,
        )

    def test_reporte_resumen_agrupacion_con_annotate_y_aggregate(self):
        response = self.client.get(reverse('reporte_resumen'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'catalogo/reporte_resumen.html')
        self.assertContains(response, 'catalogo/css/reportes.css')
        self.assertContains(response, 'Inventario y resultados por categoría')

        categorias = response.context['categorias_reporte']
        cat = next(c for c in categorias if c.nombre == self.cat_test.nombre)

        # Verificación de annotate en la categoría creada: 3 productos, stock total 18, promedio (6000+4000+14000)/3 = 8000
        self.assertEqual(cat.total_productos, 3)
        self.assertEqual(cat.stock_total, 18)
        self.assertAlmostEqual(float(cat.promedio_precio), 8000.0, delta=1)
        self.assertEqual(cat.agotados, 1)
        self.assertEqual(cat.criticos, 1)

        # Verificación de aggregate global consolidado
        globales = response.context['metricas_globales']
        self.assertEqual(globales['gran_total_productos'], Producto.objects.count())
        self.assertEqual(globales['gran_total_stock'], sum(p.stock for p in Producto.objects.all()))

    def test_reporte_critico_filtrado_con_filter_y_order_by(self):
        response = self.client.get(reverse('reporte_critico'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'catalogo/reporte_critico.html')
        self.assertContains(response, 'catalogo/css/reportes.css')

        productos = list(response.context['productos_criticos'])
        # Todos los productos retornados deben cumplir con stock <= 5
        self.assertTrue(all(p.stock <= 5 for p in productos))
        # Deben estar ordenados ascendentemente por stock
        stocks = [p.stock for p in productos]
        self.assertEqual(stocks, sorted(stocks))

        # Nuestros productos creados en setUp deben reflejarse según su stock
        self.assertIn(self.p1, productos)
        self.assertIn(self.p2, productos)
        self.assertNotIn(self.p3, productos)
        self.assertContains(response, 'Agotado')

    def test_reporte_critico_con_umbral_personalizado(self):
        response = self.client.get(reverse('reporte_critico') + '?umbral=0')
        self.assertEqual(response.status_code, 200)
        productos = list(response.context['productos_criticos'])
        # Todos los productos deben tener stock 0
        self.assertTrue(all(p.stock == 0 for p in productos))
        self.assertIn(self.p1, productos)
        self.assertNotIn(self.p2, productos)
        self.assertNotIn(self.p3, productos)

    def test_navegacion_principal_contiene_enlaces_a_reportes(self):
        # En la tienda pública el administrador ve un único acceso al panel
        response = self.client.get(reverse('inicio'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse('admin_landing'))

        # En el área de administración, la barra de base.html enlaza los reportes
        panel = self.client.get(reverse('admin_landing'))
        self.assertContains(panel, reverse('reporte_resumen'))
        self.assertContains(panel, reverse('reporte_critico'))
        self.assertContains(panel, reverse('ventas'))

        # Las pestañas de cada reporte permiten moverse entre ellos
        resumen = self.client.get(reverse('reporte_resumen'))
        self.assertContains(resumen, reverse('reporte_critico'))
        self.assertContains(resumen, reverse('ventas'))

    def test_usuario_casual_no_puede_ver_ni_acceder_a_reportes(self):
        self.client.logout()

        # Usuario anónimo no puede acceder a las vistas de reportes
        resp1 = self.client.get(reverse('reporte_resumen'))
        self.assertRedirects(resp1, reverse('lista'))

        resp2 = self.client.get(reverse('reporte_critico'))
        self.assertRedirects(resp2, reverse('lista'))

        # Cliente autenticado sin rol staff tampoco puede acceder
        casual = get_user_model().objects.create_user(
            username="cliente_sin_reportes",
            password="password123",
            is_staff=False,
        )
        self.client.force_login(casual)
        self.assertRedirects(self.client.get(reverse('reporte_resumen')), reverse('lista'))
        self.assertRedirects(self.client.get(reverse('reporte_critico')), reverse('lista'))

        # En la barra pública y pie de página, el cliente casual no ve enlaces de gestión
        resp_publica = self.client.get(reverse('inicio'))
        self.assertNotContains(resp_publica, reverse('reporte_resumen'))
        self.assertNotContains(resp_publica, reverse('reporte_critico'))


    def test_reporte_critico_doble_filtro_y_orden(self):
        otra = Categoria.objects.create(nombre="Otra Categoría Filtro")
        otro = Producto.objects.create(nombre="Aaa Producto Otro", categoria=otra, precio=1000, stock=1)
        url = reverse('reporte_critico')

        # Doble filtro: umbral + categoría
        resp = self.client.get(url + f'?umbral=5&categoria={self.cat_test.pk}')
        productos = list(resp.context['productos_criticos'])
        self.assertIn(self.p1, productos)
        self.assertIn(self.p2, productos)
        self.assertNotIn(otro, productos)
        self.assertEqual(resp.context['total_agotados'], 1)

        # Orden por nombre descendente
        resp = self.client.get(url + '?umbral=5&orden=nombre&dir=desc')
        nombres = [p.nombre for p in resp.context['productos_criticos']]
        self.assertEqual(nombres, sorted(nombres, reverse=True))

        # Parámetros inválidos caen en los valores por defecto
        resp = self.client.get(url + '?orden=__x&dir=zzz&categoria=abc')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context['orden'], 'stock')

    def test_reporte_resumen_doble_filtro_y_orden(self):
        url = reverse('reporte_resumen')
        Categoria.objects.create(nombre="Categoría Vacía Sin Stock")

        resp = self.client.get(url + '?q=Especial+Anal%C3%ADtica')
        cats = resp.context['categorias_reporte']
        self.assertEqual([c.pk for c in cats], [self.cat_test.pk])
        self.assertEqual(resp.context['metricas_globales']['gran_total_productos'], 3)

        resp = self.client.get(url + '?con_stock=1')
        self.assertNotIn("Categoría Vacía Sin Stock", [c.nombre for c in resp.context['categorias_reporte']])

        resp = self.client.get(url + '?orden=productos&dir=desc')
        totales = [c.total_productos for c in resp.context['categorias_reporte']]
        self.assertEqual(totales, sorted(totales, reverse=True))


class VentasTests(TestCase):
    def setUp(self):
        self.admin_user = get_user_model().objects.create_user(
            username="admin_ventas", password="clave-admin", is_staff=True,
        )
        self.client.force_login(self.admin_user)
        cat = Categoria.objects.create(nombre="Cat Ventas")
        self.prod = Producto.objects.create(nombre="Prod Ventas", categoria=cat, precio=1000, stock=10)
        self.p1 = Pedido.registrar_compra(
            [{"id": self.prod.pk, "nombre": "Prod Ventas", "cantidad": 2, "precio": 1000}],
            nombre_cliente="Ana",
        )
        self.p2 = Pedido.registrar_compra(
            [{"id": self.prod.pk, "nombre": "Prod Ventas", "cantidad": 1, "precio": 1000}],
            nombre_cliente="Beto",
        )
        self.p3 = Pedido.registrar_compra(
            [{"id": self.prod.pk, "nombre": "Prod Ventas", "cantidad": 5, "precio": 1000}],
            nombre_cliente="Cami",
        )
        Pedido.objects.filter(pk=self.p3.pk).update(estado=Pedido.Estado.CANCELADO)

    def test_total_vendido_suma_solo_confirmados(self):
        resp = self.client.get(reverse('ventas'))
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, 'catalogo/ventas.html')
        self.assertEqual(resp.context['totales']['total_vendido'], 3000)
        self.assertEqual(resp.context['totales']['cantidad_pedidos'], 3)

    def test_doble_filtro_estado_y_cliente_y_orden(self):
        resp = self.client.get(reverse('ventas') + '?estado=confirmado&cliente=an')
        self.assertEqual([p.pk for p in resp.context['pedidos']], [self.p1.pk])
        resp = self.client.get(reverse('ventas') + '?orden=total&dir=asc')
        totales = [p.total for p in resp.context['pedidos']]
        self.assertEqual(totales, sorted(totales))

    def test_ventas_solo_para_administradores(self):
        self.client.logout()
        self.assertRedirects(self.client.get(reverse('ventas')), reverse('lista'))


class VentasProductosTests(TestCase):
    """Ventas descompuestas por producto vendido."""

    def setUp(self):
        admin = get_user_model().objects.create_user(username="admin_vp", password="x", is_staff=True)
        self.client.force_login(admin)
        self.herr = Categoria.objects.create(nombre="Herramientas VP")
        self.fij = Categoria.objects.create(nombre="Fijaciones VP")
        self.martillo = Producto.objects.create(nombre="Martillo VP", categoria=self.herr, precio=1000, stock=50)
        self.clavo = Producto.objects.create(nombre="Clavo VP", categoria=self.fij, precio=100, stock=500)
        # Un pedido con dos productos distintos y otro con uno repetido
        Pedido.registrar_compra([
            {"id": self.martillo.pk, "nombre": "Martillo VP", "cantidad": 2, "precio": 1000},
            {"id": self.clavo.pk, "nombre": "Clavo VP", "cantidad": 10, "precio": 100},
        ], nombre_cliente="Ana")
        Pedido.registrar_compra([
            {"id": self.clavo.pk, "nombre": "Clavo VP", "cantidad": 5, "precio": 100},
        ], nombre_cliente="Beto")
        cancelado = Pedido.registrar_compra([
            {"id": self.martillo.pk, "nombre": "Martillo VP", "cantidad": 9, "precio": 1000},
        ], nombre_cliente="Cami")
        Pedido.objects.filter(pk=cancelado.pk).update(estado=Pedido.Estado.CANCELADO)
        self.url = reverse('ventas_productos')

    def test_descompone_pedidos_en_lineas_y_calcula_totales(self):
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, 'catalogo/ventas_productos.html')
        self.assertEqual(len(resp.context['lineas']), 3)  # solo pedidos confirmados
        totales = resp.context['totales']
        self.assertEqual(totales['unidades'], 17)
        self.assertEqual(totales['ingresos'], 3500)
        self.assertEqual(totales['pedidos'], 2)
        self.assertEqual(totales['productos_distintos'], 2)

    def test_ranking_de_materiales_y_participacion_por_categoria(self):
        resp = self.client.get(self.url)
        top = resp.context['top_productos']
        self.assertEqual(top[0]['nombre_producto'], "Clavo VP")
        self.assertEqual(top[0]['unidades'], 15)
        self.assertEqual(top[0]['pedidos'], 2)
        self.assertEqual(top[0]['porcentaje'], 100.0)
        categorias = {c['categoria_nombre']: c for c in resp.context['por_categoria']}
        self.assertEqual(categorias["Herramientas VP"]['ingresos'], 2000)
        self.assertAlmostEqual(categorias["Herramientas VP"]['porcentaje'], 57.1, places=1)
        self.assertIn('conic-gradient', resp.content.decode())

    def test_filtros_por_nombre_categoria_y_estado(self):
        resp = self.client.get(self.url + '?q=martillo')
        self.assertEqual({l.nombre_producto for l in resp.context['lineas']}, {"Martillo VP"})
        resp = self.client.get(self.url + f'?categoria={self.fij.pk}')
        self.assertEqual(resp.context['totales']['unidades'], 15)
        resp = self.client.get(self.url + '?estado=todos&q=martillo')
        self.assertEqual(resp.context['totales']['unidades'], 11)

    def test_orden_por_subtotal(self):
        resp = self.client.get(self.url + '?orden=subtotal&dir=desc')
        subtotales = [l.importe for l in resp.context['lineas']]
        self.assertEqual(subtotales, sorted(subtotales, reverse=True))

    def test_solo_administradores(self):
        self.client.logout()
        self.assertRedirects(self.client.get(self.url), reverse('lista'))

class FinanzasTests(TestCase):
    """IVA, márgenes e impuesto de primera categoría (finanzas.py)."""

    def test_neto_e_iva_desde_precio_con_iva(self):
        from . import finanzas
        self.assertEqual(finanzas.neto_desde_bruto(11900), 10000)
        self.assertEqual(finanzas.iva_de_neto(10000), 1900)

    def test_estado_de_resultados_por_regimen(self):
        from . import finanzas
        r = finanzas.estado_resultados(1190000, 600000, 100000, 'propyme')
        self.assertEqual(r['ventas_netas'], 1000000)
        self.assertEqual(r['iva_debito'], 190000)
        self.assertEqual(r['utilidad_bruta'], 400000)
        self.assertEqual(r['resultado_operacional'], 300000)
        self.assertEqual(r['impuesto_renta'], 37500)          # 12,5 %
        self.assertEqual(r['utilidad_neta'], 262500)
        self.assertEqual(r['iva_credito'], 114000)            # 19 % de 600.000
        self.assertEqual(r['iva_a_pagar'], 76000)
        self.assertEqual(finanzas.estado_resultados(1190000, 600000, 100000, 'general')['impuesto_renta'], 81000)
        self.assertEqual(finanzas.estado_resultados(1190000, 600000, 100000, 'transparente')['impuesto_renta'], 0)

    def test_perdida_no_paga_impuesto_y_genera_remanente(self):
        from . import finanzas
        r = finanzas.estado_resultados(119000, 150000, 0, 'general')
        self.assertEqual(r['impuesto_renta'], 0)
        self.assertLess(r['utilidad_neta'], 0)
        self.assertEqual(r['iva_a_pagar'], 0)
        self.assertEqual(r['remanente_credito'], 9500)


class InventarioResultadosTests(TestCase):
    """Reporte de inventario y resultados por categoría con costos, IVA y descargas."""

    def setUp(self):
        admin = get_user_model().objects.create_user(username="admin_fin", password="x", is_staff=True)
        self.client.force_login(admin)
        self.cat = Categoria.objects.create(nombre="Categoría Finanzas")
        self.prod = Producto.objects.create(
            nombre="Taladro Finanzas", categoria=self.cat, precio=11900, costo=6000, stock=4,
        )
        self.pedido = Pedido.registrar_compra(
            [{"id": self.prod.pk, "nombre": "Taladro Finanzas", "cantidad": 2, "precio": 11900}],
            nombre_cliente="Ana",
        )
        self.url = reverse('reporte_resumen') + '?q=Finanzas'

    def test_venta_guarda_costo_unitario_del_momento(self):
        self.assertEqual(self.pedido.detalles.first().costo_unitario, 6000)
        self.prod.costo = 9999
        self.prod.save()
        self.assertEqual(self.pedido.detalles.first().costo_unitario, 6000)

    def test_valor_inventario_ventas_y_margen_por_categoria(self):
        resp = self.client.get(self.url + '&regimen=general')
        self.assertEqual(resp.status_code, 200)
        cat = resp.context['categorias_reporte'][0]
        self.assertEqual(cat.valor_costo, 24000)          # 6.000 × 4
        self.assertEqual(cat.valor_venta, 47600)          # 11.900 × 4
        self.assertEqual(cat.ventas_brutas, 23800)
        self.assertEqual(cat.ventas_netas, 20000)
        self.assertEqual(cat.costo_venta, 12000)
        self.assertEqual(cat.margen_bruto, 8000)
        self.assertEqual(cat.margen_pct, 40)
        r = resp.context['resultados']
        self.assertEqual(r['iva_debito'], 3800)
        self.assertEqual(r['impuesto_renta'], 2160)       # 27 % de 8.000
        self.assertIn('<svg', resp.content.decode())

    def test_gastos_operacionales_reducen_el_resultado(self):
        resp = self.client.get(self.url + '&gastos=5000&regimen=propyme')
        r = resp.context['resultados']
        self.assertEqual(r['resultado_operacional'], 3000)
        self.assertEqual(r['impuesto_renta'], 375)

    def test_panel_para_elegir_que_imprimir_o_descargar(self):
        resp = self.client.get(self.url)
        html = resp.content.decode()
        self.assertIn('data-panel-exportar', html)
        self.assertIn('catalogo/js/reportes.js', html)
        for seccion in ['Indicadores', 'Estado de resultados', 'Tabla: detalle por categoría']:
            self.assertIn(f'data-seccion="{seccion}"', html)
        self.assertNotIn('onclick="window.print()"', html)

    def test_todas_las_paginas_de_reportes_tienen_panel_de_exportacion(self):
        for nombre in ['reporte_critico', 'ventas', 'ventas_productos']:
            html = self.client.get(reverse(nombre)).content.decode()
            self.assertIn('data-panel-exportar', html, nombre)
            self.assertIn('data-seccion="Indicadores"', html, nombre)

    def test_formulario_acepta_costo_opcional(self):
        from .forms import ProductoForm
        datos = {'nombre': 'Sin costo', 'categoria': self.cat.pk, 'precio': 1000, 'stock': 1, 'visible': True}
        form = ProductoForm(data=datos)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data['costo'], 0)
        form = ProductoForm(data={**datos, 'costo': -5})
        self.assertFalse(form.is_valid())

class ConsultaClienteTests(TestCase):
    def setUp(self):
        self.cat = Categoria.objects.create(nombre="Herramientas y Accesorios")
        self.producto = Producto.objects.create(
            nombre="Alicate Universal 8 pulgadas",
            categoria=self.cat,
            precio=7490,
            stock=10,
            visible=True,
        )

    def test_contacto_get_renderiza_formulario_y_contador_visitas(self):
        response = self.client.get(reverse('contacto'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'catalogo/contacto.html')
        self.assertContains(response, 'csrfmiddlewaretoken')
        self.assertIsInstance(response.context['form'], ConsultaClienteForm)
        self.assertEqual(response.context['visitas'], 1)

        # La segunda recarga suma 1 al contador de visitas en request.session
        response2 = self.client.get(reverse('contacto'))
        self.assertEqual(response2.context['visitas'], 2)

    def test_contacto_post_valido_guarda_en_bd_y_redirige(self):
        response = self.client.post(reverse('contacto'), {
            'nombre': 'Martín Cifuentes',
            'correo': 'martin@ejemplo.cl',
            'producto_interes': self.producto.id,
            'mensaje': 'Consulta técnica detallada sobre disponibilidad de despacho a obra en Santiago.',
        })
        self.assertRedirects(response, reverse('contacto'))
        self.assertTrue(ConsultaCliente.objects.filter(correo='martin@ejemplo.cl').exists())
        consulta = ConsultaCliente.objects.get(correo='martin@ejemplo.cl')
        self.assertEqual(consulta.nombre, 'Martín Cifuentes')
        self.assertEqual(consulta.producto_interes, self.producto)

    def test_contacto_post_invalido_muestra_errores_y_rechaza(self):
        response = self.client.post(reverse('contacto'), {
            'nombre': '',
            'correo': 'correo-invalido',
            'mensaje': 'corto',
        })
        self.assertEqual(response.status_code, 200)
        form = response.context['form']
        self.assertFalse(form.is_valid())
        self.assertIn('nombre', form.errors)
        self.assertIn('correo', form.errors)
        self.assertIn('mensaje', form.errors)

    def test_detalle_guarda_ultimos_3_productos_en_sesion(self):
        p1 = self.producto
        p2 = Producto.objects.create(nombre="Herramienta 2", categoria=self.cat, precio=1000, stock=5)
        p3 = Producto.objects.create(nombre="Herramienta 3", categoria=self.cat, precio=2000, stock=5)
        p4 = Producto.objects.create(nombre="Herramienta 4", categoria=self.cat, precio=3000, stock=5)

        self.client.get(reverse('detalle', args=[p1.id]))
        self.client.get(reverse('detalle', args=[p2.id]))
        self.client.get(reverse('detalle', args=[p3.id]))
        self.assertEqual(self.client.session['ultimos_vistos'], [p3.id, p2.id, p1.id])

        # Ver un 4to producto desplaza al más antiguo manteniendo máximo 3
        self.client.get(reverse('detalle', args=[p4.id]))
        self.assertEqual(self.client.session['ultimos_vistos'], [p4.id, p3.id, p2.id])


class RegistroCorreoTests(TestCase):
    def _datos(self, **extra):
        datos = {
            'usuario': 'cliente-correo',
            'correo': 'cliente@example.com',
            'contrasena': 'clave',
            'confirmacion': 'clave',
        }
        datos.update(extra)
        return datos

    def test_formulario_de_registro_solicita_correo(self):
        response = self.client.get(reverse('registro'))
        self.assertContains(response, 'name="correo"')
        self.assertContains(response, 'type="email"')

    def test_registro_sin_correo_es_rechazado(self):
        response = self.client.post(reverse('registro'), self._datos(correo=''))
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('usuario_registrado', self.client.session)

    def test_registro_con_correo_invalido_es_rechazado(self):
        response = self.client.post(reverse('registro'), self._datos(correo='no-es-correo'))
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('usuario_registrado', self.client.session)

    def test_registro_con_correo_valido_guarda_la_cuenta(self):
        response = self.client.post(reverse('registro'), self._datos())
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.session['usuario_registrado']['correo'], 'cliente@example.com')


class ApiProductosLecturaTests(TestCase):
    """Etapa 1: endpoints GET de la API REST."""

    def setUp(self):
        self.categoria = Categoria.objects.create(nombre="Categoría API")
        self.producto = Producto.objects.create(
            nombre="Taladro API", categoria=self.categoria, precio=45990, stock=7,
        )

    def test_listado_responde_json_200_con_todos_los_productos(self):
        response = self.client.get('/api/productos/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/json')
        datos = response.json()
        self.assertEqual(len(datos), Producto.objects.count())
        self.assertIn(self.producto.pk, [p['id'] for p in datos])

    def test_detalle_existente_responde_200_con_campos_minimos(self):
        response = self.client.get(f'/api/productos/{self.producto.pk}/')
        self.assertEqual(response.status_code, 200)
        datos = response.json()
        self.assertEqual(datos['nombre'], "Taladro API")
        self.assertEqual(datos['categoria'], "Categoría API")
        self.assertEqual(datos['precio'], 45990)
        self.assertEqual(datos['stock'], 7)

    def test_detalle_inexistente_responde_404_json(self):
        response = self.client.get('/api/productos/999999/')
        self.assertEqual(response.status_code, 404)
        self.assertIn('detail', response.json())

    def test_serializer_rechaza_datos_invalidos(self):
        from .serializers import ProductoSerializer
        serializer = ProductoSerializer(data={
            'nombre': ' a ', 'categoria': 'No existe', 'precio': -1, 'stock': -5,
        })
        self.assertFalse(serializer.is_valid())
        self.assertEqual(set(serializer.errors), {'nombre', 'categoria', 'precio', 'stock'})



class ApiProductosEscrituraTests(TestCase):
    """Etapa 2: POST, PUT, PATCH y DELETE de la API REST (400 si los datos son inválidos)."""

    def setUp(self):
        # Desde la Etapa 3 la escritura exige un JWT de una cuenta del personal.
        from rest_framework_simplejwt.tokens import AccessToken
        personal = get_user_model().objects.create_user(username='api_escritura', password='x', is_staff=True)
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Bearer {AccessToken.for_user(personal)}'
        self.categoria = Categoria.objects.create(nombre="Categoría Escritura")
        self.producto = Producto.objects.create(
            nombre="Martillo API", categoria=self.categoria, precio=8990, stock=10,
        )
        self.url_lista = '/api/productos/'
        self.url_detalle = f'/api/productos/{self.producto.pk}/'
        self.datos_validos = {
            'nombre': 'Sierra circular',
            'categoria': 'Categoría Escritura',
            'precio': 59990,
            'stock': 4,
        }

    def _json(self, metodo, url, datos):
        return getattr(self.client, metodo)(url, data=datos, content_type='application/json')

    # --- POST ---
    def test_post_valido_crea_producto_y_responde_201(self):
        cantidad = Producto.objects.count()
        response = self._json('post', self.url_lista, self.datos_validos)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Producto.objects.count(), cantidad + 1)
        datos = response.json()
        self.assertEqual(datos['nombre'], 'Sierra circular')
        self.assertEqual(datos['categoria'], 'Categoría Escritura')
        self.assertIn('id', datos)

    def test_post_invalido_responde_400_con_errores_por_campo_y_no_crea(self):
        cantidad = Producto.objects.count()
        response = self._json('post', self.url_lista, {
            'nombre': ' a ', 'categoria': 'No existe', 'precio': -1, 'stock': -5,
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(set(response.json()), {'nombre', 'categoria', 'precio', 'stock'})
        self.assertEqual(Producto.objects.count(), cantidad)

    def test_post_sin_campos_obligatorios_responde_400(self):
        response = self._json('post', self.url_lista, {})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(set(response.json()), {'nombre', 'categoria', 'precio', 'stock'})

    # --- PUT ---
    def test_put_valido_reemplaza_el_producto_y_responde_200(self):
        response = self._json('put', self.url_detalle, self.datos_validos)
        self.assertEqual(response.status_code, 200)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.nombre, 'Sierra circular')
        self.assertEqual(self.producto.precio, 59990)

    def test_put_invalido_responde_400_y_no_modifica(self):
        datos = dict(self.datos_validos, precio=-10)
        response = self._json('put', self.url_detalle, datos)
        self.assertEqual(response.status_code, 400)
        self.assertIn('precio', response.json())
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.nombre, 'Martillo API')

    def test_put_incompleto_responde_400(self):
        response = self._json('put', self.url_detalle, {'nombre': 'Solo nombre'})
        self.assertEqual(response.status_code, 400)

    def test_put_inexistente_responde_404(self):
        response = self._json('put', '/api/productos/999999/', self.datos_validos)
        self.assertEqual(response.status_code, 404)

    # --- PATCH ---
    def test_patch_valido_modifica_solo_los_campos_enviados(self):
        response = self._json('patch', self.url_detalle, {'stock': 25})
        self.assertEqual(response.status_code, 200)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 25)
        self.assertEqual(self.producto.nombre, 'Martillo API')
        self.assertEqual(self.producto.precio, 8990)

    def test_patch_invalido_responde_400_y_no_modifica(self):
        response = self._json('patch', self.url_detalle, {'stock': -1})
        self.assertEqual(response.status_code, 400)
        self.assertIn('stock', response.json())
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 10)

    def test_patch_categoria_inexistente_responde_400(self):
        response = self._json('patch', self.url_detalle, {'categoria': 'Fantasma'})
        self.assertEqual(response.status_code, 400)
        self.assertIn('categoria', response.json())

    def test_patch_inexistente_responde_404(self):
        response = self._json('patch', '/api/productos/999999/', {'stock': 1})
        self.assertEqual(response.status_code, 404)

    # --- DELETE ---
    def test_delete_elimina_el_producto_y_responde_204(self):
        response = self.client.delete(self.url_detalle)
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Producto.objects.filter(pk=self.producto.pk).exists())

    def test_delete_inexistente_responde_404(self):
        response = self.client.delete('/api/productos/999999/')
        self.assertEqual(response.status_code, 404)

    def test_delete_conserva_el_historial_de_pedidos(self):
        pedido = Pedido.objects.create(nombre_cliente="Cliente API")
        DetallePedido.objects.create(
            pedido=pedido, producto=self.producto, nombre_producto=self.producto.nombre,
            precio_unitario=self.producto.precio, cantidad=1,
        )
        self.assertEqual(self.client.delete(self.url_detalle).status_code, 204)
        self.assertEqual(DetallePedido.objects.filter(pedido=pedido).count(), 1)


class LandingArquitecturaTests(TestCase):
    """Elementos de una landing completa: páginas de error propias, favicon y metadatos."""

    def test_url_inexistente_muestra_pagina_404_propia_con_navegacion(self):
        response = self.client.get('/ruta-que-no-existe/')
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, 'Página no encontrada', status_code=404)
        self.assertContains(response, reverse('inicio'), status_code=404)
        self.assertContains(response, reverse('lista'), status_code=404)
        # Hereda el diseño del sitio (menú y pie de página).
        self.assertContains(response, 'site-header', status_code=404)
        self.assertContains(response, 'site-footer', status_code=404)

    def test_producto_inexistente_muestra_pagina_404_propia(self):
        response = self.client.get(reverse('detalle', args=[999999]))
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, 'Página no encontrada', status_code=404)

    def test_api_inexistente_sigue_respondiendo_json(self):
        response = self.client.get('/api/productos/999999/')
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response['Content-Type'], 'application/json')

    def test_pagina_500_existe_y_no_depende_del_contexto_del_sitio(self):
        from django.template.loader import get_template
        html = get_template('500.html').render({})
        self.assertIn('Error del servidor', html)
        self.assertIn('href="/"', html)

    def test_paginas_publicas_declaran_favicon_y_meta_descripcion(self):
        for nombre in ('inicio', 'lista', 'contacto', 'login'):
            with self.subTest(pagina=nombre):
                response = self.client.get(reverse(nombre))
                self.assertContains(response, 'rel="icon"')
                self.assertContains(response, 'name="description"')


# ---------------------------------------------------------------------------
# Términos y condiciones editables
# ---------------------------------------------------------------------------
class TerminosCondicionesTests(TestCase):
    def setUp(self):
        self.staff = get_user_model().objects.create_user(
            username='admin_terminos', password='clave-segura-123', is_staff=True,
        )

    def test_pagina_publica_responde_200_con_contenido_legal_chileno(self):
        response = self.client.get(reverse('terminos'))
        self.assertEqual(response.status_code, 200)
        for texto in (
            'Términos y condiciones',
            'Ley N° 19.496',
            'garantía legal',
            '6 meses',
            'derecho de retracto',
            '10 días',
            'IVA',
            'SERNAC',
            'Ley N° 19.628',
        ):
            with self.subTest(texto=texto):
                self.assertContains(response, texto)

    def test_texto_se_renderiza_con_titulos_y_listas(self):
        response = self.client.get(reverse('terminos'))
        self.assertContains(response, '<h2>')
        self.assertContains(response, '<li>')

    def test_administrador_edita_los_terminos_desde_el_panel(self):
        self.client.force_login(self.staff)
        response = self.client.post(reverse('admin_landing'), {
            'accion': 'guardar_contenido',
            'terminos_texto': '## Cláusula nueva\n\nTexto actualizado por el administrador.',
        })
        self.assertEqual(response.status_code, 302)
        self.client.logout()
        pagina = self.client.get(reverse('terminos'))
        self.assertContains(pagina, '<h2>Cláusula nueva</h2>', html=False)
        self.assertContains(pagina, 'Texto actualizado por el administrador.')
        self.assertNotContains(pagina, 'garantía legal')
        self.assertContains(pagina, 'Última actualización')

    def test_panel_muestra_el_editor_de_terminos(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse('admin_landing'))
        self.assertContains(response, 'name="terminos_texto"')

    def test_el_html_del_texto_se_escapa(self):
        ContenidoSitio.objects.update_or_create(
            clave='terminos_texto', defaults={'valor': '<script>alert(1)</script>'},
        )
        response = self.client.get(reverse('terminos'))
        self.assertNotContains(response, '<script>alert(1)</script>')
        self.assertContains(response, '&lt;script&gt;')

    def test_filtro_texto_legal_convierte_formato_simple(self):
        from .templatetags.formato import texto_legal
        html = texto_legal('## Título\n\nPárrafo uno\n\n- a\n- b')
        self.assertIn('<h2>Título</h2>', html)
        self.assertIn('<p>Párrafo uno</p>', html)
        self.assertIn('<ul><li>a</li><li>b</li></ul>', html)

    def test_pie_de_pagina_enlaza_terminos_y_despacho(self):
        response = self.client.get(reverse('inicio'))
        self.assertContains(response, f'href="{reverse("terminos")}"')
        self.assertContains(response, f'href="{reverse("despacho")}"')


# ---------------------------------------------------------------------------
# Cálculo de despacho (km + kg + tarifa fija)
# ---------------------------------------------------------------------------
class CalculoDespachoTests(TestCase):
    def setUp(self):
        from .models import ConfiguracionDespacho
        self.config = ConfiguracionDespacho(
            tarifa_fija=2990, tarifa_por_km=250, tarifa_por_kg=90,
            peso_promedio_kg=Decimal('2.00'), km_maximo=40, peso_maximo_kg=Decimal('120'),
        )

    def test_total_es_fijo_mas_km_mas_kg(self):
        from .despacho import calcular_despacho
        r = calcular_despacho(10, 3, self.config)
        self.assertEqual(r['peso_kg'], Decimal('6.00'))
        self.assertEqual(r['fijo'], 2990)
        self.assertEqual(r['por_km'], 2500)
        self.assertEqual(r['por_peso'], 540)
        self.assertEqual(r['total'], 6030)

    def test_desglosa_iva_incluido_del_19_por_ciento(self):
        from .despacho import calcular_despacho
        r = calcular_despacho(10, 3, self.config)
        self.assertEqual(r['neto'], 5067)
        self.assertEqual(r['iva'], 963)
        self.assertEqual(r['neto'] + r['iva'], r['total'])

    def test_km_decimales_se_redondean_al_peso(self):
        from .despacho import calcular_despacho
        r = calcular_despacho(Decimal('7.5'), 1, self.config)
        self.assertEqual(r['por_km'], 1875)
        self.assertEqual(r['total'], 2990 + 1875 + 180)

    def test_mas_distancia_o_mas_carga_nunca_baja_el_costo(self):
        from .despacho import calcular_despacho
        base = calcular_despacho(10, 3, self.config)['total']
        self.assertGreater(calcular_despacho(11, 3, self.config)['total'], base)
        self.assertGreater(calcular_despacho(10, 4, self.config)['total'], base)

    def test_rechaza_distancia_fuera_de_rango(self):
        from .despacho import DespachoInvalido, calcular_despacho
        for km in (0, -5, 41):
            with self.subTest(km=km):
                with self.assertRaisesMessage(DespachoInvalido, 'distancia'):
                    calcular_despacho(km, 1, self.config)

    def test_rechaza_peso_fuera_de_rango(self):
        from .despacho import DespachoInvalido, calcular_despacho
        for unidades in (0, -1, 61):
            with self.subTest(unidades=unidades):
                with self.assertRaisesMessage(DespachoInvalido, 'peso'):
                    calcular_despacho(10, unidades, self.config)

    def test_configuracion_unica_se_crea_con_valores_por_defecto(self):
        from .models import ConfiguracionDespacho
        self.assertEqual(ConfiguracionDespacho.objects.count(), 0)
        config = ConfiguracionDespacho.obtener()
        self.assertEqual(ConfiguracionDespacho.obtener().pk, config.pk)
        self.assertEqual(ConfiguracionDespacho.objects.count(), 1)
        self.assertGreater(config.tarifa_fija, 0)
        self.assertGreater(config.peso_promedio_kg, 0)

    def test_migracion_carga_comunas_con_distancia(self):
        from .models import ZonaDespacho
        self.assertGreaterEqual(ZonaDespacho.objects.count(), 15)
        self.assertTrue(ZonaDespacho.objects.filter(comuna='Santiago').exists())
        self.assertFalse(ZonaDespacho.objects.filter(km__lte=0).exists())


# ---------------------------------------------------------------------------
# Página de despacho (calculadora pública)
# ---------------------------------------------------------------------------
class DespachoCalculadoraViewTests(TestCase):
    def setUp(self):
        from .models import ConfiguracionDespacho, ZonaDespacho
        ConfiguracionDespacho.objects.all().delete()
        ConfiguracionDespacho.objects.create(
            tarifa_fija=2990, tarifa_por_km=250, tarifa_por_kg=90,
            peso_promedio_kg=Decimal('2.00'), km_maximo=40, peso_maximo_kg=Decimal('120'),
        )
        self.zona = ZonaDespacho.objects.create(comuna='Comuna Prueba', km=10)

    def test_muestra_tarifas_y_formulario_sin_calcular(self):
        response = self.client.get(reverse('despacho'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Despacho')
        self.assertContains(response, '$2.990')
        self.assertContains(response, 'Comuna Prueba')

    def test_calcula_por_comuna(self):
        response = self.client.get(reverse('despacho'), {'comuna': self.zona.pk, 'unidades': 3})
        self.assertContains(response, '$6.030')
        self.assertContains(response, '$5.067')
        self.assertContains(response, '$963')

    def test_calcula_por_km_manual(self):
        response = self.client.get(reverse('despacho'), {'km': '10', 'unidades': '3'})
        self.assertContains(response, '$6.030')

    def test_distancia_fuera_de_cobertura_muestra_error_sin_romper(self):
        response = self.client.get(reverse('despacho'), {'km': '90', 'unidades': '3'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'distancia')
        self.assertNotContains(response, 'Total del despacho')

    def test_datos_no_numericos_no_rompen_la_pagina(self):
        response = self.client.get(reverse('despacho'), {'km': 'abc', 'unidades': 'x'})
        self.assertEqual(response.status_code, 200)

    def test_unidades_se_precargan_desde_el_carrito(self):
        sesion = self.client.session
        sesion['carrito'] = {
            '1': {'id': 1, 'nombre': 'A', 'precio': 1000, 'cantidad': 2},
            '2': {'id': 2, 'nombre': 'B', 'precio': 500, 'cantidad': 3},
        }
        sesion.save()
        response = self.client.get(reverse('despacho'))
        self.assertContains(response, 'value="5"')


# ---------------------------------------------------------------------------
# Solicitud de despacho asociada a la cuenta
# ---------------------------------------------------------------------------
class SolicitudDespachoTests(TestCase):
    def setUp(self):
        from .models import ConfiguracionDespacho, ZonaDespacho
        ConfiguracionDespacho.objects.all().delete()
        ConfiguracionDespacho.objects.create(
            tarifa_fija=2990, tarifa_por_km=250, tarifa_por_kg=90,
            peso_promedio_kg=Decimal('2.00'), km_maximo=40, peso_maximo_kg=Decimal('120'),
        )
        self.zona = ZonaDespacho.objects.create(comuna='Comuna Prueba', km=10)
        self.url = reverse('despacho_solicitar')
        self.datos = {
            'nombre_contacto': 'María Pérez',
            'telefono': '+56 9 1234 5678',
            'direccion': 'Av. Siempre Viva 742, depto 3',
            'comuna': self.zona.pk,
            'referencia': 'Portón verde',
            'unidades': 3,
        }

    def _iniciar_sesion(self, usuario='cliente1'):
        sesion = self.client.session
        sesion['usuario_ficticio'] = usuario
        sesion['usuario_registrado'] = {'usuario': usuario, 'correo': f'{usuario}@correo.cl', 'contrasena': 'x'}
        sesion.save()

    def test_sin_sesion_redirige_al_login(self):
        response = self.client.get(self.url)
        self.assertRedirects(response, f"{reverse('login')}?next={self.url}", fetch_redirect_response=False)

    def test_formulario_se_muestra_con_sesion(self):
        self._iniciar_sesion()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="direccion"')
        self.assertContains(response, 'cliente1')

    def test_solicitud_valida_queda_asociada_a_la_cuenta_con_costo_calculado(self):
        from .models import SolicitudDespacho
        self._iniciar_sesion('cliente1')
        response = self.client.post(self.url, self.datos)
        self.assertRedirects(response, reverse('despacho_solicitudes'), fetch_redirect_response=False)
        solicitud = SolicitudDespacho.objects.get()
        self.assertEqual(solicitud.cuenta, 'cliente1')
        self.assertEqual(solicitud.correo, 'cliente1@correo.cl')
        self.assertEqual(solicitud.comuna, self.zona)
        self.assertEqual(solicitud.km, 10)
        self.assertEqual(solicitud.peso_kg, Decimal('6.00'))
        self.assertEqual(solicitud.total, 6030)
        self.assertEqual(solicitud.estado, SolicitudDespacho.Estado.SOLICITADO)

    def test_el_costo_lo_calcula_el_servidor_aunque_el_cliente_lo_envie(self):
        from .models import SolicitudDespacho
        self._iniciar_sesion()
        self.client.post(self.url, dict(self.datos, total=1, km=1))
        self.assertEqual(SolicitudDespacho.objects.get().total, 6030)

    def test_usuario_django_autenticado_queda_en_la_solicitud(self):
        from .models import SolicitudDespacho
        usuario = get_user_model().objects.create_user(username='staff_d', password='x', is_staff=True)
        self.client.force_login(usuario)
        self._iniciar_sesion('staff_d')
        self.client.post(self.url, self.datos)
        self.assertEqual(SolicitudDespacho.objects.get().usuario, usuario)

    def test_telefono_invalido_se_rechaza(self):
        from .models import SolicitudDespacho
        self._iniciar_sesion()
        response = self.client.post(self.url, dict(self.datos, telefono='12345'))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(SolicitudDespacho.objects.exists())
        self.assertContains(response, 'teléfono')

    def test_campos_obligatorios_vacios_se_rechazan(self):
        from .models import SolicitudDespacho
        self._iniciar_sesion()
        response = self.client.post(self.url, {})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(SolicitudDespacho.objects.exists())

    def test_peso_sobre_el_maximo_se_rechaza(self):
        from .models import SolicitudDespacho
        self._iniciar_sesion()
        response = self.client.post(self.url, dict(self.datos, unidades=61))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(SolicitudDespacho.objects.exists())
        self.assertContains(response, 'peso')

    def test_fecha_preferida_en_domingo_o_pasada_se_rechaza(self):
        import datetime
        from .models import SolicitudDespacho
        self._iniciar_sesion()
        hoy = timezone.localdate()
        domingo = hoy + datetime.timedelta(days=(6 - hoy.weekday()) % 7 or 7)
        ayer = hoy - datetime.timedelta(days=1)
        for fecha in (domingo, ayer):
            with self.subTest(fecha=fecha):
                response = self.client.post(self.url, dict(self.datos, fecha_preferida=fecha.isoformat()))
                self.assertEqual(response.status_code, 200)
        self.assertFalse(SolicitudDespacho.objects.exists())

    def test_fecha_preferida_dia_habil_se_acepta(self):
        import datetime
        from .models import SolicitudDespacho
        self._iniciar_sesion()
        fecha = timezone.localdate() + datetime.timedelta(days=1)
        while fecha.weekday() == 6:
            fecha += datetime.timedelta(days=1)
        self.client.post(self.url, dict(self.datos, fecha_preferida=fecha.isoformat()))
        self.assertEqual(SolicitudDespacho.objects.get().fecha_preferida, fecha)

    def test_pedido_asociado_debe_ser_de_la_misma_cuenta(self):
        from .models import SolicitudDespacho
        propio = Pedido.objects.create(nombre_cliente='cliente1', total=1000)
        ajeno = Pedido.objects.create(nombre_cliente='otro', total=1000)
        self._iniciar_sesion('cliente1')
        rechazo = self.client.post(self.url, dict(self.datos, pedido=ajeno.pk))
        self.assertEqual(rechazo.status_code, 200)
        self.assertFalse(SolicitudDespacho.objects.exists())
        self.client.post(self.url, dict(self.datos, pedido=propio.pk))
        self.assertEqual(SolicitudDespacho.objects.get().pedido, propio)

    def test_listado_muestra_solo_las_solicitudes_de_la_cuenta(self):
        self._iniciar_sesion('cliente1')
        self.client.post(self.url, dict(self.datos, direccion='Calle Propia 123'))
        self.client.logout()
        self._iniciar_sesion('cliente2')
        self.client.post(self.url, dict(self.datos, direccion='Calle Ajena 999'))
        response = self.client.get(reverse('despacho_solicitudes'))
        self.assertContains(response, 'Calle Ajena 999')
        self.assertNotContains(response, 'Calle Propia 123')

    def test_listado_sin_sesion_redirige_al_login(self):
        response = self.client.get(reverse('despacho_solicitudes'))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('login'), response['Location'])


# ---------------------------------------------------------------------------
# Administración de despachos
# ---------------------------------------------------------------------------
class DespachoAdministracionTests(TestCase):
    def setUp(self):
        self.staff = get_user_model().objects.create_user(
            username='staff_despacho', password='x', is_staff=True,
        )
        self.client.force_login(self.staff)

    def test_modelos_registrados_y_accesibles_para_el_personal(self):
        for modelo in ('configuraciondespacho', 'zonadespacho', 'solicituddespacho'):
            with self.subTest(modelo=modelo):
                response = self.client.get(reverse(f'admin:catalogo_{modelo}_changelist'))
                self.assertEqual(response.status_code, 200)

    def test_menu_administrativo_enlaza_los_despachos(self):
        response = self.client.get(reverse('admin_landing'))
        self.assertContains(response, reverse('admin:catalogo_solicituddespacho_changelist'))


class ApiJwtTests(TestCase):
    """Etapa 3: autenticación JWT. Lectura pública; escritura solo con token del personal."""

    def setUp(self):
        User = get_user_model()
        self.clave = 'clave-segura-123'
        self.staff = User.objects.create_user(username='api_staff', password=self.clave, is_staff=True)
        self.cliente = User.objects.create_user(username='api_cliente', password=self.clave)
        self.categoria = Categoria.objects.create(nombre="Categoría JWT")
        self.producto = Producto.objects.create(
            nombre="Llave JWT", categoria=self.categoria, precio=5990, stock=3,
        )
        self.url_lista = '/api/productos/'
        self.url_detalle = f'/api/productos/{self.producto.pk}/'
        self.datos = {'nombre': 'Alicate nuevo', 'categoria': 'Categoría JWT', 'precio': 7990, 'stock': 2}

    def _token(self, username='api_staff'):
        response = self.client.post(
            '/api/token/', {'username': username, 'password': self.clave}, content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        return response.json()

    def _con_token(self, metodo, url, datos=None, token=None):
        return getattr(self.client, metodo)(
            url, data=datos, content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {token}',
        )

    # --- obtención de tokens ---
    def test_credenciales_validas_entregan_access_y_refresh(self):
        tokens = self._token()
        self.assertEqual(set(tokens), {'access', 'refresh'})

    def test_credenciales_incorrectas_responden_401(self):
        response = self.client.post(
            '/api/token/', {'username': 'api_staff', 'password': 'otra'}, content_type='application/json',
        )
        self.assertEqual(response.status_code, 401)
        self.assertNotIn('access', response.json())

    def test_cuenta_inactiva_no_obtiene_token(self):
        self.staff.is_active = False
        self.staff.save()
        response = self.client.post(
            '/api/token/', {'username': 'api_staff', 'password': self.clave}, content_type='application/json',
        )
        self.assertEqual(response.status_code, 401)

    def test_token_sin_datos_responde_400(self):
        response = self.client.post('/api/token/', {}, content_type='application/json')
        self.assertEqual(response.status_code, 400)

    def test_refresh_entrega_un_access_nuevo_que_sirve_para_escribir(self):
        refresh = self._token()['refresh']
        response = self.client.post('/api/token/refresh/', {'refresh': refresh}, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        nuevo = response.json()['access']
        self.assertEqual(self._con_token('post', self.url_lista, self.datos, nuevo).status_code, 201)

    def test_refresh_invalido_responde_401(self):
        response = self.client.post('/api/token/refresh/', {'refresh': 'no-es-un-token'}, content_type='application/json')
        self.assertEqual(response.status_code, 401)

    # --- lectura pública ---
    def test_lectura_sigue_siendo_publica_sin_token(self):
        self.assertEqual(self.client.get(self.url_lista).status_code, 200)
        self.assertEqual(self.client.get(self.url_detalle).status_code, 200)

    def test_la_api_no_expone_el_costo_interno(self):
        self.assertNotIn('costo', self.client.get(self.url_detalle).json())

    # --- escritura sin token: 401 ---
    def test_escritura_sin_token_responde_401_y_no_modifica_nada(self):
        cantidad = Producto.objects.count()
        self.assertEqual(self.client.post(self.url_lista, self.datos, content_type='application/json').status_code, 401)
        self.assertEqual(self.client.put(self.url_detalle, self.datos, content_type='application/json').status_code, 401)
        self.assertEqual(self.client.patch(self.url_detalle, {'stock': 99}, content_type='application/json').status_code, 401)
        self.assertEqual(self.client.delete(self.url_detalle).status_code, 401)
        self.assertEqual(Producto.objects.count(), cantidad)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 3)

    def test_respuesta_401_indica_el_esquema_bearer(self):
        response = self.client.post(self.url_lista, self.datos, content_type='application/json')
        self.assertIn('Bearer', response['WWW-Authenticate'])

    def test_token_mal_formado_responde_401(self):
        response = self._con_token('post', self.url_lista, self.datos, 'abc.def.ghi')
        self.assertEqual(response.status_code, 401)

    def test_token_expirado_responde_401(self):
        from datetime import timedelta
        from rest_framework_simplejwt.tokens import AccessToken
        token = AccessToken.for_user(self.staff)
        token.set_exp(lifetime=-timedelta(minutes=1))
        self.assertEqual(self._con_token('post', self.url_lista, self.datos, str(token)).status_code, 401)

    def test_refresh_token_no_sirve_como_access_token(self):
        refresh = self._token()['refresh']
        self.assertEqual(self._con_token('post', self.url_lista, self.datos, refresh).status_code, 401)

    # --- escritura con token ---
    def test_escritura_con_token_del_personal_funciona(self):
        access = self._token()['access']
        self.assertEqual(self._con_token('post', self.url_lista, self.datos, access).status_code, 201)
        self.assertEqual(self._con_token('patch', self.url_detalle, {'stock': 10}, access).status_code, 200)
        self.assertEqual(self._con_token('delete', self.url_detalle, None, access).status_code, 204)

    def test_con_token_los_datos_invalidos_siguen_dando_400(self):
        access = self._token()['access']
        response = self._con_token('post', self.url_lista, dict(self.datos, precio=-1), access)
        self.assertEqual(response.status_code, 400)

    def test_cuenta_sin_permisos_de_personal_recibe_403(self):
        access = self._token('api_cliente')['access']
        cantidad = Producto.objects.count()
        self.assertEqual(self._con_token('post', self.url_lista, self.datos, access).status_code, 403)
        self.assertEqual(self._con_token('delete', self.url_detalle, None, access).status_code, 403)
        self.assertEqual(Producto.objects.count(), cantidad)
        self.assertEqual(self.client.get(self.url_lista, HTTP_AUTHORIZATION=f'Bearer {access}').status_code, 200)

    # --- configuración ---
    def test_clave_de_firma_es_distinta_de_la_secret_key(self):
        self.assertNotEqual(settings.SIMPLE_JWT['SIGNING_KEY'], settings.SECRET_KEY)
        self.assertGreaterEqual(len(settings.SIMPLE_JWT['SIGNING_KEY']), 32)

    def test_access_token_dura_poco_y_el_refresh_un_dia_como_maximo(self):
        from datetime import timedelta
        self.assertLessEqual(settings.SIMPLE_JWT['ACCESS_TOKEN_LIFETIME'], timedelta(hours=1))
        self.assertLessEqual(settings.SIMPLE_JWT['REFRESH_TOKEN_LIFETIME'], timedelta(days=1))
        self.assertEqual(settings.SIMPLE_JWT['AUTH_HEADER_TYPES'], ('Bearer',))
