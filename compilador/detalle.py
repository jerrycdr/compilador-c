"""Explicación completa de un diagnóstico: lo que se ve al pulsar «ver más».

Todo es texto puro (sin tkinter), para poder probarlo y reutilizarlo:

  resumen()       el mensaje acortado que se muestra al final de la línea
  fragmento()     las líneas del código con la marca ^~~~ debajo, como gcc o clang
  explicacion()   qué revisa la fase que encontró el problema
  pista()         un consejo concreto según el mensaje, si lo hay
"""
from __future__ import annotations

import re
from typing import List, Optional, Tuple

from .comun import Diagnostico

LARGO_RESUMEN = 60

EXPLICACION_FASE = {
    'léxico': 'El análisis léxico lee el programa carácter por carácter y lo parte en tokens: palabras '
              'reservadas, nombres, números, cadenas y operadores. Este problema quiere decir que encontró '
              'un trozo de texto que no forma ningún token válido de C.',
    'sintáctico': 'El análisis sintáctico revisa que los tokens estén en un orden que tenga forma de programa '
                  'en C: que cada instrucción termine en punto y coma, que los paréntesis y las llaves se '
                  'cierren, que una declaración tenga su tipo… Como lee de izquierda a derecha, a veces '
                  'descubre que algo falta cuando ya está en el token siguiente.',
    'semántico': 'El análisis semántico comprueba que el programa tenga sentido aunque esté bien escrito: que '
                 'las variables y funciones estén declaradas, que no se repitan nombres en el mismo ámbito, '
                 'que las llamadas reciban los argumentos correctos y que los tipos encajen.',
    'código': 'La generación de código traduce el programa a instrucciones de la máquina virtual. El programa '
              'es correcto, pero no cabe en los límites del formato de código máquina.',
}

# (expresión regular sobre el mensaje, consejo). Gana la primera que coincide.
PISTAS: Tuple[Tuple[str, str], ...] = (
    (r"se esperaba ';'",
     "Revisa que la instrucción anterior termine en ';'. El compilador nota la falta al leer el token "
     "siguiente, por eso a veces señala el principio de la línea de abajo."),
    (r"se esperaba '\)'", "Cuenta los paréntesis: cada '(' necesita su ')'."),
    (r"se esperaba '\]'", "Cierra el índice del arreglo con ']'."),
    (r"falta '}'|se esperaba '}'",
     "Cada '{' necesita su '}'. Mira la sangría: el bloque que quedó abierto suele ser el último que empezaste."),
    (r'se esperaba un identificador', 'Aquí va un nombre (de variable o función) que empiece con letra o _.'),
    (r'se esperaba un tipo|tipo del parámetro', 'Las declaraciones empiezan con un tipo: int, char o void.'),
    (r'expresión inesperada', 'Puede sobrar un operador, faltar un operando o haber un paréntesis de más.'),
    (r'lado izquierdo de la asignación', 'Solo se puede asignar a una variable (x = 5) o a un elemento (a[i] = 5).'),
    (r'comentario /\* sin cerrar', "Cierra el comentario con '*/'."),
    (r'cadena sin cerrar', 'Cierra la cadena con comillas dobles en la misma línea. Para un salto de línea usa \\n.'),
    (r'número mal formado', 'Un número entero solo lleva dígitos; un nombre no puede empezar con un dígito.'),
    (r'carácter no válido',
     'Ese símbolo no es parte del subconjunto de C que entiende el compilador. Si iba dentro de un texto, '
     'ponlo entre comillas.'),
    (r'no declarada',
     'Declárala antes de usarla (int x;) o revisa que el nombre esté escrito igual: C distingue mayúsculas '
     'de minúsculas.'),
    (r'redeclaración|ya está declarado|ya definida', 'Ese nombre ya se usó en este ámbito: cámbiale el nombre a uno de los dos.'),
    (r"no se encontró la función 'main'", 'Todo programa necesita una función int main() { ... } por donde empezar.'),
    (r'sin haberse inicializado', "Dale un valor antes de leerla (int x = 0;): si no, su contenido es basura."),
    (r'puede terminar sin devolver', 'Agrega un return al final de la función para todos los caminos.'),
    (r'fuera del arreglo', 'Los índices van de 0 a tamaño − 1.'),
    (r'división entre cero', 'Dividir entre cero no está definido en C.'),
    (r'espera \d+ argumento', 'Compara la llamada con la definición de la función.'),
    (r'el formato pide', 'Cada %d o %c del formato necesita un valor después de la coma.'),
    (r'argumentos de scanf deben ser direcciones|leer en el arreglo', 'scanf necesita saber dónde guardar: usa &x o &a[i].'),
    (r'solo puede usarse dentro de un bucle', 'break y continue solo tienen sentido dentro de un while o un for.'),
    (r'void no puede devolver', 'Una función void termina con return; sin valor.'),
    (r'se esperaba un valor en return', 'Esta función devuelve un valor: escribe return algo;'),
)


