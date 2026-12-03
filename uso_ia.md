# Uso de IA — Evaluación 4 (ES4) · TI3041 Programación Back End

Proyecto: API REST del catálogo (Django REST Framework + JWT).

## Parte 1 — Registro de consultas

> Una entrada por cada consulta hecha a la IA durante la evaluación: prompt textual, resumen de la respuesta
> y qué se usó o modificó. Incluir especialmente la colección de pruebas y las pruebas que fallaron al inicio.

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
fallaron todos antes de implementar y pasaron después.

---

### Consulta 2 (plantilla para completar con otras consultas)
**Prompt (textual):**

**Resumen de la respuesta:**

**Qué usé o modifiqué antes de integrarla:**

---

## Parte 2 — Explicación del proceso (con mis propias palabras, 10 a 20 líneas)

(Escribir al final de la evaluación, sin usar IA para redactarlo.)
