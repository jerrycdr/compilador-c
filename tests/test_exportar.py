"""Pruebas de la exportación a .exe (no necesitan PyInstaller: usan un motor de mentira)."""
import contextlib
import io
import os
import sys
import tempfile
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

import exportar_exe
import motor
from compilador.pipeline import preparar


class TestExportar(unittest.TestCase):
    def escribir(self, carpeta, nombre, contenido):
        ruta = os.path.join(carpeta, nombre)
        with open(ruta, 'wb') as f:
            f.write(contenido)
        return ruta

    def test_ida_y_vuelta(self):
        _, vm = preparar('int g = 4; int main(){ printf("g = %d\\n", g); return 0; }')
        p = motor.desempaquetar(b'MOTOR' + motor.empaquetar(vm.programa))
        self.assertEqual((p.codigo, p.cadenas, p.n_globales),
                         (vm.programa.codigo, vm.programa.cadenas, vm.programa.n_globales))

    def test_datos_ausentes_o_danados(self):
        for archivo in (b'', b'MOTOR sin programa', (999).to_bytes(8, 'little') + motor.MARCA,
                        b'{}' + (2).to_bytes(8, 'little') + motor.MARCA):
            with self.assertRaises(ValueError):
                motor.desempaquetar(archivo)

    def test_exporta_pegando_el_programa_al_motor(self):
        with tempfile.TemporaryDirectory() as d:
            c = self.escribir(d, 'a.c', b'int main(){ return 0; }')
            base = self.escribir(d, 'motor.bin', b'MOTOR')
            destino = os.path.join(d, 'a.exe')
            self.assertTrue(exportar_exe.exportar(c, destino, base))
            with open(destino, 'rb') as f:
                contenido = f.read()
            self.assertTrue(contenido.startswith(b'MOTOR'))
            motor.desempaquetar(contenido)

    def test_con_errores_no_crea_nada(self):
        with tempfile.TemporaryDirectory() as d:
            c = self.escribir(d, 'mal.c', b'int main(){ return z; }')
            destino = os.path.join(d, 'mal.exe')
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertFalse(exportar_exe.exportar(c, destino))
            self.assertFalse(os.path.exists(destino))


if __name__ == '__main__':
    unittest.main()
