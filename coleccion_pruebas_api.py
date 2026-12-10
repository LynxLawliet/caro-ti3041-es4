"""
Colección de pruebas de la API REST del catálogo (ES4 · TI3041).

Generada con ayuda de IA y ejecutada contra un servidor real (no usa el cliente de pruebas de Django).
Recorre lectura, JWT y escritura, compara lo esperado con lo obtenido y entrega una tabla en Markdown.

Uso (con el servidor corriendo: python manage.py runserver):
    python coleccion_pruebas_api.py --usuario USUARIO_STAFF --clave CLAVE
    python coleccion_pruebas_api.py --usuario USUARIO_STAFF --clave CLAVE --cliente USUARIO --cliente-clave CLAVE
    python coleccion_pruebas_api.py --usuario ... --clave ... --url http://127.0.0.1:8000 --salida resultados.md

- `--usuario` debe ser una cuenta con is_staff. `--cliente` es opcional: una cuenta sin is_staff para probar el 403.
- Solo usa la biblioteca estándar. Todo producto que crea lo elimina al terminar.
- Código de salida: 0 si todo coincide con lo esperado, 1 si alguna prueba falla.
"""
import argparse
import json
import sys
import urllib.error
import urllib.request
import uuid

FILAS = []
URL = ""


def llamar(metodo, ruta, cuerpo=None, token=None, crudo=None):
    """Hace una petición HTTP y devuelve (código, cuerpo_json_o_texto)."""
    datos = crudo if crudo is not None else (json.dumps(cuerpo).encode() if cuerpo is not None else None)
    cabeceras = {'Content-Type': 'application/json'}
    if token:
        cabeceras['Authorization'] = f'Bearer {token}'
    peticion = urllib.request.Request(URL + ruta, data=datos, headers=cabeceras, method=metodo)
    try:
        with urllib.request.urlopen(peticion, timeout=15) as respuesta:
            codigo, texto = respuesta.status, respuesta.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as error:
        codigo, texto = error.code, error.read().decode('utf-8', 'replace')
    try:
        return codigo, json.loads(texto) if texto else None
    except ValueError:
        return codigo, texto


def registrar(caso, descripcion, esperado, obtenido, cumple):
    FILAS.append((caso, descripcion, esperado, obtenido, 'OK' if cumple else 'FALLA'))


def verificar_codigo(caso, descripcion, esperado, obtenido):
    registrar(caso, descripcion, str(esperado), str(obtenido), esperado == obtenido)


def verificar_campos_error(caso, descripcion, codigo, datos, campos_esperados):
    campos = sorted(datos) if isinstance(datos, dict) else []
    cumple = codigo == 400 and set(campos_esperados) <= set(campos)
    registrar(caso, descripcion, f"400 con errores en {sorted(campos_esperados)}", f"{codigo} con errores en {campos}", cumple)


