# Uso de IA — Evaluación 4 (ES4) · TI3041 Programación Back End

Proyecto: API REST del catálogo (Django REST Framework + JWT).

## Parte 1 — Registro de consultas

> Una entrada por cada consulta hecha a la IA durante la evaluación: prompt textual, resumen de la respuesta
> y qué se usó o modificó. Incluir especialmente la colección de pruebas y las pruebas que fallaron al inicio.

### Consulta — Etapas 0 y 1: preparación del proyecto y lectura de la API
**Prompt (textual):** Analiza el proyecto y prepara la aplicación de las instrucciones de la Evaluación 4

**Resumen de la respuesta:** La IA desglosó las instrucciones de la evaluación en una lista ordenada de pasos (instalar DRF, serializer,
vistas de lectura GET lista y detalle con 200 y 404, y los commits `etapa-0-drf` y `etapa-1-lectura`).

**Qué usé o modifiqué antes de integrarla:** El trabajo administrativo y teórico lo hice yo. De la IA usé la ayuda en código repetitivo
(`ProductoSerializer`, `ProductoViewSet`, rutas con `DefaultRouter`) y revisé cada archivo antes de hacer el commit.

---

### Consulta — Etapa 2: escritura de la API
**Prompt (textual):** "Prepara el programa para la etapa 2"

**Resumen de la respuesta:** La IA escribió primero las pruebas (`ApiProductosEscrituraTests`) para POST, PUT, PATCH y DELETE, con respuesta 400 ante
datos inválidos. Al correrlas fallaron con 401 en lugar de 201/400, porque el permiso global `IsAuthenticatedOrReadOnly` ya estaba activo.

**Qué usé o modifiqué antes de integrarla:** Dejé `AllowAny` de forma temporal en esta etapa para poder probar la escritura sin token, y lo reemplacé en la Etapa 3
por un permiso propio. Revisé que las validaciones del serializer (precio, stock, nombre) devolvieran 400 y no 500.

---

### Consulta — Verificación de la Landing page
**Prompt (textual):** "Verifica que el programa tenga una arquitectura completa de una Landing page, para llenar cualquier vacío que rompa con el ecosistema del proyecto."

**Resumen de la respuesta:** La IA revisó la estructura del sitio y detectó vacíos: páginas de error 404 y 500 propias, descripción meta y favicon,
y enlaces del pie de página. Agregó pruebas (`LandingArquitecturaTests`) y las plantillas que faltaban.

**Qué usé o modifiqué antes de integrarla:** Aprobé los cambios después de ver la página en el navegador y de correr la suite de pruebas completa.

---

### Consulta — Términos y Condiciones, y despacho
**Prompt (textual):** "Inventa el texto de Términos y Condiciones, según las normas chilenas (Que se pueda actualizar desde el Administrador) y Agrega la página de opciones para el despacho con el cálculo por KM de distancia, KG de carga y gasto fijo (El peso de carga es el promedio de una herramienta, al ser ferretería y no tener maquinaria pesada la variación debería ser baja), también puedes usar de referencia los cálculos de otras páginas y normas chilenas (Si aplica), por último añade el despacho por medio de un formulario asociado a la cuenta utilizada"

**Resumen de la respuesta:** La IA redactó unos términos basados en las leyes 19.496 y 19.628 (editables desde el Panel), un cálculo de despacho
(tarifa fija + km × tarifa por km + kg × tarifa por kg, calculado en el servidor) y un formulario de solicitud ligado a la cuenta, con modelos, migraciones y 150 pruebas.

**Qué usé o modifiqué antes de integrarla:** El texto legal es un borrador inventado, no asesoría legal: dejé marcado el dato de RUT y domicilio para completarlo yo.
Las tarifas y las distancias por comuna son valores aproximados que se ajustan desde el Administrador. Esta parte no pertenece a los requisitos de la API, pero está en el repositorio.

---

### Consulta — Etapa 3: seguridad del acceso con JWT
**Prompt (textual):** "Realiza los cambios necesarios para el commit de la etapa 3"
(contexto: Etapa 3 de la evaluación, JWT con `/api/token/` y refresh, y 401 sin token en las escrituras).

**Resumen de la respuesta:** La IA propuso proteger la escritura con JWT y revisó seis recomendaciones de seguridad.
Antes de integrarlas las contrasté con la documentación oficial:

