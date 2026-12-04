"""Motor de los programas exportados: lo que va dentro de cada `.exe` hijo.

exportar_exe.py copia este motor (ya empaquetado) y le pega al final:

    datos (JSON)  +  longitud de los datos (8 bytes, little-endian)  +  MARCA

Al arrancar, el motor lee su propio archivo, recupera el programa y lo ejecuta en
la máquina virtual. No necesita el compilador, ni Python instalado.
"""
from __future__ import annotations

import base64
import json
import sys

from compilador.ensamblador import Ensamblado
from compilador.maquina import MaquinaVirtual

MARCA = b'KING3EXE'
LARGO = 8                       # bytes que ocupa la longitud de los datos


def empaquetar(programa: Ensamblado) -> bytes:
    """El bloque que se pega al final del motor."""
    datos = json.dumps({'codigo': base64.b64encode(programa.codigo).decode('ascii'),
                        'cadenas': programa.cadenas,
                        'n_globales': programa.n_globales}).encode('utf-8')
    return datos + len(datos).to_bytes(LARGO, 'little') + MARCA


def desempaquetar(archivo: bytes) -> Ensamblado:
    """Recupera el programa pegado al final de `archivo`. ValueError si no está o está dañado."""
    cola = LARGO + len(MARCA)
    if len(archivo) < cola or not archivo.endswith(MARCA):
        raise ValueError('este ejecutable no trae ningún programa')
    n = int.from_bytes(archivo[-cola:-len(MARCA)], 'little')
    if n > len(archivo) - cola:
        raise ValueError('el programa guardado está incompleto')
    try:
        d = json.loads(archivo[-cola - n:-cola].decode('utf-8'))
        return Ensamblado('', '', base64.b64decode(d['codigo']), d['cadenas'], d['n_globales'])
    except (KeyError, TypeError, UnicodeDecodeError) as ex:
        raise ValueError('el programa guardado está dañado') from ex


def correr(programa: Ensamblado) -> int:
    """Ejecuta en la terminal: scanf lee lo que se teclea. Devuelve 0, 1 (error) o 130 (Ctrl+C)."""
    vm = MaquinaVirtual(programa, interactiva=True)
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
        return 130
    if ejecucion.fallo:
        print(ejecucion.texto[len(ejecucion.salida):])
        return 1
    return 0


def ventana_propia() -> bool:
    """True si el .exe se abrió con doble clic: la ventana se cerraría al terminar."""
    if sys.platform != 'win32' or not sys.stdin.isatty():
        return False
    import ctypes
    procesos = (ctypes.c_uint * 4)()
    # un .exe de un solo archivo son dos procesos; desde una terminal hay al menos tres
    return ctypes.windll.kernel32.GetConsoleProcessList(procesos, 4) <= 2


def main() -> int:
    sys.stdout.reconfigure(errors='replace')
    try:
        with open(sys.executable, 'rb') as f:
            programa = desempaquetar(f.read())
    except (OSError, ValueError) as ex:
        print(f'no se pudo cargar el programa: {ex}', file=sys.stderr)
        codigo = 2
    else:
        codigo = correr(programa)
    if ventana_propia():
        try:
            input('\nPresiona Enter para salir...')
        except (EOFError, KeyboardInterrupt):
            pass
    return codigo


if __name__ == '__main__':
    sys.exit(main())