def correr(usuario, clave, cliente, clave_cliente):
    sufijo = uuid.uuid4().hex[:6]
    valido = {'nombre': f'Producto de prueba {sufijo}', 'categoria': None, 'precio': 12990, 'stock': 5}

    # ---------------- Lectura (Etapa 1)
    codigo, lista = llamar('GET', '/api/productos/')
    verificar_codigo('L1', 'GET listado sin token', 200, codigo)
    cantidad_inicial = len(lista) if isinstance(lista, list) else -1
    registrar('L2', 'El listado es JSON con al menos 40 productos (catálogo mínimo de la evaluación)',
              '>= 40 productos', f'{cantidad_inicial} productos', cantidad_inicial >= 40)
    if not (isinstance(lista, list) and lista):
        print('No se pudo leer el catálogo; se detiene la colección.', file=sys.stderr)
        return
    primero = lista[0]
    valido['categoria'] = primero['categoria']
    campos = {'id', 'nombre', 'categoria', 'precio', 'stock', 'descripcion', 'imagen_url', 'visible', 'creado_en', 'actualizado_en'}
    codigo, detalle = llamar('GET', f"/api/productos/{primero['id']}/")
    verificar_codigo('L3', 'GET detalle de un producto existente', 200, codigo)
    registrar('L4', 'El detalle trae los campos del serializer y no expone el costo interno',
              'campos del serializer, sin "costo"', f"{sorted(detalle) if isinstance(detalle, dict) else detalle}",
              isinstance(detalle, dict) and set(detalle) == campos and 'costo' not in detalle)
    verificar_codigo('L5', 'GET detalle inexistente (id 999999)', 404, llamar('GET', '/api/productos/999999/')[0])
    verificar_codigo('L6', 'GET con id no numérico (/abc/)', 404, llamar('GET', '/api/productos/abc/')[0])

    # ---------------- Autenticación JWT (Etapa 3)
    codigo, tokens = llamar('POST', '/api/token/', {'username': usuario, 'password': clave})
    verificar_codigo('A1', 'Token con credenciales válidas', 200, codigo)
    registrar('A2', 'La respuesta trae access y refresh', "claves ['access', 'refresh']",
              str(sorted(tokens)) if isinstance(tokens, dict) else str(tokens),
              isinstance(tokens, dict) and set(tokens) == {'access', 'refresh'})
    if not (isinstance(tokens, dict) and 'access' in tokens):
        print('No se obtuvo token; revisa usuario y clave (cuenta is_staff).', file=sys.stderr)
        return
    access, refresh = tokens['access'], tokens['refresh']
    verificar_codigo('A3', 'Token con contraseña incorrecta', 401, llamar('POST', '/api/token/', {'username': usuario, 'password': clave + 'x'})[0])
    verificar_codigo('A4', 'Token sin enviar datos', 400, llamar('POST', '/api/token/', {})[0])
    codigo, nuevo = llamar('POST', '/api/token/refresh/', {'refresh': refresh})
    registrar('A5', 'Refresh con token válido entrega un access nuevo', '200 con access',
              f"{codigo} {'con access' if isinstance(nuevo, dict) and 'access' in nuevo else 'sin access'}",
              codigo == 200 and isinstance(nuevo, dict) and 'access' in nuevo)
    verificar_codigo('A6', 'Refresh con token inventado', 401, llamar('POST', '/api/token/refresh/', {'refresh': 'abc'})[0])
    verificar_codigo('A7', 'El refresh token no sirve como access token', 401, llamar('POST', '/api/productos/', valido, token=refresh)[0])

    # ---------------- Escritura sin token (401)
    producto_url = f"/api/productos/{primero['id']}/"
    verificar_codigo('W1', 'POST sin token', 401, llamar('POST', '/api/productos/', valido)[0])
    verificar_codigo('W2', 'PUT sin token', 401, llamar('PUT', producto_url, valido)[0])
    verificar_codigo('W3', 'PATCH sin token', 401, llamar('PATCH', producto_url, {'stock': 1})[0])
    verificar_codigo('W4', 'DELETE sin token', 401, llamar('DELETE', producto_url)[0])
    verificar_codigo('W5', 'POST con token mal formado', 401, llamar('POST', '/api/productos/', valido, token='abc.def.ghi')[0])
    _, despues = llamar('GET', '/api/productos/')
    registrar('W6', 'Las escrituras rechazadas no cambian el catálogo', f'{cantidad_inicial} productos',
              f'{len(despues) if isinstance(despues, list) else "?"} productos', isinstance(despues, list) and len(despues) == cantidad_inicial)

    if cliente:
        codigo, tk = llamar('POST', '/api/token/', {'username': cliente, 'password': clave_cliente})
        if codigo == 200:
            verificar_codigo('W7', 'POST con token de cuenta sin is_staff', 403, llamar('POST', '/api/productos/', valido, token=tk['access'])[0])
            verificar_codigo('W8', 'GET con token de cuenta sin is_staff sigue permitido', 200, llamar('GET', '/api/productos/', token=tk['access'])[0])
        else:
            registrar('W7', 'POST con token de cuenta sin is_staff', '403', f'no se pudo obtener token ({codigo})', False)

    # ---------------- Escritura con token (Etapa 2)
    codigo, creado = llamar('POST', '/api/productos/', valido, token=access)
    verificar_codigo('C1', 'POST válido', 201, codigo)
    if not (isinstance(creado, dict) and 'id' in creado):
        print('No se pudo crear el producto de prueba; se detiene la colección.', file=sys.stderr)
        return
    nuevo_id = creado['id']
    ruta = f'/api/productos/{nuevo_id}/'
    try:
        registrar('C2', 'El producto creado devuelve id y los datos enviados', 'id y nombre enviados',
                  f"id={nuevo_id}, nombre={creado.get('nombre')}", creado.get('nombre') == valido['nombre'])
        codigo, leido = llamar('GET', ruta)
        registrar('C3', 'El producto creado se puede leer después', '200 con el mismo nombre',
                  f"{codigo} {leido.get('nombre') if isinstance(leido, dict) else leido}",
                  codigo == 200 and isinstance(leido, dict) and leido.get('nombre') == valido['nombre'])

        codigo, datos = llamar('POST', '/api/productos/', {'nombre': ' a ', 'categoria': 'No existe', 'precio': -1, 'stock': -5}, token=access)
        verificar_campos_error('C4', 'POST con nombre corto, categoría inexistente, precio y stock negativos', codigo, datos,
                               ['nombre', 'categoria', 'precio', 'stock'])
        codigo, datos = llamar('POST', '/api/productos/', {}, token=access)
        verificar_campos_error('C5', 'POST sin campos obligatorios', codigo, datos, ['nombre', 'categoria', 'precio', 'stock'])
        codigo, datos = llamar('POST', '/api/productos/', dict(valido, precio=10.5), token=access)
        verificar_campos_error('C6', 'POST con precio decimal (10.5)', codigo, datos, ['precio'])
        codigo, datos = llamar('POST', '/api/productos/', dict(valido, precio='abc'), token=access)
        verificar_campos_error('C7', 'POST con precio de texto', codigo, datos, ['precio'])
        codigo, datos = llamar('POST', '/api/productos/', dict(valido, nombre='N' * 201), token=access)
        verificar_campos_error('C8', 'POST con nombre de 201 caracteres', codigo, datos, ['nombre'])
        codigo, datos = llamar('POST', '/api/productos/', dict(valido, imagen_url='esto no es una url'), token=access)
        verificar_campos_error('C9', 'POST con imagen_url inválida', codigo, datos, ['imagen_url'])
        verificar_codigo('C10', 'POST con cuerpo que no es JSON válido', 400, llamar('POST', '/api/productos/', token=access, crudo=b'{no es json')[0])

        codigo, otro = llamar('POST', '/api/productos/', dict(valido, nombre=f'  Con espacios {sufijo}  ', id=999999), token=access)
        registrar('C11', 'POST con espacios en el nombre y un id forzado en el cuerpo', '201, nombre sin espacios e id asignado por el servidor',
                  f"{codigo}, nombre={otro.get('nombre') if isinstance(otro, dict) else otro}, id={otro.get('id') if isinstance(otro, dict) else '?'}",
                  codigo == 201 and isinstance(otro, dict) and otro.get('nombre') == f'Con espacios {sufijo}' and otro.get('id') != 999999)
        if isinstance(otro, dict) and 'id' in otro:
            llamar('DELETE', f"/api/productos/{otro['id']}/", token=access)

        codigo, datos = llamar('PUT', ruta, dict(valido, precio=15990, stock=9), token=access)
        registrar('C12', 'PUT válido reemplaza el producto', '200 con precio 15990 y stock 9',
                  f"{codigo} precio={datos.get('precio') if isinstance(datos, dict) else '?'} stock={datos.get('stock') if isinstance(datos, dict) else '?'}",
                  codigo == 200 and isinstance(datos, dict) and datos.get('precio') == 15990 and datos.get('stock') == 9)
        verificar_codigo('C13', 'PUT incompleto (solo nombre)', 400, llamar('PUT', ruta, {'nombre': 'Solo nombre'}, token=access)[0])
        codigo, datos = llamar('PUT', ruta, dict(valido, precio=-10), token=access)
        verificar_campos_error('C14', 'PUT con precio negativo', codigo, datos, ['precio'])

        codigo, datos = llamar('PATCH', ruta, {'stock': 25}, token=access)
        registrar('C15', 'PATCH cambia solo el stock', '200, stock 25 y precio 15990',
                  f"{codigo} stock={datos.get('stock') if isinstance(datos, dict) else '?'} precio={datos.get('precio') if isinstance(datos, dict) else '?'}",
                  codigo == 200 and isinstance(datos, dict) and datos.get('stock') == 25 and datos.get('precio') == 15990)
        codigo, datos = llamar('PATCH', ruta, {'stock': -1}, token=access)
        verificar_campos_error('C16', 'PATCH con stock negativo', codigo, datos, ['stock'])
        codigo, datos = llamar('PATCH', ruta, {'categoria': 'Categoría fantasma'}, token=access)
        verificar_campos_error('C17', 'PATCH con categoría inexistente', codigo, datos, ['categoria'])
        _, intacto = llamar('GET', ruta)
        registrar('C18', 'Los PATCH inválidos no modificaron el producto', 'stock 25',
                  f"stock {intacto.get('stock') if isinstance(intacto, dict) else '?'}", isinstance(intacto, dict) and intacto.get('stock') == 25)

        verificar_codigo('C19', 'PUT sobre un id inexistente', 404, llamar('PUT', '/api/productos/999999/', valido, token=access)[0])
        verificar_codigo('C20', 'PATCH sobre un id inexistente', 404, llamar('PATCH', '/api/productos/999999/', {'stock': 1}, token=access)[0])
        verificar_codigo('C21', 'DELETE sobre un id inexistente', 404, llamar('DELETE', '/api/productos/999999/', token=access)[0])
    finally:
        # ---------------- Eliminación y limpieza
        verificar_codigo('D1', 'DELETE del producto de prueba', 204, llamar('DELETE', ruta, token=access)[0])
    verificar_codigo('D2', 'GET del producto eliminado', 404, llamar('GET', ruta)[0])
    verificar_codigo('D3', 'DELETE repetido del mismo producto', 404, llamar('DELETE', ruta, token=access)[0])
    _, final = llamar('GET', '/api/productos/')
    registrar('D4', 'El catálogo queda igual que al empezar', f'{cantidad_inicial} productos',
              f'{len(final) if isinstance(final, list) else "?"} productos', isinstance(final, list) and len(final) == cantidad_inicial)