| Recomendación de la IA | Validación en documentación oficial | Decisión |
|---|---|---|
| Access token de vida corta | Simple JWT: por defecto dura 5 min y se cambia con `ACCESS_TOKEN_LIFETIME`. La doc no da un valor recomendado. | Adoptada: 15 min (valor propio, pensado para probar con Postman) |
| Clave de firma distinta de `SECRET_KEY` | Simple JWT: `SIGNING_KEY` usa `SECRET_KEY` por defecto y la doc recomienda un valor independiente. | Adoptada: `JWT_SIGNING_KEY` por variable de entorno, con valor de desarrollo |
| Lectura pública y escritura restringida | DRF: `IsAuthenticatedOrReadOnly` deja escribir a cualquier autenticado; `IsAdminUser` exige `is_staff`; los permisos propios usan `SAFE_METHODS`. Además el permiso por defecto de DRF es `AllowAny`. | Adoptada con permiso propio: solo cuentas `is_staff` escriben (401 sin token, 403 sin permiso) |
| Limitar intentos en `/api/token/` (throttling) | DRF: el throttling usa la caché, no es atómico y la propia doc dice que no es una medida de seguridad contra fuerza bruta. | Descartada: no resuelve el riesgo y habría que usar otra herramienta |
| Rotar y revocar refresh tokens | Simple JWT: `ROTATE_REFRESH_TOKENS` y `BLACKLIST_AFTER_ROTATION` valen `False` por defecto; la revocación requiere la app de blacklist. | Descartada por alcance: queda como mejora (agrega tablas) |
| No exponer el costo interno en la API | Recomendación propia de la IA, no viene de la documentación. | Adoptada: el serializer no incluye `costo` y hay un test |

Fuentes oficiales:
- https://django-rest-framework-simplejwt.readthedocs.io/en/latest/settings.html
- https://www.django-rest-framework.org/api-guide/permissions/
- https://www.django-rest-framework.org/api-guide/throttling/

**Qué usé o modifiqué antes de integrarla:** Cambié el tiempo del access token (15 min) y escribí un permiso propio
(`catalogo/permissions.py`) en vez de `IsAuthenticatedOrReadOnly`, para que un token de cuenta sin `is_staff` no pueda
escribir. Descarté throttling y blacklist por lo indicado en la tabla. Los tests que escribió la IA (`ApiJwtTests`)
casi todos fallaron antes de implementar (los de lectura pública siguieron pasando) y pasaron después.

---

### Consulta — Etapa 4: colección de pruebas y verificación general
**Prompt (textual):** "Haz los cambios necesarios para el commit de la etapa 4. Y verifica que no se haga roto ninguna función del programa"

**Resumen de la respuesta:** La IA generó `coleccion_pruebas_api.py`, una colección de 46 pruebas HTTP contra el servidor real (lectura, JWT,
escritura, validaciones 400, 401, 403 y 404, y limpieza de lo que crea). La ejecutó sobre una copia del proyecto y de la base de datos y documentó
lo esperado y lo obtenido en `pruebas_api.md`. También recorrió todas las pantallas y el flujo de compra con otra copia de la base (63 verificaciones)
y volvió a correr las 150 pruebas automáticas de Django.

**Resultado y fallas:** La colección dio 46 de 46 con el código final. Las fallas reales que aparecieron antes (401 en lugar de 201 en la Etapa 2,
pruebas de JWT en rojo antes de implementarlo) y un control negativo en que se quitó la protección y fallaron 6 pruebas están en `pruebas_api.md`.
En la verificación general hubo además dos tropiezos propios de la herramienta, no del programa: la primera ejecución quedó con la base vacía porque la
copia no incluyó `db.sqlite3`, y una comprobación esperaba una tabla en el Django Admin donde no corresponde.

**Qué usé o modifiqué antes de integrarla:** Dejé la colección como archivo del proyecto para poder repetirla en la revisión oral. Los archivos temporales
de la verificación (carpeta `_verif` y las copias de la base) no se subieron al repositorio. Revisé la tabla de resultados antes de citarla en `pruebas_api.md`.

---

## Parte 2 — Explicación del proceso (con mis propias palabras, 10 a 20 líneas)

A la IA le pedí asistencia en el desglose de las instrucciones para hacer una lista de pasos e iniciar en orden lógico la creación del proyecto, me encargué de todo el trabajo administrativo y teórico para posteriormente pedirle a la IA que me ayude en procesos de codificación repetitivos y sugerencias de buenas prácticas de codificación. También solicité opiniones en la arquitectura y el flujo de datos del proyecto para contrastar con mis ideas iniciales y cambiar ciertas condiciones de mi programa para estimular un código modular y robusto ante fallos específicos. También pedí una opinión sobre el diseño visual de la interface de la Landing page, así como la paleta de colores y combinación de estilos, tanto en objetos definidos en la página, al igual que en las transiciones para tener un estilo más intuitivo y usable. Otra tarea que utilicé con la IA fueron informes y/o explicaciones reiteradas de cada cambio realizado para entender lo que estaba haciendo y consolidar las ideas creativas iniciales, para posteriormente considerar cambios masivos necesarios y registrar el aprendizaje de los errores actuales para trabajos futuros, por ejemplo, preparar el entorno de programación de manera más sólida y aislada (pero preparar de manera profiláctica la unión con otro componente), anticipando situaciones como el código muerto, variables silenciosas, módulos duplicados, etc.
