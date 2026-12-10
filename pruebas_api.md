# Pruebas de la API REST — Evaluación 4 (ES4) · TI3041

API del catálogo `Ferretería Caro-Kahn`: `/api/productos/` (lectura pública, escritura con JWT) y `/api/token/`.

## 1. Cómo se probó

- **Colección:** `coleccion_pruebas_api.py` (en la raíz del proyecto). La generó la IA y hace peticiones HTTP reales contra un servidor
  levantado con `python manage.py runserver`; no usa el cliente de pruebas de Django. Recorre lectura, JWT y escritura, compara lo
  esperado con lo obtenido y entrega esta tabla. Todo producto que crea lo elimina al terminar.
- **Entorno de la ejecución:** copia del proyecto y de la base de datos (42 productos) en una carpeta temporal, servidor en
  `127.0.0.1:8765`, una cuenta `is_staff` y otra sin `is_staff` creadas solo en la copia. Así no quedaron datos de prueba en la base real.
- **Para repetirla:**
  ```
  python manage.py runserver
  python coleccion_pruebas_api.py --usuario <cuenta_staff> --clave <clave> --cliente <cuenta_normal> --cliente-clave <clave>
  ```
- Además de la colección, la suite de Django (`python manage.py test`) tiene 150 pruebas automáticas que pasan.

## 2. Resultados de la colección (esperado vs obtenido)

| Caso | Qué se prueba | Esperado | Obtenido | Resultado |
|---|---|---|---|---|
| L1 | GET listado sin token | 200 | 200 | OK |
| L2 | El listado es JSON con al menos 40 productos (catálogo mínimo de la evaluación) | >= 40 productos | 42 productos | OK |
| L3 | GET detalle de un producto existente | 200 | 200 | OK |
| L4 | El detalle trae los campos del serializer y no expone el costo interno | campos del serializer, sin "costo" | ['actualizado_en', 'categoria', 'creado_en', 'descripcion', 'id', 'imagen_url', 'nombre', 'precio', 'stock', 'visible'] | OK |
| L5 | GET detalle inexistente (id 999999) | 404 | 404 | OK |
| L6 | GET con id no numérico (/abc/) | 404 | 404 | OK |
| A1 | Token con credenciales válidas | 200 | 200 | OK |
| A2 | La respuesta trae access y refresh | claves ['access', 'refresh'] | ['access', 'refresh'] | OK |
| A3 | Token con contraseña incorrecta | 401 | 401 | OK |
| A4 | Token sin enviar datos | 400 | 400 | OK |
| A5 | Refresh con token válido entrega un access nuevo | 200 con access | 200 con access | OK |
| A6 | Refresh con token inventado | 401 | 401 | OK |
| A7 | El refresh token no sirve como access token | 401 | 401 | OK |
| W1 | POST sin token | 401 | 401 | OK |
| W2 | PUT sin token | 401 | 401 | OK |
| W3 | PATCH sin token | 401 | 401 | OK |
| W4 | DELETE sin token | 401 | 401 | OK |
| W5 | POST con token mal formado | 401 | 401 | OK |
| W6 | Las escrituras rechazadas no cambian el catálogo | 42 productos | 42 productos | OK |
| W7 | POST con token de cuenta sin is_staff | 403 | 403 | OK |
| W8 | GET con token de cuenta sin is_staff sigue permitido | 200 | 200 | OK |
| C1 | POST válido | 201 | 201 | OK |
| C2 | El producto creado devuelve id y los datos enviados | id y nombre enviados | id=43, nombre=Producto de prueba b0e77c | OK |
| C3 | El producto creado se puede leer después | 200 con el mismo nombre | 200 Producto de prueba b0e77c | OK |
| C4 | POST con nombre corto, categoría inexistente, precio y stock negativos | 400 con errores en ['categoria', 'nombre', 'precio', 'stock'] | 400 con errores en ['categoria', 'nombre', 'precio', 'stock'] | OK |
| C5 | POST sin campos obligatorios | 400 con errores en ['categoria', 'nombre', 'precio', 'stock'] | 400 con errores en ['categoria', 'nombre', 'precio', 'stock'] | OK |
| C6 | POST con precio decimal (10.5) | 400 con errores en ['precio'] | 400 con errores en ['precio'] | OK |
| C7 | POST con precio de texto | 400 con errores en ['precio'] | 400 con errores en ['precio'] | OK |
| C8 | POST con nombre de 201 caracteres | 400 con errores en ['nombre'] | 400 con errores en ['nombre'] | OK |
| C9 | POST con imagen_url inválida | 400 con errores en ['imagen_url'] | 400 con errores en ['imagen_url'] | OK |
| C10 | POST con cuerpo que no es JSON válido | 400 | 400 | OK |
| C11 | POST con espacios en el nombre y un id forzado en el cuerpo | 201, nombre sin espacios e id asignado por el servidor | 201, nombre=Con espacios b0e77c, id=44 | OK |
| C12 | PUT válido reemplaza el producto | 200 con precio 15990 y stock 9 | 200 precio=15990 stock=9 | OK |
| C13 | PUT incompleto (solo nombre) | 400 | 400 | OK |
| C14 | PUT con precio negativo | 400 con errores en ['precio'] | 400 con errores en ['precio'] | OK |
| C15 | PATCH cambia solo el stock | 200, stock 25 y precio 15990 | 200 stock=25 precio=15990 | OK |
| C16 | PATCH con stock negativo | 400 con errores en ['stock'] | 400 con errores en ['stock'] | OK |
| C17 | PATCH con categoría inexistente | 400 con errores en ['categoria'] | 400 con errores en ['categoria'] | OK |
| C18 | Los PATCH inválidos no modificaron el producto | stock 25 | stock 25 | OK |
| C19 | PUT sobre un id inexistente | 404 | 404 | OK |
| C20 | PATCH sobre un id inexistente | 404 | 404 | OK |
| C21 | DELETE sobre un id inexistente | 404 | 404 | OK |
| D1 | DELETE del producto de prueba | 204 | 204 | OK |
| D2 | GET del producto eliminado | 404 | 404 | OK |
| D3 | DELETE repetido del mismo producto | 404 | 404 | OK |
| D4 | El catálogo queda igual que al empezar | 42 productos | 42 productos | OK |

