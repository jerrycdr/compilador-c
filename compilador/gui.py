"""Interfaz gráfica (tkinter): editor, consola interactiva (como la de Dev C++),
problemas y una pestaña por cada fase del compilador.

El programa se ejecuta por tandas, intercaladas con los eventos de la ventana,
para que la interfaz nunca se congele aunque el programa tenga un bucle infinito.
"""
from __future__ import annotations

import glob
import os
import re
import sys
import time
import tkinter as tk
from bisect import bisect_right
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont
from typing import List, Optional, Tuple

from . import gatitos
from .anotaciones import Anotaciones, VentanaDetalle
from .comun import NOMBRE_APP, PALABRAS_RESERVADAS
from .ensamblador import OPCODES
from .pipeline import ARCHIVOS, Resultado, completar, preparar

CARPETA_EJEMPLOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'ejemplos')
PROGRAMA_NUEVO = '#include <stdio.h>\n\nint main() {\n  printf("hola\\n");\n  return 0;\n}\n'
ESPERA_RECOMPILAR_MS = 600
PASOS_POR_TANDA = 40_000        # instrucciones de la VM entre respiro y respiro de la ventana (~15 ms)
TAMANOS_LETRA = (8, 9, 10, 11, 12, 14, 16, 18, 20, 24, 28)

# ------------------------------------------------------------------ colores
COLOR_ERROR = '#c62828'
COLOR_AVISO = '#a15c00'
COLOR_OK = '#1b7f3b'
COLOR_TENUE = '#6b7280'
COLORES = {'k': '#a626a4', 's': '#3a8a2e', 'n': '#b45309', 'c': '#8a8f98', 'f': '#2a5bd7', 'l': '#7c3aed',
           't': '#0e7490', 'p': '#7c3aed'}
CONSOLA_FONDO, CONSOLA_TEXTO = '#1e1f22', '#e6e6e6'

# Tema rosa "cristal": fondos casi blancos con un toque rosado y botones pastel
# con un brillo claro arriba y un borde más intenso, para combinar con los gatitos.
ROSA_FONDO = '#fff5f8'          # ventana y paneles
ROSA_BARRA = '#fde8ef'          # barra de herramientas, encabezados, pestañas
ROSA_BOTON = '#fbd3e0'
ROSA_BOTON_HOVER = '#fde4ec'    # al pasar el ratón: más claro, como si brillara
ROSA_BOTON_PULSADO = '#f7bcd0'
ROSA_BRILLO = '#fff3f7'         # reflejo de arriba e izquierda del botón
ROSA_SOMBRA = '#f3b3c8'         # sombra de abajo y derecha del botón
ROSA_BORDE = '#ec9ab5'
ROSA_FUERTE = '#f59abb'         # botón Ejecutar
ROSA_FUERTE_HOVER = '#f8b2cb'
ROSA_FUERTE_PULSADO = '#ee86ab'
CORAL_DETENER = '#f4a3a3'       # botón Detener (mientras el programa corre)
CORAL_DETENER_HOVER = '#f7baba'
CORAL_DETENER_PULSADO = '#ec8a8a'
TEXTO_EJECUTAR, TEXTO_DETENER = '▶ Ejecutar (F5)', '■ Detener (Shift+F5)'
ROSA_SELECCION = '#f9cfe0'
ROSA_TEXTO = '#5a2a3c'          # ciruela oscuro: se lee bien sobre el rosa

# ------------------------------------------------------------- resaltado
_PALABRAS = '|'.join(PALABRAS_RESERVADAS)
_INSTRUCCIONES_TAC = 'ifFalse|if|goto|param|call|return|printf|scanf|alloc|global'

RX_C = re.compile(r'(?P<c>//.*|/\*[\s\S]*?\*/)|(?P<s>"(?:\\.|[^"\\\n])*"?|\'(?:\\.|[^\'\\\n])\')|'
                  r'(?P<p>^[ \t]*#.*)|'
                  rf'(?P<k>\b(?:{_PALABRAS})\b)|(?P<n>\b\d+\b)|'
                  r'(?P<f>\b[A-Za-z_]\w*(?=\s*\())', re.M)
RX_TAC = re.compile(r'(?P<c>;.*|^[ \t]*[0-9A-F]{4}(?=  ))|(?P<s>"(?:[^"\\]|\\.)*")|'
                    r'(?P<l>^[ \t]*[\w.$]+:|^func\b.*)|'
                    rf'(?P<k>\b(?:{_INSTRUCCIONES_TAC}|{"|".join(OPCODES)})\b|\(char\))|'
                    r'(?P<n>-?\b\d+\b)|(?P<t>\$t\d+)', re.M)
RX_JSON = re.compile(r'(?P<f>"(?:\\.|[^"\\])*"(?=\s*:))|(?P<s>"(?:\\.|[^"\\])*")|(?P<n>-?\b\d+\b)|'
                     r'(?P<k>\b(?:true|false|null)\b)')
RX_HEX = re.compile(r'(?P<c>^;.*)|(?P<l>^[0-9A-F]{4}:)|(?P<s>\|.*\|$)', re.M)
RESALTADO = {'c': RX_C, 'tac': RX_TAC, 'json': RX_JSON, 'hex': RX_HEX}

# Pestañas de las fases: (archivo, título). La de ejecución va aparte.
PESTANAS = (('tokens.lex', '1 · Tokens'), ('ast.json', '2 · Árbol'), ('simbolos.sym', '3 · Símbolos'),
            ('programa.tac', '4 · Intermedio'), ('programa.opt.tac', '5 · Optimizado'),
            ('programa.asm', '6 · Ensamblador'), ('programa.bin', '7 · Binario'), ('errores.log', 'Registro'))
EXPLICACION = {
    'tokens.lex': 'El análisis léxico parte el texto en tokens: palabras reservadas, nombres, números y '
                  'operadores. Cada uno con su línea:columna.',
    'ast.json': 'El análisis sintáctico organiza los tokens en un árbol que representa la estructura del '
                'programa (sin paréntesis ni punto y coma).',
    'simbolos.sym': 'El análisis semántico registra cada variable con su ámbito, tipo y clase, y comprueba que '
                    'todo tenga sentido.',
    'programa.tac': 'Código de tres direcciones: cada instrucción hace una sola operación. Los temporales son '
                    '$t1, $t2... y las etiquetas .L1, .L2...',
    'programa.opt.tac': 'El mismo código optimizado: constantes precalculadas (2*3 → 6), operaciones inútiles '
                        'eliminadas (x+0 → x) y copias de más quitadas.',
    'programa.asm': 'Instrucciones para la máquina de pila: cada una toma sus operandos de la pila y deja ahí '
                    'el resultado. La columna izquierda es la dirección.',
    'programa.bin': 'El código máquina final, byte por byte, en hexadecimal. Esto es lo que ejecuta la máquina '
                    'virtual.',
    'errores.log': 'Todos los diagnósticos de todas las fases, como texto.',
}
LENGUAJE = {a.nombre: a.lenguaje for a in ARCHIVOS}


