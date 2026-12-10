# Colección de pruebas con curl (versión resumida)

Servidor en marcha en `http://127.0.0.1:8000`. En PowerShell usar `curl.exe`. La colección completa (46 casos) es `coleccion_pruebas_api.py`.

| # | Prueba | Comando | Esperado |
|---|---|---|---|
| 1 | Lista pública | `curl.exe -i http://127.0.0.1:8000/api/productos/` | 200 |
| 2 | Detalle inexistente | `curl.exe -i http://127.0.0.1:8000/api/productos/999999/` | 404 |
| 3 | Escribir sin token | `curl.exe -i -X POST http://127.0.0.1:8000/api/productos/ -H "Content-Type: application/json" -d '{}'` | 401 |
| 4 | Obtener token | `curl.exe -X POST http://127.0.0.1:8000/api/token/ -H "Content-Type: application/json" -d '{"username":"USUARIO","password":"CLAVE"}'` | 200 con `access` y `refresh` |
| 5 | Crear con datos inválidos | `curl.exe -i -X POST http://127.0.0.1:8000/api/productos/ -H "Authorization: Bearer TOKEN" -H "Content-Type: application/json" -d '{}'` | 400 |
| 6 | Renovar token | `curl.exe -X POST http://127.0.0.1:8000/api/token/refresh/ -H "Content-Type: application/json" -d '{"refresh":"REFRESH"}'` | 200 con `access` nuevo |

Reemplazar `USUARIO`, `CLAVE`, `TOKEN` y `REFRESH` por los valores reales. Los resultados obtenidos se anotan en `pruebas_api.md`.