def tabla():
    lineas = ['| Caso | Qué se prueba | Esperado | Obtenido | Resultado |', '|---|---|---|---|---|']
    for caso, descripcion, esperado, obtenido, resultado in FILAS:
        celdas = [str(x).replace('|', '\\|').replace('\n', ' ') for x in (caso, descripcion, esperado, obtenido)]
        lineas.append(f"| {celdas[0]} | {celdas[1]} | {celdas[2]} | {celdas[3]} | {resultado} |")
    fallas = sum(1 for fila in FILAS if fila[4] == 'FALLA')
    lineas.append('')
    lineas.append(f'Resumen: {len(FILAS) - fallas} de {len(FILAS)} pruebas coinciden con lo esperado; {fallas} fallan.')
    return '\n'.join(lineas), fallas


def main():
    global URL
    parser = argparse.ArgumentParser(description='Colección de pruebas de la API del catálogo.')
    parser.add_argument('--url', default='http://127.0.0.1:8000')
    parser.add_argument('--usuario', required=True, help='cuenta con is_staff')
    parser.add_argument('--clave', required=True)
    parser.add_argument('--cliente', help='cuenta sin is_staff (opcional, prueba el 403)')
    parser.add_argument('--cliente-clave')
    parser.add_argument('--salida', help='archivo donde guardar la tabla en Markdown')
    args = parser.parse_args()
    URL = args.url.rstrip('/')
    try:
        correr(args.usuario, args.clave, args.cliente, args.cliente_clave)
    except urllib.error.URLError as error:
        print(f'No se pudo conectar con {URL}: {error}. ¿Está corriendo el servidor?', file=sys.stderr)
        return 2
    texto, fallas = tabla()
    print(texto)
    if args.salida:
        with open(args.salida, 'w', encoding='utf-8') as archivo:
            archivo.write(texto + '\n')
    return 1 if fallas else 0


if __name__ == '__main__':
    sys.exit(main())
