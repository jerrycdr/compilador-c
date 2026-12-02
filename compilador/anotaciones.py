"""Los errores dentro del editor, al estilo de NetBeans o Visual Studio:

  - en el margen, junto al número de línea, una insignia con forma de carita de
    gato (roja con una ✕ si es error, ámbar con un ! si es aviso);
  - al final de la línea, el mensaje resumido y un enlace «ver más»;
  - al pasar el ratón por la insignia o por el subrayado, un globo con el mensaje;
  - al pulsar «ver más» (o la insignia), una ventana con el detalle completo:
    el código con la marca ^~~~, cómo arreglarlo y qué revisa esa fase.

Las etiquetas del final de la línea no son texto del editor: flotan encima
(place) y se recolocan al desplazarse, así no estorban al editar ni al deshacer.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from typing import Callable, Dict, List, Optional, Tuple

from . import detalle, gatitos
from .comun import Diagnostico

# los mismos tonos que gui.py (no se importan de ahí para no crear un ciclo)
COLOR_ERROR = '#c62828'
COLOR_AVISO = '#a15c00'
COLOR_TENUE = '#6b7280'
COLOR_ENLACE = '#2a5bd7'
ROSA_FONDO, ROSA_BARRA, ROSA_BORDE, ROSA_TEXTO = '#fff5f8', '#fde8ef', '#eab2c4', '#5a2a3c'
FONDO_MARGEN = '#fdf0f4'
FONDO_LENTE = {True: '#fde7e7', False: '#fff3c4'}
BORDE_LENTE = {True: '#f3b4b4', False: '#ecd48a'}

# insignia: (relleno, contorno) según sea error o aviso
TONOS_INSIGNIA = {True: ('#e0464b', '#a52a2f'), False: ('#f4b63a', '#b57a12')}
MARGEN_LENTE = 28            # píxeles entre el final del código y el mensaje


# ================================================================ insignia
def _color_insignia(u: float, v: float, es_error: bool) -> Optional[str]:
    """Color del punto (u, v) de la insignia (u, v entre -1 y 1); None = fondo.
    Es una carita de gato: cabeza ovalada, dos orejas y el símbolo en el centro."""
    relleno, contorno = TONOS_INSIGNIA[es_error]
    cu, cv = u, v - 0.2                                    # centro de la cabeza
    elipse = (cu / 0.9) ** 2 + (cv / 0.74) ** 2
    oreja = any(gatitos._en_triangulo(u, v, (s * 0.92, 0.0), (s * 0.8, -0.95), (s * 0.16, -0.4)) for s in (-1, 1))
    if elipse > 1 and not oreja:
        return None
    if es_error:                                           # una ✕ blanca
        simbolo = abs(cu) <= 0.36 and abs(cv) <= 0.36 and (abs(cu - cv) <= 0.13 or abs(cu + cv) <= 0.13)
    else:                                                  # un ! blanco
        simbolo = abs(cu) <= 0.1 and (-0.44 <= cv <= 0.14 or 0.27 <= cv <= 0.45)
    if simbolo:
        return '#ffffff'
    interior_oreja = oreja and not _borde_oreja(u, v)
    if elipse > 1:                                         # fuera de la cabeza: solo la oreja
        return relleno if interior_oreja else contorno
    return contorno if elipse > 0.78 and not interior_oreja else relleno


def _borde_oreja(u: float, v: float) -> bool:
    """El contorno de la oreja: lo que queda fuera de una oreja un poco más chica."""
    return not any(gatitos._en_triangulo(u, v, (s * 0.8, -0.04), (s * 0.74, -0.8), (s * 0.27, -0.42))
                   for s in (-1, 1))


def _rgb(color: str) -> Tuple[int, int, int]:
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


def insignia(master, tam: int, es_error: bool, fondo: str) -> tk.PhotoImage:
    """La insignia de error o aviso, de tam × tam píxeles, suavizada sobre `fondo`.
    Se guarda en la ventana raíz: cada intérprete de Tk tiene sus propias imágenes."""
    root = master._root()
    if not hasattr(root, '_insignias'):
        root._insignias = {}
    clave = (tam, es_error, fondo)
    if clave in root._insignias:
        return root._insignias[clave]
    img = tk.PhotoImage(master=root, width=tam, height=tam)
    base = _rgb(fondo)
    sub = 3                                                # 3 × 3 muestras por píxel (bordes suaves)
    filas = []
    for py in range(tam):
        fila = []
        for px in range(tam):
            r = g = b = 0
            for sy in range(sub):
                for sx in range(sub):
                    color = _color_insignia((px + (sx + 0.5) / sub) / tam * 2 - 1,
                                            (py + (sy + 0.5) / sub) / tam * 2 - 1, es_error)
                    cr, cg, cb = _rgb(color) if color else base
                    r, g, b = r + cr, g + cg, b + cb
            n = sub * sub
            fila.append(f'#{r // n:02x}{g // n:02x}{b // n:02x}')
        filas.append('{' + ' '.join(fila) + '}')
    img.put(' '.join(filas))
    root._insignias[clave] = img
    return img


def ordenar(diags: List[Diagnostico]) -> List[Diagnostico]:
    """Primero los errores y, dentro de cada grupo, de izquierda a derecha."""
    return sorted(diags, key=lambda d: (not d.es_error, d.columna))


# ================================================================== globo
class Globo:
    """El cuadrito que aparece al dejar el ratón sobre un error."""

    ESPERA_MS = 350

    def __init__(self, master):
        self.master = master
        self.ventana: Optional[tk.Toplevel] = None
        self.clave = None
        self.pendiente = None

    def pedir(self, clave, x: int, y: int, diags: List[Diagnostico]) -> None:
        """Muestra el globo de `diags` cerca de (x, y) tras una breve espera."""
        if clave == self.clave:
            return
        self.ocultar()
        self.clave = clave
        self.pendiente = self.master.after(self.ESPERA_MS, self._mostrar, x, y, diags)

    def _mostrar(self, x: int, y: int, diags: List[Diagnostico]) -> None:
        self.pendiente = None
        v = self.ventana = tk.Toplevel(self.master)
        v.wm_overrideredirect(True)
        v.configure(background=ROSA_BORDE)
        cuerpo = tk.Frame(v, background='#fffdfd', padx=8, pady=6)
        cuerpo.pack(padx=1, pady=1)
        tam = max(12, tkfont.nametofont('TkDefaultFont').metrics('linespace'))
        for d in diags:
            tk.Label(cuerpo, image=insignia(v, tam, d.es_error, '#fffdfd'), text=f' {d.mensaje}',
                     compound='left', background='#fffdfd', anchor='w', justify='left', wraplength=520,
                     foreground=COLOR_ERROR if d.es_error else COLOR_AVISO).pack(anchor='w')
        tk.Label(cuerpo, text='🐾 clic en la insignia o en «ver más» para el detalle', background='#fffdfd',
                 foreground=COLOR_TENUE, font=('TkDefaultFont', 8)).pack(anchor='w', pady=(4, 0))
        v.wm_geometry(f'+{x + 14}+{y + 18}')

    def ocultar(self) -> None:
        self.clave = None
        if self.pendiente:
            self.master.after_cancel(self.pendiente)
            self.pendiente = None
        if self.ventana:
            self.ventana.destroy()
            self.ventana = None


# ================================================================ editor
class Anotaciones:
    """Insignias en el margen y mensajes al final de cada línea con problemas."""

    def __init__(self, editor: tk.Text, margen: tk.Text, fuente: tkfont.Font,
                 al_ver_detalle: Callable[[int], None]):
        self.editor, self.margen, self.fuente = editor, margen, fuente
        self.al_ver_detalle = al_ver_detalle
        self.por_linea: Dict[int, List[Diagnostico]] = {}
        self.lentes: Dict[int, tk.Frame] = {}
        self.fuente_lente = tkfont.nametofont('TkDefaultFont').copy()
        self.fuente_lente.configure(slant='italic')
        self.fuente_enlace = self.fuente_lente.copy()
        self.fuente_enlace.configure(underline=True, slant='roman')
        self._ajustar_fuentes()
        self.globo = Globo(editor)
        self.recolocar_pendiente = False

        editor.bind('<Configure>', lambda e: self.recolocar(), add='+')
        editor.bind('<Motion>', self._raton_en_editor, add='+')
        editor.bind('<Leave>', lambda e: self.globo.ocultar(), add='+')
        editor.bind('<Key>', lambda e: self.globo.ocultar(), add='+')
        margen.bind('<Motion>', self._raton_en_margen)
        margen.bind('<Leave>', lambda e: (self.globo.ocultar(), margen.configure(cursor='arrow')))
        margen.bind('<Button-1>', self._clic_en_margen)

    # ---------------------------------------------------------- datos
    def actualizar(self, diagnosticos: List[Diagnostico]) -> None:
        self.globo.ocultar()
        self.por_linea = {}
        for d in diagnosticos:
            self.por_linea.setdefault(d.linea, []).append(d)
        for linea in self.por_linea:
            self.por_linea[linea] = ordenar(self.por_linea[linea])
        for lente in self.lentes.values():
            lente.destroy()
        self.lentes = {linea: self._crear_lente(linea, diags) for linea, diags in self.por_linea.items()}
        self.pintar_margen()
        self.recolocar()

    def en_linea(self, linea: int) -> List[Diagnostico]:
        return self.por_linea.get(linea, [])

    def cambio_de_letra(self) -> None:
        """Tras el zoom: fuentes, insignias y posiciones nuevas."""
        self._ajustar_fuentes()
        self.actualizar([d for diags in self.por_linea.values() for d in diags])

    def _ajustar_fuentes(self) -> None:
        tam = max(7, abs(self.fuente.cget('size')) - 2)
        self.fuente_lente.configure(size=tam)
        self.fuente_enlace.configure(size=tam)

    def _tam_insignia(self) -> int:
        return max(9, self.fuente.metrics('linespace') - 3)

    # ---------------------------------------------------------- margen
    def pintar_margen(self, n_lineas: Optional[int] = None) -> None:
        """Los números de línea, con la insignia delante de las que tienen problemas."""
        if n_lineas is None:
            n_lineas = int(self.editor.index('end-1c').split('.')[0])
        m = self.margen
        m.configure(state='normal', width=max(3, len(str(n_lineas))) + 3)
        m.delete('1.0', 'end')
        tam = self._tam_insignia()
        for i in range(1, n_lineas + 1):
            diags = self.por_linea.get(i)
            if diags:
                m.image_create('end', image=insignia(m, tam, diags[0].es_error, FONDO_MARGEN), padx=2)
            m.insert('end', f'{i}' + ('\n' if i < n_lineas else ''), 'der')
        m.tag_add('der', '1.0', 'end')
        m.configure(state='disabled')
        m.yview_moveto(self.editor.yview()[0])

    def _linea_del_raton(self, widget: tk.Text, e) -> int:
        return int(widget.index(f'@{e.x},{e.y}').split('.')[0])

    def _raton_en_margen(self, e) -> None:
        linea = self._linea_del_raton(self.margen, e)
        diags = self.por_linea.get(linea)
        self.margen.configure(cursor='hand2' if diags else 'arrow')
        if diags:
            self.globo.pedir(('margen', linea), e.x_root, e.y_root, diags)
        else:
            self.globo.ocultar()

    def _clic_en_margen(self, e) -> str:
        linea = self._linea_del_raton(self.margen, e)
        if linea in self.por_linea:
            self.globo.ocultar()
            self.al_ver_detalle(linea)
        return 'break'

    def _raton_en_editor(self, e) -> None:
        indice = self.editor.index(f'@{e.x},{e.y}')
        etiquetas = self.editor.tag_names(indice)
        linea = int(indice.split('.')[0])
        if ('err' in etiquetas or 'warn' in etiquetas) and linea in self.por_linea:
            self.globo.pedir(('editor', linea), e.x_root, e.y_root, self.por_linea[linea])
        else:
            self.globo.ocultar()

    # ---------------------------------------------------------- lentes
    def _crear_lente(self, linea: int, diags: List[Diagnostico]) -> tk.Frame:
        """El mensaje corto al final de la línea: [insignia] mensaje…  ver más."""
        principal = diags[0]
        fondo = FONDO_LENTE[principal.es_error]
        color = COLOR_ERROR if principal.es_error else COLOR_AVISO
        lente = tk.Frame(self.editor, background=fondo, highlightthickness=1,
                         highlightbackground=BORDE_LENTE[principal.es_error], cursor='hand2')
        tam = max(9, self.fuente_lente.metrics('linespace') - 2)
        texto = ' ' + detalle.resumen(principal.mensaje) + (f'  (+{len(diags) - 1})' if len(diags) > 1 else '')
        partes = [
            tk.Label(lente, image=insignia(lente, tam, principal.es_error, fondo), text=texto, compound='left',
                     background=fondo, foreground=color, font=self.fuente_lente, padx=4, pady=0, cursor='hand2'),
            tk.Label(lente, text='ver más', background=fondo, foreground=COLOR_ENLACE, font=self.fuente_enlace,
                     padx=6, pady=0, cursor='hand2'),
        ]
        lente.texto, lente.mensaje = texto, partes[0]        # para acortarlo si no cabe
        for w in [lente] + partes:
            w.bind('<Button-1>', lambda e, n=linea: self.al_ver_detalle(n))
        for w in partes:
            w.pack(side='left')
        enlace = partes[1]
        enlace.bind('<Enter>', lambda e: enlace.configure(foreground='#173f9e'))
        enlace.bind('<Leave>', lambda e: enlace.configure(foreground=COLOR_ENLACE))
        return lente

    def recolocar(self) -> None:
        """Pone cada mensaje al final de su línea (cuando el editor termine de dibujarse)."""
        if not self.recolocar_pendiente:
            self.recolocar_pendiente = True
            self.editor.after_idle(self._recolocar_ahora)

    def _recolocar_ahora(self) -> None:
        self.recolocar_pendiente = False
        try:
            alto_editor, ancho_editor = self.editor.winfo_height(), self.editor.winfo_width()
        except tk.TclError:
            return                                          # la ventana ya se cerró
        for linea, lente in self.lentes.items():
            info = self.editor.dlineinfo(f'{linea}.0') if linea <= self._n_lineas() else None
            if not info:
                lente.place_forget()
                continue
            x, y, ancho, alto, _ = info
            alto_lente = lente.winfo_reqheight()
            arriba = y + (alto - alto_lente) // 2
            if arriba + alto_lente < 0 or arriba > alto_editor:
                lente.place_forget()
            else:
                izquierda = x + ancho + MARGEN_LENTE
                # nunca tapa el código: si no cabe ni recortado, queda al final de la línea
                # (se ve al desplazarse a la derecha; la insignia del margen sigue a mano)
                self._acortar(lente, ancho_editor - izquierda - 4)
                lente.place(x=izquierda, y=arriba)

    def _acortar(self, lente: tk.Frame, disponible: int) -> None:
        """Recorta el mensaje (nunca el enlace «ver más») para que la etiqueta quepa en
        `disponible` píxeles. Si solo caben la insignia y el enlace, deja esos dos; si ni
        eso cabe, deja el mensaje entero (total, se leerá desplazándose a la derecha)."""
        etiqueta, completo = lente.mensaje, lente.texto
        medir = self.fuente_lente.measure
        etiqueta.configure(text=completo)
        lente.update_idletasks()
        fijo = lente.winfo_reqwidth() - medir(completo)     # insignia, márgenes y «ver más»
        maximo = disponible - fijo                          # píxeles que quedan para el texto
        if maximo >= medir(completo):
            return
        bajo, alto = 0, len(completo)                       # el texto más largo que entra, con …
        while bajo < alto:
            medio = (bajo + alto + 1) // 2
            if medir(completo[:medio].rstrip() + '…') <= maximo:
                bajo = medio
            else:
                alto = medio - 1
        if bajo > 6:
            etiqueta.configure(text=completo[:bajo].rstrip() + '…')
        elif maximo >= 0:
            etiqueta.configure(text='')                     # solo la insignia y «ver más»

    def _n_lineas(self) -> int:
        return int(self.editor.index('end-1c').split('.')[0])


# ========================================================= ventana de detalle
class VentanaDetalle:
    """El detalle completo de los problemas de una línea, con un gatito que acompaña."""

    def __init__(self, root: tk.Misc):
        self.root = root
        self.ventana: Optional[tk.Toplevel] = None

    def mostrar(self, diags: List[Diagnostico], fuente: str, codigo: tkfont.Font,
                al_ir: Callable[[Diagnostico], None]) -> None:
        if not diags:
            return
        self.cerrar()
        v = self.ventana = tk.Toplevel(self.root)
        v.transient(self.root)
        v.configure(background=ROSA_FONDO)
        hay_error = any(d.es_error for d in diags)
        principal = diags[0]
        v.title(f"{'Error' if hay_error else 'Aviso'} en la línea {principal.linea}")
        v.bind('<Escape>', lambda e: self.cerrar())
        v.protocol('WM_DELETE_WINDOW', self.cerrar)
        escala = v.winfo_fpixels('1i') / 96
        normal = tkfont.nametofont('TkDefaultFont')
        negrita = normal.copy()
        negrita.configure(weight='bold')
        grande = normal.copy()
        grande.configure(weight='bold', size=normal.cget('size') + 4)
        v._fuentes = (negrita, grande)                      # que no las borre el recolector

        # --- encabezado: el gatito y el título
        cabeza = tk.Frame(v, background=ROSA_BARRA, padx=14, pady=10)
        cabeza.pack(fill='x')
        r = 24 * escala
        lienzo = tk.Canvas(cabeza, width=int(3.4 * r), height=int(2.6 * r), background=ROSA_BARRA,
                           highlightthickness=0)
        lienzo.pack(side='left')
        gatitos.dibujar_gato(lienzo, 1.5 * r, 1.4 * r, r, 'naranja' if hay_error else 'gris',
                             'triste' if hay_error else 'sorprendido')
        gatitos.dibujar_huella(lienzo, 3.0 * r, 2.2 * r, 0.22 * r, gatitos.CHAPETES)
        textos = tk.Frame(cabeza, background=ROSA_BARRA)
        textos.pack(side='left', fill='x', expand=True, padx=(10, 0))
        n_err = sum(1 for d in diags if d.es_error)
        n_av = len(diags) - n_err
        if hay_error:
            titulo = '¡Miau! Encontré ' + ('un error' if n_err == 1 else f'{n_err} errores')
        else:
            titulo = 'Miau… ' + ('un aviso' if n_av == 1 else f'{n_av} avisos')
        tk.Label(textos, text=titulo, font=grande, background=ROSA_BARRA,
                 foreground=COLOR_ERROR if hay_error else COLOR_AVISO).pack(anchor='w')
        tk.Label(textos, text=f'en la línea {principal.linea} del código fuente', background=ROSA_BARRA,
                 foreground=ROSA_TEXTO).pack(anchor='w')

        # --- un bloque por problema
        cuerpo = tk.Frame(v, background=ROSA_FONDO, padx=16, pady=8)
        cuerpo.pack(fill='both', expand=True)
        ancho_texto = int(560 * escala)
        tam = max(12, normal.metrics('linespace'))
        for i, d in enumerate(diags):
            if i:
                tk.Frame(cuerpo, height=1, background=ROSA_BORDE).pack(fill='x', pady=10)
            color = COLOR_ERROR if d.es_error else COLOR_AVISO
            tk.Label(cuerpo, image=insignia(v, tam, d.es_error, ROSA_FONDO), compound='left',
                     text=f"  {'Error' if d.es_error else 'Aviso'} {detalle.nombre_fase(d)} · línea {d.linea}, columna {d.columna}",
                     font=negrita, foreground=color, background=ROSA_FONDO).pack(anchor='w')
            tk.Label(cuerpo, text=d.mensaje, background=ROSA_FONDO, foreground=ROSA_TEXTO, justify='left',
                     wraplength=ancho_texto, font=negrita).pack(anchor='w', pady=(4, 6))
            self._fragmento(cuerpo, fuente, d, codigo)
            consejo = detalle.pista(d)
            if consejo:
                self._seccion(cuerpo, '🐾 Cómo arreglarlo', consejo, ROSA_TEXTO, negrita, ancho_texto)
            explicacion = detalle.explicacion(d)
            if explicacion:
                self._seccion(cuerpo, detalle.titulo_explicacion(d), explicacion, COLOR_TENUE, negrita,
                              ancho_texto)

        # --- botones
        pie = tk.Frame(v, background=ROSA_FONDO, padx=16, pady=10)
        pie.pack(fill='x')
        huellas = tk.Canvas(pie, width=int(60 * escala), height=int(22 * escala), background=ROSA_FONDO,
                            highlightthickness=0)
        huellas.pack(side='left')
        for k, (hx, hy) in enumerate(((10, 15), (28, 8), (46, 15))):
            gatitos.dibujar_huella(huellas, hx * escala, hy * escala, 5 * escala,
                                   (gatitos.CHAPETES, ROSA_BORDE)[k % 2])

        def ir():
            self.cerrar()
            al_ir(principal)

        def copiar():
            v.clipboard_clear()
            v.clipboard_append('\n\n'.join(detalle.texto_completo(fuente, d) for d in diags))
            boton_copiar.configure(text='¡Copiado! =^.^=')

        for texto, comando in (('Cerrar', self.cerrar), ('Copiar', copiar), ('Ir al código', ir)):
            boton = tk.Button(pie, text=texto, command=comando, background='#fbd3e0', activebackground='#fde4ec',
                              foreground=ROSA_TEXTO, relief='flat', padx=12, pady=3, cursor='hand2',
                              highlightthickness=1, highlightbackground=ROSA_BORDE)
            boton.pack(side='right', padx=(6, 0))
            if texto == 'Copiar':
                boton_copiar = boton
        v.bind('<Return>', lambda e: ir())
        v.resizable(False, False)
        v.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - v.winfo_reqwidth()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - v.winfo_reqheight()) // 3
        v.geometry(f'+{max(0, x)}+{max(0, y)}')
        v.focus_set()

    @staticmethod
    def _fragmento(padre, fuente: str, d: Diagnostico, codigo: tkfont.Font) -> None:
        lineas = detalle.fragmento(fuente, d)
        caja = tk.Frame(padre, background=ROSA_BORDE)
        caja.pack(fill='x', pady=(0, 8))
        t = tk.Text(caja, height=len(lineas), wrap='none', font=codigo, background='#ffffff',
                    foreground='#8a8f98', borderwidth=0, highlightthickness=0, padx=6, pady=4,
                    width=max(40, min(90, max(len(texto) for texto, _ in lineas) + 2)))
        t.pack(fill='x', padx=1, pady=1)
        color = COLOR_ERROR if d.es_error else COLOR_AVISO
        t.tag_configure('actual', foreground='#1f2328', background=FONDO_LENTE[d.es_error])
        t.tag_configure('marca', foreground=color)
        for k, (texto, tipo) in enumerate(lineas):
            t.insert('end', texto + ('\n' if k < len(lineas) - 1 else ''), tipo)
        t.configure(state='disabled')

    @staticmethod
    def _seccion(padre, titulo: str, texto: str, color: str, negrita, ancho: int) -> None:
        tk.Label(padre, text=titulo, font=negrita, background=ROSA_FONDO, foreground=ROSA_TEXTO).pack(anchor='w')
        tk.Label(padre, text=texto, background=ROSA_FONDO, foreground=color, justify='left',
                 wraplength=ancho).pack(anchor='w', pady=(0, 8))

    def cerrar(self) -> None:
        if self.ventana:
            try:
                self.ventana.destroy()
            except tk.TclError:
                pass
            self.ventana = None
