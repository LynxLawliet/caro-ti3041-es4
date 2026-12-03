"""
Gráficos SVG generados en el servidor para los reportes.
Al ser SVG autocontenidos se pueden descargar como .svg o convertir a .png en el navegador.
"""
from decimal import Decimal
from html import escape

FUENTE = "Inter, Segoe UI, Arial, sans-serif"
COLOR_TEXTO = "#172024"
COLOR_SUAVE = "#687276"
COLOR_GRILLA = "#e3e7e5"
PALETA = [
    '#f9b313', '#20292d', '#2e8b57', '#c84a3a', '#3b7dd8', '#8a5a00', '#7a8a8f', '#9b59b6',
    '#17a2a2', '#e67e22', '#5d6d7e', '#c0392b', '#27ae60', '#2c3e8f', '#b7950b',
]


def _clp(valor):
    return "$" + f"{int(round(float(valor or 0))):,}".replace(",", ".")


def _abreviado(valor):
    valor = float(valor or 0)
    signo = "-" if valor < 0 else ""
    valor = abs(valor)
    if valor >= 1_000_000:
        return f"{signo}${valor / 1_000_000:.1f}M".replace(".", ",")
    if valor >= 1_000:
        return f"{signo}${valor / 1_000:.0f}K"
    return f"{signo}${valor:.0f}"


def _svg(ancho, alto, titulo, contenido):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ancho} {alto}" width="100%" '
        f'role="img" aria-label="{escape(titulo)}" font-family="{FUENTE}">'
        f'<title>{escape(titulo)}</title>'
        f'<rect width="{ancho}" height="{alto}" fill="#ffffff"/>{contenido}</svg>'
    )


def _escala(valores):
    """Devuelve un máximo "redondo" y 5 marcas (0 a tope) para el eje Y."""
    import math
    maximo = max([float(v) for v in valores] + [1])
    bruto = maximo / 4
    magnitud = 10 ** math.floor(math.log10(bruto))
    for multiplo in (1, 2, 2.5, 3, 4, 5, 6, 8, 10):
        paso = multiplo * magnitud
        if paso * 4 >= maximo:
            break
    return paso * 4, [paso * i for i in range(5)]


def barras_agrupadas(categorias, series, titulo):
    """
    categorias: lista de etiquetas del eje X.
    series: lista de (nombre, color, valores) con un valor por categoría.
    """
    ancho, alto = 900, 380
    izq, der, sup, inf = 70, 20, 50, 95
    area_w, area_h = ancho - izq - der, alto - sup - inf
    todos = [v for _, _, valores in series for v in valores]
    minimo = min([float(v) for v in todos] + [0])
    tope, marcas = _escala([abs(float(v)) for v in todos])
    rango = tope - min(minimo, 0)
    def y(valor):
        return sup + area_h * (tope - float(valor)) / rango

    partes = []
    for marca in marcas:
        partes.append(f'<line x1="{izq}" x2="{ancho - der}" y1="{y(marca):.1f}" y2="{y(marca):.1f}" stroke="{COLOR_GRILLA}"/>')
        partes.append(f'<text x="{izq - 8}" y="{y(marca) + 4:.1f}" font-size="11" fill="{COLOR_SUAVE}" text-anchor="end">{_abreviado(marca)}</text>')
    partes.append(f'<line x1="{izq}" x2="{ancho - der}" y1="{y(0):.1f}" y2="{y(0):.1f}" stroke="{COLOR_SUAVE}"/>')

    n = max(len(categorias), 1)
    grupo = area_w / n
    barra = min(28, grupo * 0.8 / max(len(series), 1))
    for i, etiqueta in enumerate(categorias):
        x0 = izq + i * grupo + (grupo - barra * len(series)) / 2
        for j, (nombre, color, valores) in enumerate(series):
            valor = float(valores[i] or 0)
            y1, y2 = sorted((y(valor), y(0)))
            partes.append(
                f'<rect x="{x0 + j * barra:.1f}" y="{y1:.1f}" width="{barra - 2:.1f}" height="{max(y2 - y1, 1):.1f}" '
                f'rx="3" fill="{color}"><title>{escape(etiqueta)} · {escape(nombre)}: {_clp(valor)}</title></rect>'
            )
        cx = izq + i * grupo + grupo / 2
        texto = escape(etiqueta if len(etiqueta) <= 18 else etiqueta[:17] + "…")
        partes.append(
            f'<text x="{cx:.1f}" y="{alto - inf + 16}" font-size="11" fill="{COLOR_TEXTO}" '
            f'text-anchor="end" transform="rotate(-30 {cx:.1f} {alto - inf + 16})">{texto}</text>'
        )
    lx = izq
    for nombre, color, _ in series:
        partes.append(f'<rect x="{lx}" y="16" width="12" height="12" rx="2" fill="{color}"/>')
        partes.append(f'<text x="{lx + 18}" y="26" font-size="12" fill="{COLOR_TEXTO}">{escape(nombre)}</text>')
        lx += 26 + 7.5 * len(nombre)
    return _svg(ancho, alto, titulo, "".join(partes))