def resaltar(widget: tk.Text, texto: str, rx) -> None:
    inicios = [0] + [m.end() for m in re.finditer('\n', texto)]

    def indice(offset: int) -> str:
        linea = bisect_right(inicios, offset)
        return f'{linea}.{offset - inicios[linea - 1]}'

    for m in rx.finditer(texto):
        if m.lastgroup and m.end() > m.start():
            widget.tag_add(m.lastgroup, indice(m.start()), indice(m.end()))


def leer(ruta: str) -> str:
    with open(ruta, encoding='utf-8', errors='replace') as f:
        return f.read()


def cargar_ejemplos() -> List[Tuple[str, str]]:
    """(nombre, código) de cada programa de la carpeta ejemplos/. Sus archivos
    .entrada son para el modo consola y las pruebas: en la interfaz, los datos
    se escriben en la consola mientras el programa corre."""
    return [(os.path.basename(ruta), leer(ruta))
            for ruta in sorted(glob.glob(os.path.join(CARPETA_EJEMPLOS, '*.c')))]


class Corrida:
    """Un programa en marcha: su máquina virtual, su propio resultado (así editar el
    código no lo mezcla con la compilación nueva) y cuántos trozos de su salida ya
    se mostraron en la consola."""

    def __init__(self, numero: int, vm, resultado: Resultado, inicio: float):
        self.numero, self.vm, self.resultado, self.inicio = numero, vm, resultado, inicio
        self.mostrados = 0


def texto_de_solo_lectura(padre, fuente, **opciones) -> tk.Text:
    """Un Text de solo lectura con barras de desplazamiento, empaquetado en `padre`."""
    marco = ttk.Frame(padre)
    marco.pack(fill='both', expand=True)
    texto = tk.Text(marco, wrap='none', font=fuente, padx=8, pady=6, state='disabled', borderwidth=0,
                    highlightthickness=0, **opciones)
    vs = ttk.Scrollbar(marco, orient='vertical', command=texto.yview)
    hs = ttk.Scrollbar(marco, orient='horizontal', command=texto.xview)
    texto.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)
    hs.pack(side='bottom', fill='x')
    vs.pack(side='right', fill='y')
    texto.pack(side='left', fill='both', expand=True)
    for tag, color in COLORES.items():
        texto.tag_configure(tag, foreground=color)
    return texto


def poner_texto(widget: tk.Text, texto: str, lenguaje: str = '') -> None:
    widget.configure(state='normal')
    widget.delete('1.0', 'end')
    widget.insert('1.0', texto)
    if lenguaje in RESALTADO:
        resaltar(widget, texto, RESALTADO[lenguaje])
    widget.configure(state='disabled')