Resumen: 46 de 46 pruebas coinciden con lo esperado; 0 fallan.

Los casos están agrupados por letra: **L** lectura (Etapa 1), **A** autenticación JWT (Etapa 3), **W** escritura sin permiso (401 y 403),
**C** escritura con token y validaciones (Etapa 2), **D** eliminación y limpieza.

## 3. Fallas reales

**Con el código final no falló ninguna prueba (46 de 46).** Las fallas que sí ocurrieron durante el desarrollo fueron estas:

1. **Etapa 2, primera ejecución de las pruebas de escritura.** Las 14 pruebas fallaron con `401` cuando esperaban `201`, `200`, `204`,
   `400` o `404`. Causa: la configuración global exigía autenticación (`IsAuthenticatedOrReadOnly`) y la Etapa 2 aún no tenía JWT, así que
   no se podía probar nada de escritura. Corrección: en la Etapa 2 el viewset usó `AllowAny` de forma temporal, y en la Etapa 3 se reemplazó
   por un permiso propio.
2. **Etapa 3, antes de implementar el JWT.** Las pruebas de `ApiJwtTests` fallaron (11 fallas y 3 errores) porque `/api/token/` no existía,
   la escritura sin token seguía abierta (devolvía 201 en lugar de 401) y faltaba la configuración `SIMPLE_JWT`. Pasaron al implementar.
3. **Control negativo (verifica que la colección sí detecta errores).** Quité temporalmente la protección de escritura en la copia del proyecto
   y volví a ejecutar la colección. Fallaron 6 de 46 pruebas, justo las que dependen de la seguridad:

| Caso | Qué se prueba | Esperado | Obtenido | Resultado |
|---|---|---|---|---|
| W1 | POST sin token | 401 | 201 | FALLA |
| W2 | PUT sin token | 401 | 200 | FALLA |
| W3 | PATCH sin token | 401 | 200 | FALLA |
| W4 | DELETE sin token | 401 | 204 | FALLA |
| W7 | POST con token de cuenta sin is_staff | 403 | 201 | FALLA |
| D4 | El catálogo queda igual que al empezar | 42 productos | 43 productos | FALLA |

   Después restauré el código y la colección volvió a dar 46 de 46.

## 4. Verificación del resto del programa

Con otra copia de la base se recorrieron todas las pantallas y el flujo de compra completo (63 verificaciones):

- **Visitante:** inicio, catálogo con búsqueda y filtro, detalle de producto, contacto, términos, despacho, carrito, login y registro responden bien.
  Un producto o una ruta inexistente muestra la página 404 propia, y las pantallas de administración redirigen al login.
- **Administrador:** panel, catálogo, alta, edición, eliminación, los cuatro reportes con sus filtros, consultas y el Django Admin (productos, consultas,
  tarifas, comunas y solicitudes de despacho) abren con 200.
- **Flujo del cliente:** registro, agregar al carrito, checkout, pedido confirmado (el stock bajó en 2 y se creó 1 pedido), solicitud de despacho ligada a la cuenta
  y al pedido con el total calculado, listado "mis solicitudes" y formulario de contacto, todo correcto.
- La única marca de falla fue un error de mi propia verificación: esperaba que `ContenidoSitio` estuviera en el Django Admin, pero esa tabla se edita desde el Panel.
  No es un defecto del programa.

## 5. Límites de lo probado

- No hay límite de intentos en `/api/token/` (se descartó a propósito; ver `uso_ia.md`) ni revocación de refresh tokens.
- Las pruebas se hicieron en `runserver` con SQLite; no se probó un despliegue de producción.