def _arco(cx, cy, r_ext, r_int, inicio, fin):
    """Trazo SVG de un sector de anillo entre dos ángulos (radianes, 0 = arriba, sentido horario)."""
    import math
    if fin - inicio >= 2 * math.pi - 1e-6:
        fin = inicio + 2 * math.pi - 1e-4
    def punto(r, a):
        return cx + r * math.sin(a), cy - r * math.cos(a)
    grande = 1 if fin - inicio > math.pi else 0
    x1, y1 = punto(r_ext, inicio)
    x2, y2 = punto(r_ext, fin)
    x3, y3 = punto(r_int, fin)
    x4, y4 = punto(r_int, inicio)
    return (f"M{x1:.2f},{y1:.2f} A{r_ext},{r_ext} 0 {grande} 1 {x2:.2f},{y2:.2f} "
            f"L{x3:.2f},{y3:.2f} A{r_int},{r_int} 0 {grande} 0 {x4:.2f},{y4:.2f} Z")


def dona(items, titulo, centro=""):
    """items: lista de (etiqueta, valor). Dibuja la dona con su leyenda a la derecha."""
    import math
    ancho = 900
    alto = max(300, 40 + 26 * len(items))
    cx, cy, r_ext, r_int = 150, alto / 2, 133, 87
    total = sum(float(v or 0) for _, v in items) or 1
    partes = []
    angulo = 0.0
    for i, (etiqueta, valor) in enumerate(items):
        fraccion = float(valor or 0) / total
        fin = angulo + fraccion * 2 * math.pi
        color = PALETA[i % len(PALETA)]
        if fraccion > 0:
            partes.append(
                f'<path d="{_arco(cx, cy, r_ext, r_int, angulo, fin)}" fill="{color}" stroke="#ffffff" stroke-width="1.5">'
                f'<title>{escape(etiqueta)}: {_clp(valor)} ({fraccion * 100:.1f}%)</title></path>'
            )
        angulo = fin
        ly = 30 + i * 26
        partes.append(f'<rect x="320" y="{ly - 11}" width="13" height="13" rx="3" fill="{color}"/>')
        partes.append(f'<text x="342" y="{ly}" font-size="13" fill="{COLOR_TEXTO}">{escape(etiqueta)}</text>')
        partes.append(f'<text x="{ancho - 20}" y="{ly}" font-size="13" fill="{COLOR_TEXTO}" text-anchor="end" font-weight="700">{fraccion * 100:.1f}%  ·  {_clp(valor)}</text>')
    partes.append(f'<text x="{cx}" y="{cy - 2}" font-size="20" font-weight="800" fill="{COLOR_TEXTO}" text-anchor="middle">{escape(centro)}</text>')
    partes.append(f'<text x="{cx}" y="{cy + 18}" font-size="11" fill="{COLOR_SUAVE}" text-anchor="middle">total</text>')
    return _svg(ancho, alto, titulo, "".join(partes))


def cascada(pasos, titulo):
    """
    Gráfico de cascada para el estado de resultados.
    pasos: lista de (etiqueta, valor, tipo) con tipo en {'total', 'resta'}.
    """
    ancho, alto = 900, 360
    izq, der, sup, inf = 70, 20, 30, 60
    area_w, area_h = ancho - izq - der, alto - sup - inf
    tope, marcas = _escala([abs(float(v)) for _, v, _ in pasos])
    minimo = min([0.0] + [float(v) for _, v, t in pasos if t == 'total'])
    rango = tope - minimo
    def y(valor):
        return sup + area_h * (tope - float(valor)) / rango

    partes = []
    for marca in marcas:
        partes.append(f'<line x1="{izq}" x2="{ancho - der}" y1="{y(marca):.1f}" y2="{y(marca):.1f}" stroke="{COLOR_GRILLA}"/>')
        partes.append(f'<text x="{izq - 8}" y="{y(marca) + 4:.1f}" font-size="11" fill="{COLOR_SUAVE}" text-anchor="end">{_abreviado(marca)}</text>')
    paso_w = area_w / max(len(pasos), 1)
    barra = paso_w * 0.55
    nivel = 0.0
    for i, (etiqueta, valor, tipo) in enumerate(pasos):
        valor = float(valor or 0)
        if tipo == 'total':
            arriba, abajo, color, nivel = max(valor, 0), min(valor, 0), ('#2e8b57' if valor >= 0 else '#c84a3a'), valor
            if i == 0:
                color = '#20292d'
        else:
            arriba, abajo, color = nivel, nivel - valor, '#c84a3a'
            nivel -= valor
        x = izq + i * paso_w + (paso_w - barra) / 2
        y1, y2 = sorted((y(arriba), y(abajo)))
        partes.append(f'<rect x="{x:.1f}" y="{y1:.1f}" width="{barra:.1f}" height="{max(y2 - y1, 1):.1f}" rx="3" fill="{color}"><title>{escape(etiqueta)}: {_clp(valor)}</title></rect>')
        texto = (_clp(valor) if tipo == 'total' else "−" + _clp(valor))
        partes.append(f'<text x="{x + barra / 2:.1f}" y="{y1 - 6:.1f}" font-size="11" font-weight="700" fill="{COLOR_TEXTO}" text-anchor="middle">{texto}</text>')
        partes.append(f'<text x="{x + barra / 2:.1f}" y="{alto - inf + 20}" font-size="12" fill="{COLOR_TEXTO}" text-anchor="middle">{escape(etiqueta)}</text>')
    partes.append(f'<line x1="{izq}" x2="{ancho - der}" y1="{y(0):.1f}" y2="{y(0):.1f}" stroke="{COLOR_SUAVE}"/>')
    return _svg(ancho, alto, titulo, "".join(partes))