# ===================================================================== app
class App:
    def __init__(self, root: tk.Tk, archivo: Optional[str] = None):
        self.root = root
        self.resultado: Optional[Resultado] = None
        self.ruta: Optional[str] = None
        self.modificado = False
        self.pendiente = None                   # recompilación programada (after)
        self.trabajo = 0                        # número de la última ejecución pedida
        self.corrida: Optional[Corrida] = None  # el programa que está corriendo en la consola
        self.consola_usada = False              # la consola ya muestra una ejecución (no la ayuda)
        self.ejemplos = cargar_ejemplos()
        self.fuente_compilada = ''               # el código de la última compilación (para el detalle)

        self.fuente = tkfont.nametofont('TkFixedFont').copy()
        self.fuente.configure(size=11)
        self.fuente_tenue = tkfont.nametofont('TkDefaultFont').copy()
        self.fuente_negrita = tkfont.nametofont('TkDefaultFont').copy()
        self.fuente_negrita.configure(weight='bold')

        root.title(NOMBRE_APP)
        pantalla_ancho, pantalla_alto = root.winfo_screenwidth(), root.winfo_screenheight()
        self.ancho = min(1500, int(pantalla_ancho * 0.9))
        root.geometry(f'{self.ancho}x{min(950, int(pantalla_alto * 0.85))}')
        root.minsize(900, 560)
        self._estilos()
        self._barra_herramientas()
        self._barra_estado()
        self._cuerpo()
        self._atajos()

        if archivo:
            self._cargar(archivo)
        elif self.ejemplos:
            self.combo.current(0)
            self._poner_programa(self.ejemplos[0][1])
            self.titulo_editor.configure(text=f'Código fuente — ejemplo {self.ejemplos[0][0]}')
            root.title(f'{self.ejemplos[0][0]} — {NOMBRE_APP}')
        else:
            self._poner_programa(PROGRAMA_NUEVO)
        root.protocol('WM_DELETE_WINDOW', self.salir)
        self.compilar()                          # como Dev C++: abrir no ejecuta, eso es con F5

    # ======================================================== construcción
    def _estilos(self) -> None:
        estilo = ttk.Style(self.root)
        estilo.theme_use('clam')        # 'vista' (Windows) y 'aqua' (macOS) ignoran los colores de los botones
        self.root.configure(background=ROSA_FONDO)

        # base de todos los widgets
        estilo.configure('.', background=ROSA_FONDO, foreground=ROSA_TEXTO, bordercolor=ROSA_BORDE,
                         lightcolor=ROSA_BRILLO, darkcolor=ROSA_SOMBRA, troughcolor=ROSA_FONDO,
                         focuscolor=ROSA_BORDE, selectbackground=ROSA_SELECCION, selectforeground=ROSA_TEXTO,
                         fieldbackground='#ffffff')
        estilo.configure('Titulo.TLabel', font=self.fuente_negrita)
        estilo.configure('Tenue.TLabel', foreground=COLOR_TENUE)
        estilo.configure('TSeparator', background=ROSA_BORDE)

        # botones de cristal rosa
        estilo.configure('TButton', background=ROSA_BOTON, padding=(10, 4), relief='raised', borderwidth=1)
        estilo.map('TButton',
                   background=[('pressed', ROSA_BOTON_PULSADO), ('active', ROSA_BOTON_HOVER)],
                   lightcolor=[('pressed', ROSA_SOMBRA)],
                   darkcolor=[('pressed', ROSA_BRILLO)])
        estilo.configure('Ejecutar.TButton', font=self.fuente_negrita, background=ROSA_FUERTE)
        estilo.map('Ejecutar.TButton',
                   background=[('pressed', ROSA_FUERTE_PULSADO), ('active', ROSA_FUERTE_HOVER)])
        estilo.configure('Detener.TButton', font=self.fuente_negrita, background=CORAL_DETENER)
        estilo.map('Detener.TButton',
                   background=[('disabled', '#f6e9ee'), ('pressed', CORAL_DETENER_PULSADO),
                               ('active', CORAL_DETENER_HOVER)],
                   foreground=[('disabled', '#c4aab4')])

        # barra de herramientas con un rosa un poco más marcado
        estilo.configure('Barra.TFrame', background=ROSA_BARRA)
        estilo.configure('Barra.TLabel', background=ROSA_BARRA)
        estilo.configure('BarraTenue.TLabel', background=ROSA_BARRA, foreground=COLOR_TENUE)

        # pestañas: la elegida se ve blanca, las otras rosadas
        estilo.configure('TNotebook', background=ROSA_FONDO, borderwidth=0)
        estilo.configure('TNotebook.Tab', background=ROSA_BARRA, padding=(4, 3))
        estilo.map('TNotebook.Tab',
                   background=[('selected', '#ffffff'), ('active', ROSA_BOTON_HOVER)],
                   lightcolor=[('selected', '#ffffff')])

        # tabla de problemas, combo y barras de desplazamiento
        estilo.configure('Treeview', background='#ffffff', fieldbackground='#ffffff')
        estilo.configure('Treeview.Heading', background=ROSA_BARRA, relief='flat')
        estilo.map('Treeview.Heading', background=[('active', ROSA_BOTON_HOVER)])
        estilo.map('Treeview', background=[('selected', ROSA_SELECCION)],
                   foreground=[('selected', ROSA_TEXTO)])
        estilo.configure('TCombobox', background=ROSA_BOTON, arrowcolor=ROSA_TEXTO)
        estilo.map('TCombobox', fieldbackground=[('readonly', '#ffffff')],
                   background=[('active', ROSA_BOTON_HOVER)],
                   selectbackground=[('readonly', '#ffffff')], selectforeground=[('readonly', ROSA_TEXTO)])
        self.root.option_add('*TCombobox*Listbox.background', '#ffffff')
        self.root.option_add('*TCombobox*Listbox.foreground', ROSA_TEXTO)
        self.root.option_add('*TCombobox*Listbox.selectBackground', ROSA_SELECCION)
        self.root.option_add('*TCombobox*Listbox.selectForeground', ROSA_TEXTO)
        estilo.configure('TScrollbar', background=ROSA_BOTON, troughcolor=ROSA_FONDO, arrowcolor=ROSA_TEXTO,
                         bordercolor=ROSA_BARRA)
        estilo.map('TScrollbar', background=[('active', ROSA_BOTON_HOVER)])

    def _barra_herramientas(self) -> None:
        barra = ttk.Frame(self.root, padding=(8, 6), style='Barra.TFrame')
        barra.pack(side='top', fill='x')
        for texto, comando in (('Nuevo', self.nuevo), ('Abrir…', self.abrir), ('Guardar', self.guardar)):
            ttk.Button(barra, text=texto, command=comando).pack(side='left', padx=(0, 4))
        ttk.Separator(barra, orient='vertical').pack(side='left', fill='y', padx=8)
        ttk.Label(barra, text='Ejemplos:', style='Barra.TLabel').pack(side='left', padx=(0, 4))
        self.combo = ttk.Combobox(barra, state='readonly', width=24, values=[n for n, _ in self.ejemplos])
        self.combo.pack(side='left')
        self.combo.bind('<<ComboboxSelected>>', self.cargar_ejemplo)
        ttk.Separator(barra, orient='vertical').pack(side='left', fill='y', padx=8)
        # ancho explícito: así el texto completo cabe aunque cambie el DPI o la fuente
        texto_exportar = 'Exportar fases…'
        # encender y apagar, siempre a la vista: Detener se habilita mientras el programa corre
        self.boton_ejecutar = ttk.Button(barra, text=TEXTO_EJECUTAR, style='Ejecutar.TButton',
                                         width=len(TEXTO_EJECUTAR) + 1, command=self.ejecutar)
        self.boton_ejecutar.pack(side='left')
        self.boton_detener = ttk.Button(barra, text=TEXTO_DETENER, style='Detener.TButton',
                                        width=len(TEXTO_DETENER) + 1, command=self.detener)
        self.boton_detener.pack(side='left', padx=(4, 0))
        self.boton_detener.state(['disabled'])
        ttk.Button(barra, text=texto_exportar, width=len(texto_exportar) + 1,
                   command=self.exportar).pack(side='left', padx=4)
        texto_exe = 'Crear .exe…'
        ttk.Button(barra, text=texto_exe, width=len(texto_exe) + 1,
                   command=self.crear_exe).pack(side='left')
        ttk.Button(barra, text='A+', width=3, command=lambda: self.zoom(+1)).pack(side='right')
        ttk.Button(barra, text='A−', width=3, command=lambda: self.zoom(-1)).pack(side='right', padx=4)
        ttk.Label(barra, text='Letra:', style='BarraTenue.TLabel').pack(side='right')
        ttk.Separator(self.root, orient='horizontal').pack(side='top', fill='x', pady=(0, 6))

    def _barra_estado(self) -> None:
        barra = ttk.Frame(self.root, padding=(8, 3))
        barra.pack(side='bottom', fill='x')
        ttk.Separator(self.root, orient='horizontal').pack(side='bottom', fill='x')
        fondo = ttk.Style(self.root).lookup('TFrame', 'background') or '#f0f0f0'
        escala = self.root.winfo_fpixels('1i') / 96
        self.mascota = gatitos.Mascota(barra, fondo, escala, al_hacer_clic=self._mostrar_consejo)
        self.mascota.canvas.pack(side='left', padx=(0, 6))
        self.estado = tk.Label(barra, text='', font=self.fuente_negrita, anchor='w', background=fondo)
        self.estado.pack(side='left')
        self.posicion = ttk.Label(barra, text='Ln 1, Col 1', style='Tenue.TLabel')
        self.posicion.pack(side='right')
        self.pista = ttk.Label(barra, text='', style='Tenue.TLabel', anchor='w')
        self.pista.pack(side='left', fill='x', expand=True, padx=16)

    def _cuerpo(self) -> None:
        horizontal = tk.PanedWindow(self.root, orient='horizontal', sashwidth=6, borderwidth=0,
                                    sashrelief='flat', background=ROSA_FONDO)
        horizontal.pack(fill='both', expand=True, padx=8, pady=(0, 4))
        izquierda = tk.PanedWindow(horizontal, orient='vertical', sashwidth=6, borderwidth=0, sashrelief='flat',
                                   background=ROSA_FONDO)
        horizontal.add(izquierda, minsize=380, stretch='always')
        izquierda.add(self._editor(izquierda), minsize=200, stretch='always')
        izquierda.add(self._problemas(izquierda), minsize=110, height=170, stretch='never')
        horizontal.add(self._fases(horizontal), minsize=380, stretch='always')
        self.root.update_idletasks()
        horizontal.sash_place(0, int(self.ancho * 0.48), 0)

    def _editor(self, padre) -> ttk.Frame:
        marco = ttk.Frame(padre)
        self.titulo_editor = ttk.Label(marco, text='Código fuente', style='Titulo.TLabel')
        self.titulo_editor.pack(anchor='w', pady=(0, 3))
        caja = ttk.Frame(marco, borderwidth=1, relief='solid')
        caja.pack(fill='both', expand=True)
        self.numeros = tk.Text(caja, width=4, padx=6, takefocus=0, borderwidth=0, highlightthickness=0,
                               background='#fdf0f4', foreground='#c79aab', state='disabled', font=self.fuente,
                               wrap='none', cursor='arrow')
        self.editor = tk.Text(caja, undo=True, maxundo=-1, wrap='none', font=self.fuente, padx=8, pady=0,
                              borderwidth=0, highlightthickness=0, background='#ffffff', foreground='#1f2328',
                              insertbackground='#1f2328', selectbackground=ROSA_SELECCION,
                              inactiveselectbackground='#fbe3ec')
        self.scroll_v = ttk.Scrollbar(caja, orient='vertical', command=self._yview)
        scroll_h = ttk.Scrollbar(caja, orient='horizontal', command=self.editor.xview)

        def xset(a, b):
            scroll_h.set(a, b)
            self.anotaciones.recolocar()
        self.editor.configure(yscrollcommand=self._yset, xscrollcommand=xset)
        scroll_h.pack(side='bottom', fill='x')
        self.scroll_v.pack(side='right', fill='y')
        self.numeros.pack(side='left', fill='y')
        self.editor.pack(side='left', fill='both', expand=True)
        self.editor.tag_configure('linea_actual', background='#fff4f8')
        for tag, color in COLORES.items():
            self.editor.tag_configure(tag, foreground=color)
        self.editor.tag_configure('err', foreground=COLOR_ERROR, background='#fde7e7', underline=True)
        self.editor.tag_configure('warn', background='#fff3c4', underline=True)
        self.editor.tag_lower('linea_actual')
        self.editor.tag_raise('err')
        self.editor.tag_raise('sel')
        self.numeros.tag_configure('der', justify='right')
        # errores al estilo NetBeans: insignia en el margen y mensaje con «ver más» al final de la línea
        self.anotaciones = Anotaciones(self.editor, self.numeros, self.fuente, self.ver_detalle)
        self.detalle = VentanaDetalle(self.root)
        return marco

    def _problemas(self, padre) -> ttk.Frame:
        marco = ttk.Frame(padre)
        self.titulo_problemas = ttk.Label(marco, text='Problemas', style='Titulo.TLabel')
        self.titulo_problemas.pack(anchor='w', pady=(6, 3))
        caja = ttk.Frame(marco)
        caja.pack(fill='both', expand=True)
        self.tabla = ttk.Treeview(caja, columns=('tipo', 'pos', 'fase', 'msg'), show='headings', height=4)
        for col, titulo, ancho, estira in (('tipo', 'Tipo', 80, False), ('pos', 'Línea', 70, False),
                                           ('fase', 'Fase', 100, False), ('msg', 'Mensaje', 400, True)):
            self.tabla.heading(col, text=titulo, anchor='w')
            self.tabla.column(col, width=ancho, stretch=estira, anchor='w')
        self.tabla.tag_configure('error', foreground=COLOR_ERROR)
        self.tabla.tag_configure('aviso', foreground=COLOR_AVISO)
        self.tabla.tag_configure('ok', foreground=COLOR_TENUE)
        vs = ttk.Scrollbar(caja, orient='vertical', command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=vs.set)
        vs.pack(side='right', fill='y')
        self.tabla.pack(side='left', fill='both', expand=True)
        self.tabla.bind('<<TreeviewSelect>>', self.ir_a_problema)
        self.tabla.bind('<Double-1>', self._detalle_de_la_tabla)
        self.tabla.bind('<Return>', self._detalle_de_la_tabla)
        return marco

    def _fases(self, padre) -> ttk.Frame:
        marco = ttk.Frame(padre)
        self.pestanas = ttk.Notebook(marco)
        self.pestanas.pack(fill='both', expand=True)

        # --- pestaña de ejecución: una consola interactiva, como la de Dev C++
        ejecucion = ttk.Frame(self.pestanas, padding=(8, 8, 8, 4))
        self.pestanas.add(ejecucion, text='  ▶ Ejecución  ')
        ttk.Label(ejecucion, text='Consola', style='Titulo.TLabel').pack(anchor='w')
        ttk.Label(ejecucion, text='Aquí corre tu programa, como en Dev C++: cuando pida datos, escríbelos y '
                                  'pulsa Enter. Ctrl+Z termina la entrada.',
                  style='Tenue.TLabel').pack(anchor='w', pady=(0, 3))
        self.salida = texto_de_solo_lectura(ejecucion, self.fuente, background=CONSOLA_FONDO,
                                            foreground=CONSOLA_TEXTO, insertbackground=CONSOLA_TEXTO,
                                            insertwidth=2)
        self.salida.tag_configure('fin_ok', foreground='#8bd49c')
        self.salida.tag_configure('fin_error', foreground='#ff8a80')
        self.salida.tag_configure('tenue', foreground='#9aa0a6')
        self.salida.tag_configure('tecleado', foreground='#ffa8cb')     # lo que escribe el usuario
        self._consola_teclas()

        # --- una pestaña por fase
        self.visores = {}
        for archivo, titulo in PESTANAS:
            pagina = ttk.Frame(self.pestanas, padding=(0, 6, 0, 0))
            self.pestanas.add(pagina, text=f'  {titulo}  ')   # espacios: margen que Tk sí mide bien
            explicacion = ttk.Label(pagina, text=EXPLICACION[archivo], style='Tenue.TLabel', wraplength=560,
                                    justify='left')
            explicacion.pack(anchor='w', padx=8, pady=(0, 6))
            pagina.bind('<Configure>', lambda e, lbl=explicacion: lbl.configure(wraplength=max(200, e.width - 24)))
            self.visores[archivo] = texto_de_solo_lectura(pagina, self.fuente, background='#ffffff',
                                                          foreground='#1f2328')
        return marco

    def _atajos(self) -> None:
        r, ed = self.root, self.editor
        r.bind('<F5>', lambda e: self.ejecutar())
        r.bind('<Shift-F5>', lambda e: self.detener())
        r.bind('<Control-s>', lambda e: self.guardar())
        r.bind('<Control-o>', lambda e: self.abrir())
        r.bind('<Control-n>', lambda e: self.nuevo())
        for tecla in ('<Control-plus>', '<Control-equal>', '<Control-KP_Add>'):
            r.bind(tecla, lambda e: self.zoom(+1))
        for tecla in ('<Control-minus>', '<Control-KP_Subtract>'):
            r.bind(tecla, lambda e: self.zoom(-1))
        r.bind('<Control-MouseWheel>', lambda e: self.zoom(+1 if e.delta > 0 else -1))
        # en un Text, Ctrl+O y Ctrl+N ya hacen otra cosa (insertar línea, bajar): se anulan
        for widget in (self.editor, self.salida):
            widget.bind('<Control-o>', lambda e: (self.abrir(), 'break')[1])
            widget.bind('<Control-n>', lambda e: (self.nuevo(), 'break')[1])
        ed.bind('<<Modified>>', self._editor_modificado)
        ed.bind('<KeyRelease>', self._cursor_movido)
        ed.bind('<ButtonRelease-1>', self._cursor_movido)
        ed.bind('<Tab>', self._tabulador)
        ed.bind('<Return>', self._nueva_linea)
        ed.bind('<braceright>', self._cerrar_llave)
        ed.bind('<Alt-Return>', self._detalle_en_el_cursor)     # como Alt+Enter en NetBeans

    # ============================================================ edición
    def _poner_programa(self, codigo: str) -> None:
        self.editor.delete('1.0', 'end')
        self.editor.insert('1.0', codigo)
        self.editor.edit_reset()
        self.editor.edit_modified(False)      # cargar no cuenta como "modificado"
        self.editor.mark_set('insert', '1.0')
        self.consola_usada = False            # la consola vuelve a mostrar la ayuda para ejecutar
        self._marcar_modificado(False)
        self._resaltar_editor()

    def _editor_modificado(self, ev=None) -> None:
        if self.editor.edit_modified():
            self.editor.edit_modified(False)
            self._marcar_modificado(True)
            self._resaltar_editor()
            self.programar_compilacion()

    def _marcar_modificado(self, valor: bool) -> None:
        self.modificado = valor
        nombre = os.path.basename(self.ruta) if self.ruta else 'sin título'
        self.root.title(f"{'● ' if valor else ''}{nombre} — {NOMBRE_APP}")
        self.titulo_editor.configure(text=f"Código fuente — {nombre}{' (sin guardar)' if valor else ''}")

    def _tabulador(self, ev=None) -> str:
        self.editor.insert('insert', '  ')
        return 'break'

    def _nueva_linea(self, ev=None) -> str:
        """Enter conserva la sangría de la línea actual y la aumenta después de '{'."""
        linea = self.editor.get('insert linestart', 'insert')
        sangria = re.match(r'[ \t]*', linea).group()
        if linea.rstrip().endswith('{'):
            sangria += '  '
        self.editor.insert('insert', '\n' + sangria)
        self.editor.see('insert')
        return 'break'

    def _cerrar_llave(self, ev=None) -> Optional[str]:
        """Al escribir '}' en una línea con solo espacios, quita un nivel de sangría."""
        antes = self.editor.get('insert linestart', 'insert')
        if antes and not antes.strip() and len(antes) >= 2:
            self.editor.delete('insert -2c', 'insert')
        return None

    def _cursor_movido(self, ev=None) -> None:
        linea, col = map(int, self.editor.index('insert').split('.'))
        self.posicion.configure(text=f'Ln {linea}, Col {col + 1}')
        self.editor.tag_remove('linea_actual', '1.0', 'end')
        self.editor.tag_add('linea_actual', 'insert linestart', 'insert lineend +1c')
        self.pista.configure(text=self._problema_en(linea, col + 1))

    def _problema_en(self, linea: int, columna: int) -> str:
        if not self.resultado:
            return ''
        for d in self.resultado.diagnosticos:
            if d.linea == linea and d.columna <= columna <= d.columna + d.longitud:
                return f"{'✗' if d.es_error else '⚠'} {d.mensaje}"
        return ''

    def _resaltar_editor(self) -> None:
        fuente = self.editor.get('1.0', 'end-1c')
        for tag in COLORES:
            self.editor.tag_remove(tag, '1.0', 'end')
        resaltar(self.editor, fuente, RX_C)
        self.anotaciones.pintar_margen(fuente.count('\n') + 1)
        self.anotaciones.recolocar()
        self._cursor_movido()

    # -- scroll sincronizado entre el editor y la numeración de líneas
    def _yset(self, a, b) -> None:
        self.scroll_v.set(a, b)
        self.numeros.yview_moveto(a)
        self.anotaciones.recolocar()

    def _yview(self, *args) -> None:
        self.editor.yview(*args)
        self.numeros.yview(*args)

    def zoom(self, paso: int) -> None:
        actual = self.fuente.cget('size')
        i = min(range(len(TAMANOS_LETRA)), key=lambda k: abs(TAMANOS_LETRA[k] - actual))
        self.fuente.configure(size=TAMANOS_LETRA[max(0, min(len(TAMANOS_LETRA) - 1, i + paso))])
        self.anotaciones.cambio_de_letra()

    # ============================================================ archivos
    def _confirmar_descartar(self) -> bool:
        if not self.modificado:
            return True
        r = messagebox.askyesnocancel('Cambios sin guardar', '¿Guardar los cambios del programa actual?')
        if r is None:
            return False
        return self.guardar() if r else True

    def _cargar(self, ruta: str) -> None:
        self.ruta = ruta
        self._poner_programa(leer(ruta))

    def nuevo(self) -> None:
        if self._confirmar_descartar():
            self.ruta = None
            self._poner_programa(PROGRAMA_NUEVO)
            self.compilar()

    def abrir(self) -> None:
        if not self._confirmar_descartar():
            return
        ruta = filedialog.askopenfilename(filetypes=[('Código C', '*.c *.h'), ('Todos', '*.*')])
        if ruta:
            self._cargar(ruta)
            self.compilar()

    def guardar(self) -> bool:
        ruta = self.ruta or filedialog.asksaveasfilename(defaultextension='.c', filetypes=[('Código C', '*.c')])
        if not ruta:
            return False
        with open(ruta, 'w', encoding='utf-8', newline='\n') as f:
            f.write(self.editor.get('1.0', 'end-1c'))
        self.ruta = ruta
        self._marcar_modificado(False)
        return True

    def cargar_ejemplo(self, ev=None) -> None:
        if not self._confirmar_descartar():
            return
        nombre, codigo = self.ejemplos[self.combo.current()]
        self.ruta = None
        self._poner_programa(codigo)
        self._marcar_modificado(False)
        self.titulo_editor.configure(text=f'Código fuente — ejemplo {nombre}')
        self.root.title(f'{nombre} — {NOMBRE_APP}')
        self.compilar()

    def exportar(self) -> None:
        if not self.resultado:
            return
        carpeta = filedialog.askdirectory(title='Carpeta donde guardar los archivos de cada fase')
        if not carpeta:
            return
        for nombre, texto in self.resultado.archivos.items():
            with open(os.path.join(carpeta, nombre), 'w', encoding='utf-8', newline='\n') as f:
                f.write(texto)
        messagebox.showinfo('Exportar', f'Se guardaron {len(self.resultado.archivos)} archivos en:\n{carpeta}')

    def crear_exe(self) -> None:
        """Guarda el programa del editor como un .exe independiente y ofrece abrirlo."""
        vm = self._preparar(interactiva=False)
        if vm is None:
            if self.resultado is not None:
                messagebox.showerror('Crear .exe', 'El programa tiene errores: corrígelos antes de crear el .exe.')
            return
        base = os.path.splitext(os.path.basename(self.ruta))[0] if self.ruta else 'programa'
        destino = filedialog.asksaveasfilename(title='Guardar el programa como .exe', initialfile=base + '.exe',
                                               defaultextension='.exe', filetypes=[('Ejecutable', '*.exe')])
        if not destino:
            return
        try:
            import exportar_exe             # vive en la raíz del proyecto, junto a motor.py
            exportar_exe.escribir_exe(vm.programa, destino)
        except (ImportError, OSError, RuntimeError) as ex:
            messagebox.showerror('Crear .exe', f'No se pudo crear el .exe:\n{ex}')
            return
        if messagebox.askyesno('Crear .exe', f'Se creó:\n{destino}\n\n¿Quieres ejecutarlo ahora?'):
            try:
                exportar_exe.abrir_en_consola(destino)
            except OSError as ex:
                messagebox.showerror('Crear .exe', f'No se pudo abrir:\n{ex}')

    def salir(self) -> None:
        if self._confirmar_descartar():
            self.trabajo += 1               # detiene la ejecución en curso
            self.corrida = None
            self.root.destroy()

    # ========================================================= compilación
    def programar_compilacion(self) -> None:
        """Recompila (sin ejecutar) un momento después de la última tecla."""
        if self.pendiente:
            self.root.after_cancel(self.pendiente)
        self.pendiente = self.root.after(ESPERA_RECOMPILAR_MS, self.compilar)

    def _preparar(self, interactiva: bool):
        """Compila el código del editor (fases 1 a 7) y actualiza errores y pestañas.
        Devuelve la máquina virtual lista para ejecutar, o None si hubo errores."""
        if self.pendiente:
            self.root.after_cancel(self.pendiente)
            self.pendiente = None
        fuente = self.editor.get('1.0', 'end-1c')
        try:
            self.resultado, vm = preparar(fuente, interactiva=interactiva)
        except Exception as ex:   # error interno inesperado
            self.estado.configure(text='✗ Error interno del compilador', fg=COLOR_ERROR)
            messagebox.showerror('Error interno del compilador', repr(ex))
            return None
        self.fuente_compilada = fuente
        self._marcar_problemas_en_editor(fuente)
        self.anotaciones.actualizar(self.resultado.diagnosticos)
        self._mostrar_problemas()
        self._mostrar_fases()
        self._cursor_movido()
        return vm

    def compilar(self) -> None:
        """Solo compila: marca los errores en vivo mientras se escribe, como Dev C++.
        El programa en marcha (si hay uno) sigue corriendo; ejecutar es con F5."""
        self._preparar(interactiva=False)
        if self.resultado is None:
            return
        if not self.consola_usada and not self.corrida:
            self._consola_ayuda()
        if not self.corrida:
            self._mostrar_estado_compilacion()

    def ejecutar(self) -> None:
        """▶ Ejecutar (F5): compila y, si no hay errores, corre el programa en la consola.

        La ejecución avanza PASOS_POR_TANDA instrucciones cada vez y devuelve el
        control a la ventana entre tanda y tanda: así la interfaz responde aunque
        el programa tenga un bucle infinito. Cuando scanf necesita datos, la
        máquina se pausa hasta que el usuario escribe una línea en la consola.
        Cada ejecución tiene un número; una cuyo número ya no es el último deja
        de avanzar sola (así F5 reinicia el programa).
        """
        self.trabajo += 1
        self._en_marcha(None)
        vm = self._preparar(interactiva=True)
        if self.resultado is None:
            return
        self.consola_usada = True
        if vm is None:
            self._consola_sin_ejecutar()
            self._mostrar_estado(self.resultado, 0)
            return
        self.corrida = Corrida(self.trabajo, vm, self.resultado, time.perf_counter())
        self._consola_limpiar()
        self._en_marcha(self.corrida)
        self.estado.configure(text='▶ Ejecutando…', fg=COLOR_TENUE)
        self.pestanas.select(0)
        self.salida.focus_set()
        self._ejecutar_tanda(self.trabajo)

    def detener(self) -> None:
        """■ Detener (Shift+F5): apaga el programa en marcha y deja lo que alcanzó a imprimir."""
        c = self.corrida
        if not c:
            return
        self.trabajo += 1                    # la próxima tanda ya no se ejecuta
        self._volcar_salida()
        self._terminar(c.vm.detener())

    def _en_marcha(self, corrida: Optional[Corrida]) -> None:
        """Recuerda qué programa corre; habilita Detener y la escritura en la consola."""
        self.corrida = corrida
        self.boton_detener.state(['!disabled'] if corrida else ['disabled'])
        self.salida.configure(state='normal' if corrida else 'disabled')

    def _ejecutar_tanda(self, numero: int) -> None:
        c = self.corrida
        if not c or numero != c.numero or numero != self.trabajo:
            return                           # hubo una ejecución más nueva, o se detuvo: esta se abandona
        ejecucion = c.vm.avanzar(PASOS_POR_TANDA)
        self._volcar_salida()
        if ejecucion is not None:
            self._terminar(ejecucion)
        elif c.vm.esperando_entrada:         # scanf espera: no se reprograma hasta que llegue una línea
            self.estado.configure(text='⌨ Esperando datos: escribe en la consola y pulsa Enter  '
                                       '(■ Detener o Shift+F5 para pararlo)', fg=COLOR_TENUE)
            self.mascota.animo('pensando')
            self.salida.mark_set('insert', 'end-1c')
            self.salida.see('end')
        else:                                # sigue corriendo
            segundos = time.perf_counter() - c.inicio
            if segundos > 0.3:
                self.estado.configure(text=f'⏳ Ejecutando… {segundos:.1f} s  (■ Detener o Shift+F5 para pararlo)',
                                      fg=COLOR_TENUE)
                self.mascota.animo('pensando')
            self.root.after_idle(lambda: self.root.after(0, self._ejecutar_tanda, numero))

    def _terminar(self, ejecucion) -> None:
        """El programa terminó (o lo detuvieron): pone la línea final y apaga la consola."""
        c = self.corrida
        completar(c.resultado, ejecucion)
        final = ejecucion.texto.rpartition('\n[')[2]
        etiqueta = 'fin_error' if ejecucion.fallo else 'tenue' if ejecucion.detenida else 'fin_ok'
        s = self.salida
        s.insert('end', '\n')
        s.insert('end', '[' + final, etiqueta)
        s.see('end')
        self._en_marcha(None)
        self._mostrar_estado(c.resultado, time.perf_counter() - c.inicio)

    # ============================================================ consola
    def _consola_teclas(self) -> None:
        """La consola como la de Dev C++: lo impreso no se toca; solo se escribe al
        final, después de la marca 'entrada', y Enter envía la línea al programa."""
        s = self.salida
        s.mark_set('entrada', 'end-1c')
        s.mark_gravity('entrada', 'left')
        s.bind('<Key>', self._consola_tecla)
        s.bind('<Return>', lambda e: (self.enviar_linea(), 'break')[1])
        s.bind('<KP_Enter>', lambda e: (self.enviar_linea(), 'break')[1])
        for tecla in ('<Control-z>', '<Control-Z>', '<Control-d>', '<Control-D>'):
            s.bind(tecla, lambda e: (self.fin_de_entrada(), 'break')[1])
        for evento in ('<<Paste>>', '<<Cut>>', '<<Clear>>'):
            s.bind(evento, self._consola_pegar_o_cortar)
        s.bind('<Button-1>', lambda e: s.focus_set())

    def _consola_editable_desde(self, indice: str) -> bool:
        return self.salida.compare(indice, '>=', 'entrada')

    def _consola_tecla(self, e) -> Optional[str]:
        s = self.salida
        navegar = e.keysym in ('Left', 'Right', 'Up', 'Down', 'Home', 'End', 'Prior', 'Next',
                               'Shift_L', 'Shift_R', 'Control_L', 'Control_R', 'Alt_L', 'Alt_R')
        control = bool(e.state & 0x4)
        if navegar or (control and e.keysym.lower() in ('c', 'a')):
            return None                      # moverse, seleccionar y copiar siempre se puede
        if not self.corrida:
            return 'break'                   # sin programa en marcha la consola es de solo lectura
        rango = s.tag_ranges('sel')
        if e.keysym == 'BackSpace':
            if rango:
                return None if self._consola_editable_desde(rango[0]) else 'break'
            return None if s.compare('insert', '>', 'entrada') else 'break'
        if e.keysym == 'Delete':
            if rango:
                return None if self._consola_editable_desde(rango[0]) else 'break'
            return None if self._consola_editable_desde('insert') else 'break'
        if control:
            return None
        if e.char and e.char.isprintable():
            if rango and not self._consola_editable_desde(rango[0]):
                s.tag_remove('sel', '1.0', 'end')
            if not self._consola_editable_desde('insert'):
                s.mark_set('insert', 'end-1c')
            s.insert('insert', e.char, 'tecleado')
            s.see('insert')
            return 'break'
        return None

    def _consola_pegar_o_cortar(self, e) -> Optional[str]:
        s = self.salida
        if not self.corrida:
            return 'break'
        rango = s.tag_ranges('sel')
        if rango and not self._consola_editable_desde(rango[0]):
            s.tag_remove('sel', '1.0', 'end')
        if not self._consola_editable_desde('insert'):
            s.mark_set('insert', 'end-1c')
        return None

    def _consola_texto_pendiente(self) -> str:
        """Lo que el usuario escribió y todavía no envió con Enter."""
        return self.salida.get('entrada', 'end-1c')

    def enviar_linea(self, texto: Optional[str] = None) -> None:
        """Enter en la consola: manda la línea escrita al programa (como el teclado en
        Dev C++). `texto` permite escribirla desde el código (lo usan las pruebas)."""
        c = self.corrida
        if not c:
            return
        s = self.salida
        if texto is not None:
            s.insert('end-1c', texto, 'tecleado')
        self._volcar_salida()                # lo que el programa imprimió antes va antes de la línea
        linea = self._consola_texto_pendiente().split('\n')[0]
        s.delete('entrada', 'end-1c')
        s.insert('entrada', linea + '\n', 'tecleado')
        s.mark_set('entrada', 'end-1c')
        s.mark_set('insert', 'end-1c')
        s.see('end')
        estaba_esperando = c.vm.esperando_entrada
        c.vm.escribir_entrada(linea)
        c.mostrados = len(c.vm.salida)       # el eco ya está en pantalla
        if estaba_esperando:
            self.estado.configure(text='▶ Ejecutando…', fg=COLOR_TENUE)
            self._ejecutar_tanda(c.numero)

    def fin_de_entrada(self) -> None:
        """Ctrl+Z: fin de la entrada. El scanf que espera devolverá -1 (EOF)."""
        c = self.corrida
        if not c:
            return
        if self._consola_texto_pendiente().strip():
            self.enviar_linea()
            if not self.corrida:
                return
        s = self.salida
        self._volcar_salida()
        s.delete('entrada', 'end-1c')
        s.insert('entrada', '^Z\n', 'tecleado')
        s.mark_set('entrada', 'end-1c')
        estaba_esperando = c.vm.esperando_entrada
        c.vm.cerrar_entrada()
        c.mostrados = len(c.vm.salida)
        if estaba_esperando:
            self._ejecutar_tanda(c.numero)

    def _volcar_salida(self) -> None:
        """Agrega a la consola lo nuevo que imprimió el programa, antes de lo que el
        usuario esté escribiendo (como en una terminal)."""
        c = self.corrida
        if not c:
            return
        nuevos = c.vm.salida[c.mostrados:]
        if not nuevos:
            return
        c.mostrados = len(c.vm.salida)
        texto = ''.join(nuevos)
        s = self.salida
        donde = s.index('entrada')
        s.insert(donde, texto)
        s.mark_set('entrada', f'{donde}+{len(texto)}c')
        s.see('end')

    def _consola_limpiar(self) -> None:
        s = self.salida
        s.configure(state='normal')
        s.delete('1.0', 'end')
        s.mark_set('entrada', '1.0')
        s.mark_set('insert', '1.0')

    def _consola_mensaje(self, texto: str) -> None:
        s = self.salida
        s.configure(state='normal')
        s.delete('1.0', 'end')
        s.insert('end', texto, 'tenue')
        s.mark_set('entrada', 'end-1c')
        s.configure(state='normal' if self.corrida else 'disabled')

    def _consola_ayuda(self) -> None:
        if self.resultado and self.resultado.errores:
            self._consola_sin_ejecutar()
        else:
            self._consola_mensaje('Pulsa ▶ Ejecutar (F5) para correr el programa.\n'
                                  'Cuando pida datos, escríbelos aquí y pulsa Enter, como en Dev C++.')

    def _consola_sin_ejecutar(self) -> None:
        self._consola_mensaje(gatitos.GATO_DORMIDO + '\n'
                              'El programa no se ejecutó porque tiene errores de compilación.\n'
                              'Revisa el panel de Problemas (clic en un error para ir a su línea).')

    # ============================================================== vistas
    def _marcar_problemas_en_editor(self, fuente: str) -> None:
        self.editor.tag_remove('err', '1.0', 'end')
        self.editor.tag_remove('warn', '1.0', 'end')
        if fuente != self.editor.get('1.0', 'end-1c'):
            return          # el texto cambió mientras se compilaba: se marcará en la próxima
        lineas = fuente.split('\n')
        for d in self.resultado.diagnosticos:
            n = min(d.linea, len(lineas))
            texto = lineas[n - 1]
            if not texto:
                continue
            col = min(d.columna - 1, len(texto) - 1)
            fin = min(col + d.longitud, len(texto))
            self.editor.tag_add('err' if d.es_error else 'warn', f'{n}.{col}', f'{n}.{fin}')

    def _mostrar_problemas(self) -> None:
        r = self.resultado
        self.tabla.delete(*self.tabla.get_children())
        for i, d in enumerate(r.diagnosticos):
            tipo = '✗ error' if d.es_error else '⚠ aviso'
            self.tabla.insert('', 'end', iid=str(i), tags=(d.severidad,),
                              values=(tipo, f'{d.linea}:{d.columna}', d.fase, d.mensaje))
        if not r.diagnosticos:
            self.tabla.insert('', 'end', iid='ok', tags=('ok',),
                              values=('✓', '', '', 'Sin errores ni avisos   =^.^='))
        partes = []
        if r.errores:
            partes.append(f'{r.errores} error' + ('es' if r.errores > 1 else ''))
        if r.avisos:
            partes.append(f'{r.avisos} aviso' + ('s' if r.avisos > 1 else ''))
        self.titulo_problemas.configure(text='Problemas' + (f" — {', '.join(partes)}" if partes else ''))

    def _mostrar_fases(self) -> None:
        archivos = self.resultado.archivos
        for archivo, visor in self.visores.items():
            if archivo in archivos:
                poner_texto(visor, archivos[archivo], LENGUAJE[archivo])
            else:
                poner_texto(visor, '(Esta fase no se ejecutó: una fase anterior encontró errores.)')

    def _mostrar_estado_compilacion(self) -> None:
        """La barra de estado tras compilar sin ejecutar."""
        r = self.resultado
        if r.errores:
            self._mostrar_estado(r, 0)
            return
        avisos = f" · {r.avisos} aviso{'s' if r.avisos > 1 else ''}" if r.avisos else ''
        self.estado.configure(text=f'✓ Compila sin errores{avisos} · pulsa ▶ Ejecutar (F5)', fg=COLOR_OK)
        self.mascota.animo('normal')

    def _mostrar_estado(self, r: Resultado, segundos: float) -> None:
        """La barra de estado tras una ejecución (o un intento de ejecutar con errores)."""
        if r.errores:
            self.estado.configure(text=f"✗ No compila: {r.errores} error{'es' if r.errores > 1 else ''}",
                                  fg=COLOR_ERROR)
            self.mascota.animo('triste')
        elif r.error_ejecucion:
            self.estado.configure(text='⚠ Compiló, pero falló al ejecutarse', fg=COLOR_AVISO)
            self.mascota.animo('sorprendido')
        elif r.detenida:
            duracion = f'{segundos * 1000:.0f} ms' if segundos < 1 else f'{segundos:.1f} s'
            self.estado.configure(text=f'■ Detenido por ti a los {duracion}  (▶ Ejecutar o F5 para volver a '
                                       f'encenderlo)', fg=COLOR_TENUE)
            self.mascota.animo('durmiendo')
        else:
            avisos = f" · {r.avisos} aviso{'s' if r.avisos > 1 else ''}" if r.avisos else ''
            duracion = f'{segundos * 1000:.0f} ms' if segundos < 1 else f'{segundos:.1f} s'
            self.estado.configure(text=f'✓ Compilado y ejecutado en {duracion}{avisos}', fg=COLOR_OK)
            self.mascota.animo('normal' if r.avisos else 'feliz')

    def _mostrar_consejo(self, consejo: str) -> None:
        self.pista.configure(text=consejo)

    def ir_a_problema(self, ev=None) -> None:
        sel = self.tabla.selection()
        if not sel or sel[0] == 'ok':
            return
        self._ir_a(self.resultado.diagnosticos[int(sel[0])])

    def _ir_a(self, d) -> None:
        """Selecciona en el editor el trozo de código del diagnóstico d."""
        inicio = f'{d.linea}.{max(d.columna - 1, 0)}'
        self.editor.focus_set()
        self.editor.tag_remove('sel', '1.0', 'end')
        self.editor.tag_add('sel', inicio, f'{inicio}+{d.longitud}c')
        self.editor.mark_set('insert', inicio)
        self.editor.see(inicio)
        self._cursor_movido()

    def ver_detalle(self, linea: int) -> None:
        """Abre la ventana con el detalle completo de los problemas de esa línea."""
        self.detalle.mostrar(self.anotaciones.en_linea(linea), self.fuente_compilada, self.fuente, self._ir_a)

    def _detalle_de_la_tabla(self, ev=None) -> str:
        sel = self.tabla.selection()
        if sel and sel[0] != 'ok':
            self.ver_detalle(self.resultado.diagnosticos[int(sel[0])].linea)
        return 'break'

    def _detalle_en_el_cursor(self, ev=None) -> str:
        self.ver_detalle(int(self.editor.index('insert').split('.')[0]))
        return 'break'


def activar_dpi_en_windows() -> None:
    """Texto nítido en pantallas con escalado (125 %, 150 %...), como hace IDLE."""
    if sys.platform == 'win32':
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass


def poner_icono(root: tk.Tk) -> None:
    """El ícono de gatito para la ventana (y la barra de tareas)."""
    try:
        root._iconos = [gatitos.icono_gato(root, 64), gatitos.icono_gato(root, 32)]   # guardar la referencia
        root.iconphoto(True, *root._iconos)
    except tk.TclError:
        pass


def iniciar(archivo: Optional[str] = None, bienvenida: bool = True) -> None:
    activar_dpi_en_windows()
    root = tk.Tk()
    root.withdraw()                     # la ventana principal se muestra al terminar la bienvenida
    poner_icono(root)
    if bienvenida:
        gatitos.PantallaBienvenida(root, al_terminar=root.deiconify, escala=root.winfo_fpixels('1i') / 96)
        root.update()                   # que la bienvenida aparezca mientras se arma la ventana
    App(root, archivo)
    if not bienvenida:
        root.deiconify()
    root.mainloop()
