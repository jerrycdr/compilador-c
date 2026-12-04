"""Exporta un programa en C a un `.exe` independiente.

    python exportar_exe.py ejemplos/calcheiran.c                  # crea calcheiran.exe
    python exportar_exe.py ejemplos/calcheiran.c -o ruta/calc.exe

El `.exe` lleva dentro la máquina virtual y los bytes del programa: corre sin el
compilador y sin Python. Solo la primera vez hace falta PyInstaller, para
construir el motor (`dist/king3-motor.exe`). Si cambias la máquina virtual o
motor.py, borra ese archivo para que se vuelva a construir.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from typing import Optional

import motor
from compilador.pipeline import preparar

RAIZ = os.path.dirname(os.path.abspath(__file__))
MOTOR = os.path.join(RAIZ, 'dist', 'king3-motor.exe')


def construir_motor() -> None:
    print('Construyendo el motor (solo la primera vez)...', flush=True)
    obra = os.path.join(RAIZ, 'build')
    orden = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--onefile', '--console',
             '--log-level', 'WARN', '--exclude-module', 'tkinter', '--name', 'king3-motor',
             '--paths', RAIZ, '--distpath', os.path.dirname(MOTOR), '--workpath', obra,
             '--specpath', obra, os.path.join(RAIZ, 'motor.py')]
    if subprocess.run(orden).returncode != 0 or not os.path.isfile(MOTOR):
        raise RuntimeError('no se pudo construir el motor. ¿Está instalado PyInstaller? '
                           '(python -m pip install pyinstaller)')


def exportar(ruta_c: str, destino: str, ruta_motor: str = MOTOR) -> bool:
    """Compila `ruta_c` y crea `destino`. Devuelve False (sin crear nada) si hay errores."""
    with open(ruta_c, encoding='utf-8', errors='replace') as f:
        fuente = f.read()
    resultado, vm = preparar(fuente)
    for d in resultado.diagnosticos:
        print(f'{ruta_c}:{d.linea}:{d.columna}: {d.severidad} [{d.fase}] {d.mensaje}', file=sys.stderr)
    if vm is None:
        return False
    escribir_exe(vm.programa, destino, ruta_motor)
    return True


def escribir_exe(programa, destino: str, ruta_motor: str = MOTOR) -> None:
    """Crea `destino` pegando el programa ya compilado al motor."""
    if not os.path.isfile(ruta_motor):
        construir_motor()
        ruta_motor = MOTOR
    with open(ruta_motor, 'rb') as f:
        base = f.read()
    os.makedirs(os.path.dirname(os.path.abspath(destino)), exist_ok=True)
    with open(destino, 'wb') as f:
        f.write(base + motor.empaquetar(programa))


def abrir_en_consola(ruta_exe: str) -> None:
    """Manda a llamar al .exe en una ventana de consola nueva (Windows)."""
    # un .exe de PyInstaller que lanza otro debe pedirle que arranque desde cero
    entorno = {**os.environ, 'PYINSTALLER_RESET_ENVIRONMENT': '1'}
    subprocess.Popen([os.path.abspath(ruta_exe)], env=entorno,
                     cwd=os.path.dirname(os.path.abspath(ruta_exe)),
                     creationflags=getattr(subprocess, 'CREATE_NEW_CONSOLE', 0))


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description='Exporta un programa .c a un .exe independiente')
    ap.add_argument('archivo', help='programa .c')
    ap.add_argument('-o', '--salida', help='nombre del .exe (por defecto, el del .c)')
    a = ap.parse_args(argv)
    destino = a.salida or os.path.splitext(os.path.basename(a.archivo))[0] + '.exe'
    if not destino.lower().endswith('.exe'):
        destino += '.exe'
    try:
        if not exportar(a.archivo, destino):
            print('Hay errores: no se creó el .exe.', file=sys.stderr)
            return 1
    except (OSError, RuntimeError) as ex:
        print(f'no se pudo exportar: {ex}', file=sys.stderr)
        return 2
    print(f'Listo: {os.path.abspath(destino)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
