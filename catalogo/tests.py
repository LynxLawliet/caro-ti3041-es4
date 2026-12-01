from decimal import Decimal

from django.conf import settings
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.contrib import admin
from django.contrib.sessions.models import Session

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
        self.assertContains(response, 'href="#nuevo-producto-admin"')
        self.assertContains(response, 'href="#contenido-admin"')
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

        self.assertEqual(response.status_code, 200)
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
        self.assertEqual(
            list(Pedido.obtener_historial(usuario=usuario)),
            [pedido],
        )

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
        self.assertContains(response, 'Reporte de Productos por Categoría')

        categorias = response.context['categorias_reporte']
        cat = next(c for c in categorias if c.nombre == self.cat_test.nombre)

        # Verificación de annotate en la categoría creada: 3 productos, stock total 18, promedio (6000+4000+14000)/3 = 8000
        self.assertEqual(cat.total_productos, 3)
        self.assertEqual(cat.stock_total, 18)
        self.assertAlmostEqual(float(cat.promedio_precio), 8000.0, delta=1)
        self.assertEqual(cat.precio_minimo, 4000)
        self.assertEqual(cat.precio_maximo, 14000)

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
        response = self.client.get(reverse('inicio'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse('reporte_resumen'))
        self.assertContains(response, reverse('reporte_critico'))

        catalogo_resp = self.client.get(reverse('lista'))
        self.assertEqual(catalogo_resp.status_code, 200)
        self.assertContains(catalogo_resp, reverse('reporte_resumen'))
        self.assertContains(catalogo_resp, reverse('reporte_critico'))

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
        mas = list(resp.context['mas_vendidos'])
        self.assertEqual(mas[0]['unidades'], 3)
        self.assertEqual(mas[0]['ingresos'], 3000)

    def test_doble_filtro_estado_y_cliente_y_orden(self):
        resp = self.client.get(reverse('ventas') + '?estado=confirmado&cliente=an')
        self.assertEqual([p.pk for p in resp.context['pedidos']], [self.p1.pk])
        resp = self.client.get(reverse('ventas') + '?orden=total&dir=asc')
        totales = [p.total for p in resp.context['pedidos']]
        self.assertEqual(totales, sorted(totales))

    def test_ventas_solo_para_administradores(self):
        self.client.logout()
        self.assertRedirects(self.client.get(reverse('ventas')), reverse('lista'))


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
