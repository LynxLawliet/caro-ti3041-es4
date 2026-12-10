# Catálogo Online — API REST (ES4 · TI3041 Programación Back End)

Catálogo de una ferretería con sitio web y API REST (Django REST Framework + JWT).

## Instalación

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

`migrate` deja la base con los 41 productos de ejemplo. El sitio queda en http://127.0.0.1:8000/.

## API

| Método | Ruta | Acceso |
|---|---|---|
| POST | `/api/token/` | Público: entrega `access` y `refresh` |
| POST | `/api/token/refresh/` | Público: renueva el `access` |
| GET | `/api/productos/` y `/api/productos/<id>/` | Público (200, 404 si no existe) |
| POST, PUT, PATCH, DELETE | `/api/productos/` y `/api/productos/<id>/` | Token de una cuenta con `is_staff` (401 sin token, 403 sin permiso, 400 si los datos no son válidos) |

Ejemplo con curl (en PowerShell se usa `curl.exe`):

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/token/ -H "Content-Type: application/json" -d '{"username":"USUARIO","password":"CLAVE"}'
curl.exe http://127.0.0.1:8000/api/productos/
```

## Pruebas

```powershell
python manage.py test                       # pruebas automáticas de Django
python coleccion_pruebas_api.py --usuario USUARIO --clave CLAVE   # colección HTTP (servidor en marcha)
```

Los resultados esperados y obtenidos están en `pruebas_api.md`. El registro del uso de IA está en `uso_ia.md`.
