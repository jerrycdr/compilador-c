"""Punto de entrada: modo consola y lanzamiento de la interfaz gráfica."""
from __future__ import annotations

import argparse
import os
import sys
from typing import Optional

from .comun import NOMBRE_APP
from .pipeline import compilar, completar, preparar


def escribir_archivos(carpeta: str, archivos) -> None:
    os.makedirs(carpeta, exist_ok=True)
    for nombre, texto in archivos.items():
        with open(os.path.join(carpeta, nombre), 'w', encoding='utf-8', newline='\n') as f:
            f.write(texto)


def leer_texto(ruta: str) -> str:
    if ruta == '-':
        return sys.stdin.read()
    with open(ruta, encoding='utf-8', errors='replace') as f:
        return f.read()


def modo_consola(ruta: str, carpeta: str, ruta_entrada: Optional[str] = None) -> int:
    """Compila `ruta` y escribe los archivos en `carpeta`. Lo que lea scanf
    sale de `ruta_entrada` ('-' = la entrada estándar).

    Devuelve 0 si todo fue bien, 1 si hubo errores de compilación o de
    ejecución y 2 si no se pudo leer algún archivo.
    """
    try:
        fuente = leer_texto(ruta)
        entrada = leer_texto(ruta_entrada) if ruta_entrada else ''
    except OSError as ex:
        print(f"no se pudo leer '{ex.filename}': {ex.strerror}", file=sys.stderr)
        return 2
    r = compilar(fuente, entrada)
    for d in r.diagnosticos:
        print(f"{ruta}:{d.linea}:{d.columna}: {d.severidad} [{d.fase}] {d.mensaje}")
    escribir_archivos(carpeta, r.archivos)
    print(f"{r.errores} error(es), {r.avisos} aviso(s). {len(r.archivos)} archivos generados en '{carpeta}'.")
    if 'salida.txt' in r.archivos:
        print('--- salida del programa ---')
        print(r.archivos['salida.txt'])
    return 1 if r.errores or r.error_ejecucion else 0


def modo_ejecutar(ruta: str, carpeta: Optional[str] = None) -> int:
    """Compila `ruta` y la ejecuta en la terminal: la salida aparece conforme se
    produce y scanf lee lo que se teclea. Con `carpeta`, además guarda las fases.

    Devuelve los mismos códigos que `modo_consola` (y 130 si se corta con Ctrl+C).
    """
    try:
        fuente = leer_texto(ruta)
    except OSError as ex:
        print(f"no se pudo leer '{ex.filename}': {ex.strerror}", file=sys.stderr)
        return 2
    sys.stdout.reconfigure(errors='replace')
    r, vm = preparar(fuente, interactiva=True)
    for d in r.diagnosticos:
        print(f"{ruta}:{d.linea}:{d.columna}: {d.severidad} [{d.fase}] {d.mensaje}", file=sys.stderr, flush=True)
    if vm is not None:
        mostrados = 0
        try:
            while True:
                ejecucion = vm.avanzar(1 << 16)
                sys.stdout.write(''.join(vm.salida[mostrados:]))
                sys.stdout.flush()
                if ejecucion is not None:
                    break
                if vm.esperando_entrada:
                    linea = sys.stdin.readline()
                    if linea:
                        vm.escribir_entrada(linea.rstrip('\n'))
                    else:                            # Ctrl+Z (o fin de la tubería)
                        vm.cerrar_entrada()
                mostrados = len(vm.salida)           # el eco ya lo mostró la terminal
        except KeyboardInterrupt:
            ejecucion, codigo = vm.detener(), 130
        else:
            codigo = 1 if ejecucion.fallo else 0
        completar(r, ejecucion)
        print(ejecucion.texto[len(ejecucion.salida):])    # solo la línea final: [proceso terminado...]
    else:
        codigo = 1
        print(f"{r.errores} error(es), {r.avisos} aviso(s). No se ejecutó.", file=sys.stderr)
    if carpeta:
        escribir_archivos(carpeta, r.archivos)
    return codigo


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=f'{NOMBRE_APP}: compilador de un subconjunto de C con interfaz tkinter')
    ap.add_argument('archivo', nargs='?', help='archivo .c a cargar')
    ap.add_argument('-o', '--salida', help='carpeta de salida (activa el modo consola, sin GUI)')
    ap.add_argument('--cli', action='store_true', help='modo consola (usa carpeta "salida" si no se indica -o)')
    ap.add_argument('-e', '--entrada', metavar='ARCHIVO',
                    help="texto que leerá scanf ('-' para leerlo de la entrada estándar)")
    ap.add_argument('-r', '--run', action='store_true',
                    help='compila y ejecuta en la terminal (scanf lee del teclado)')
    ap.add_argument('--sin-bienvenida', action='store_true',
                    help='abre la interfaz sin la pantalla de bienvenida de los gatitos')
    a = ap.parse_args(argv)
    if a.run:
        if not a.archivo:
            ap.error('--run necesita un archivo .c')
        if a.entrada:
            ap.error('--run lee del teclado; para usar --entrada quita --run')
        sys.exit(modo_ejecutar(a.archivo, a.salida))
    if a.cli or a.salida or a.entrada:
        if not a.archivo:
            ap.error('el modo consola necesita un archivo .c')
        sys.exit(modo_consola(a.archivo, a.salida or 'salida', a.entrada))
    try:
        from .gui import iniciar
    except ImportError:
        sys.exit('tkinter no está instalado. En Linux: sudo apt install python3-tk  (o usa el modo consola con -o)')
    iniciar(a.archivo, bienvenida=not a.sin_bienvenida)