def resumen(mensaje: str, largo: int = LARGO_RESUMEN) -> str:
    """El mensaje, acortado con … si no cabe en `largo` caracteres."""
    return mensaje if len(mensaje) <= largo else mensaje[:largo - 1].rstrip() + '…'


def pista(d: Diagnostico) -> Optional[str]:
    for patron, consejo in PISTAS:
        if re.search(patron, d.mensaje):
            return consejo
    return None


def nombre_fase(d: Diagnostico) -> str:
    """Cómo se nombra la fase en un título: «Error sintáctico», «Error de código»..."""
    return 'de código' if d.fase == 'código' else d.fase


def titulo_explicacion(d: Diagnostico) -> str:
    return 'Qué revisa la generación de código' if d.fase == 'código' else f'Qué revisa el análisis {d.fase}'


def explicacion(d: Diagnostico) -> str:
    return EXPLICACION_FASE.get(d.fase, '')


def fragmento(fuente: str, d: Diagnostico, contexto: int = 1) -> List[Tuple[str, str]]:
    """Las líneas alrededor del problema y la marca debajo, como gcc:

         3 |   int x = 5 @ 2;
           |             ^

    Devuelve pares (texto, tipo) con tipo 'codigo', 'actual' (la línea del problema)
    o 'marca' (la de ^~~~), para que la interfaz pueda darles color.
    """
    lineas = fuente.split('\n')
    n = max(1, min(d.linea, len(lineas)))
    ancho = len(str(min(len(lineas), n + contexto)))
    salida = []
    for i in range(max(1, n - contexto), min(len(lineas), n + contexto) + 1):
        texto = lineas[i - 1].replace('\t', '    ')
        salida.append((f' {str(i).rjust(ancho)} | {texto}', 'actual' if i == n else 'codigo'))
        if i == n:
            original = lineas[i - 1]
            col = max(0, min(d.columna - 1, len(original)))
            sangria = original[:col].replace('\t', '    ')
            largo = max(1, min(d.longitud, len(original) - col) if col < len(original) else 1)
            salida.append((f' {" " * ancho} | {" " * len(sangria)}^{"~" * (largo - 1)}', 'marca'))
    return salida


def texto_completo(fuente: str, d: Diagnostico) -> str:
    """Todo el detalle como texto (para copiarlo al portapapeles)."""
    tipo = 'Error' if d.es_error else 'Aviso'
    partes = [f'{tipo} {nombre_fase(d)} en la línea {d.linea}, columna {d.columna}', d.mensaje, '',
              '\n'.join(t for t, _ in fragmento(fuente, d))]
    if pista(d):
        partes += ['', 'Cómo arreglarlo: ' + pista(d)]
    if explicacion(d):
        partes += ['', titulo_explicacion(d) + ': ' + explicacion(d)]
    return '\n'.join(partes)
