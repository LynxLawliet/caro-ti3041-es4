/*
 * Reportes: elegir secciones para imprimir/descargar y descargar gráficos SVG.
 * Cada sección exportable lleva data-seccion="Nombre visible" en la plantilla.
 */
(function () {
    'use strict';

    function descargarUrl(url, nombre) {
        var a = document.createElement('a');
        a.href = url;
        a.download = nombre;
        // Evita que este clic sintético cierre el panel (lo tomaría como "clic afuera")
        a.addEventListener('click', function (e) { e.stopPropagation(); });
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(function () { URL.revokeObjectURL(url); }, 1500);
    }

    function slug(texto) {
        return texto.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '')
            .replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '');
    }

    /* ---- Gráficos SVG: SVG tal cual o PNG vía canvas (2x) ---- */
    function svgABlob(svg) {
        var texto = new XMLSerializer().serializeToString(svg);
        return new Blob([texto], {type: 'image/svg+xml;charset=utf-8'});
    }

    function svgAPng(svg, nombre) {
        return new Promise(function (resolver) {
            var url = URL.createObjectURL(svgABlob(svg));
            var caja = svg.viewBox.baseVal;
            var img = new Image();
            img.onload = function () {
                var canvas = document.createElement('canvas');
                canvas.width = caja.width * 2;
                canvas.height = caja.height * 2;
                var ctx = canvas.getContext('2d');
                ctx.fillStyle = '#ffffff';
                ctx.fillRect(0, 0, canvas.width, canvas.height);
                ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
                URL.revokeObjectURL(url);
                canvas.toBlob(function (png) {
                    descargarUrl(URL.createObjectURL(png), nombre + '.png');
                    resolver();
                }, 'image/png');
            };
            img.src = url;
        });
    }

    document.querySelectorAll('[data-descargar]').forEach(function (boton) {
        boton.addEventListener('click', function () {
            var svg = boton.closest('.grafico-svg').querySelector('svg');
            if (boton.dataset.descargar === 'svg') {
                descargarUrl(URL.createObjectURL(svgABlob(svg)), boton.dataset.nombre + '.svg');
            } else {
                svgAPng(svg, boton.dataset.nombre);
            }
        });
    });

    /* ---- Tablas a CSV (separador ; y BOM para Excel en español) ---- */
    function valorCelda(celda) {
        // En encabezados se usa textContent para no heredar el text-transform: uppercase del CSS
        var texto = celda.tagName === 'TH'
            ? celda.textContent.replace(/\s+/g, ' ').trim()
            : celda.innerText.replace(/\s*\n+\s*/g, ' | ').trim();
        // "$1.234.567" -> 1234567 ; "35,0%" se deja igual
        if (/^-?\$?\d{1,3}(\.\d{3})*$/.test(texto) || /^-?\$\d+$/.test(texto)) {
            texto = texto.replace(/[$.]/g, '');
        }
        return /[;"\n]/.test(texto) ? '"' + texto.replace(/"/g, '""') + '"' : texto;
    }

    function tablaACsv(tabla) {
        return Array.prototype.map.call(tabla.rows, function (fila) {
            return Array.prototype.map.call(fila.cells, valorCelda).join(';');
        }).join('\r\n');
    }

    /* ---- Panel de selección ---- */
    document.querySelectorAll('[data-panel-exportar]').forEach(function (panel) {
        var lista = panel.querySelector('[data-lista-secciones]');
        var todo = panel.querySelector('[data-seleccionar-todo]');
        var estado = panel.querySelector('[data-estado]');
        var secciones = Array.prototype.slice.call(document.querySelectorAll('[data-seccion]'));
        var archivo = panel.dataset.nombreArchivo || 'reporte';

        secciones.forEach(function (seccion, i) {
            var etiqueta = document.createElement('label');
            etiqueta.className = 'panel-exportar__opcion';
            var casilla = document.createElement('input');
            casilla.type = 'checkbox';
            casilla.checked = true;
            casilla.dataset.indice = i;
            etiqueta.appendChild(casilla);
            etiqueta.appendChild(document.createTextNode(' ' + seccion.dataset.seccion));
            lista.appendChild(etiqueta);
        });

        var casillas = lista.querySelectorAll('input');
        function elegidas() {
            return secciones.filter(function (_, i) { return casillas[i].checked; });
        }
        function avisar(mensaje) { estado.textContent = mensaje; }

        todo.addEventListener('change', function () {
            casillas.forEach(function (c) { c.checked = todo.checked; });
        });
        lista.addEventListener('change', function () {
            var marcadas = elegidas().length;
            todo.checked = marcadas === secciones.length;
            todo.indeterminate = marcadas > 0 && marcadas < secciones.length;
        });

        panel.querySelector('[data-accion="imprimir"]').addEventListener('click', function () {
            var seleccion = elegidas();
            if (!seleccion.length) { avisar('Marca al menos una parte.'); return; }
            avisar('');
            secciones.forEach(function (s) { s.classList.toggle('no-imprimir', seleccion.indexOf(s) === -1); });
            panel.removeAttribute('open');
            window.print();
        });
        window.addEventListener('afterprint', function () {
            secciones.forEach(function (s) { s.classList.remove('no-imprimir'); });
        });

        panel.querySelector('[data-accion="csv"]').addEventListener('click', function () {
            var bloques = [];
            elegidas().forEach(function (s) {
                s.querySelectorAll('table').forEach(function (tabla) {
                    var titulo = s.dataset.seccion.replace(/^Tabla: /, '');
                    bloques.push(titulo.charAt(0).toUpperCase() + titulo.slice(1) + '\r\n' + tablaACsv(tabla));
                });
            });
            if (!bloques.length) { avisar('Las partes elegidas no tienen tablas.'); return; }
            var blob = new Blob(['﻿' + bloques.join('\r\n\r\n')], {type: 'text/csv;charset=utf-8'});
            descargarUrl(URL.createObjectURL(blob), archivo + '.csv');
            avisar(bloques.length + ' tabla(s) descargada(s).');
        });

        panel.querySelector('[data-accion="png"]').addEventListener('click', function () {
            var graficos = [];
            var sinSvg = 0;
            elegidas().forEach(function (s) {
                var svg = s.querySelector('.grafico-svg svg, svg[role="img"]');
                if (svg) { graficos.push({svg: svg, nombre: archivo + '_' + slug(s.dataset.seccion.replace(/^Gráfico: /, ''))}); }
                else if (/^Gráfico/.test(s.dataset.seccion)) { sinSvg++; }
            });
            if (!graficos.length) {
                avisar(sinSvg ? 'Estos gráficos se guardan con «Imprimir / PDF».' : 'Las partes elegidas no tienen gráficos.');
                return;
            }
            graficos.reduce(function (p, g) {
                return p.then(function () { return svgAPng(g.svg, g.nombre); });
            }, Promise.resolve()).then(function () {
                avisar(graficos.length + ' gráfico(s) descargado(s).' + (sinSvg ? ' Otros se guardan con «Imprimir / PDF».' : ''));
            });
        });
    });

    /* Cerrar el panel al hacer clic fuera */
    document.addEventListener('click', function (e) {
        document.querySelectorAll('[data-panel-exportar][open]').forEach(function (panel) {
            if (!panel.contains(e.target)) panel.removeAttribute('open');
        });
    });
})();
