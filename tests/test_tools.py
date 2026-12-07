from __future__ import annotations

import importlib.util
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = REPO_ROOT / "tools"


def cargar_modulo(nombre: str, ruta: Path):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    assert spec is not None and spec.loader is not None
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


class TestConvertirMD(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mod = cargar_modulo(
            "convertir_md", TOOLS_DIR / "convertir-md" / "convertir_md.py"
        )

    def test_censura_acentos_y_orden_invertido(self) -> None:
        patrones = self.mod.construir_patrones_censura(["Sofía Peña", "Martín Núñez"])
        texto = (
            "Autor: Sofia Pena y Nunez, Martin. "
            "También aparece Peña, Sofía en la portada."
        )
        resultado = self.mod.aplicar_privacidad(texto, patrones)
        self.assertEqual(
            resultado,
            "Autor: [ELIMINADO] y [ELIMINADO]. También aparece [ELIMINADO] en la portada.",
        )

    def test_sin_nombres_no_altera_texto(self) -> None:
        patrones = self.mod.construir_patrones_censura([])
        texto = "Documento público sin censura."
        self.assertEqual(self.mod.aplicar_privacidad(texto, patrones), texto)

    def test_carga_archivo_redact_names(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            archivo = Path(tmp) / "redact_names.txt"
            archivo.write_text(
                "# Comentario\n\nAna Torres\nCarlos Mendoza\nAna Torres\n",
                encoding="utf-8",
            )
            nombres = self.mod.resolver_nombres_a_censurar(
                redact_file=str(archivo),
                redact_cli=["Lucía Vega"],
            )
            self.assertEqual(nombres, ["Ana Torres", "Carlos Mendoza", "Lucía Vega"])

            vacio = self.mod.resolver_nombres_a_censurar(
                redact_file=str(archivo),
                no_redact=True,
            )
            self.assertEqual(vacio, [])


class TestUnirPDFs(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mod = cargar_modulo("unir_pdfs", TOOLS_DIR / "unir-pdfs" / "unir_pdfs.py")

    def test_ordenamiento_natural(self) -> None:
        archivos = ["cap_10.pdf", "cap_2.pdf", "cap_1.pdf", "Anexo_12.pdf", "anexo_3.pdf"]
        ordenados = sorted(archivos, key=self.mod.clave_ordenamiento_natural)
        self.assertEqual(
            ordenados,
            ["anexo_3.pdf", "Anexo_12.pdf", "cap_1.pdf", "cap_2.pdf", "cap_10.pdf"],
        )

    def test_ruta_unica_sin_sobrescritura(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            primera = self.mod.obtener_ruta_unica(tmp, "Docs_Merge", ".pdf")
            self.assertTrue(primera.endswith("Docs_Merge.pdf"))
            Path(primera).write_bytes(b"")

            segunda = self.mod.obtener_ruta_unica(tmp, "Docs_Merge", ".pdf")
            self.assertTrue(segunda.endswith("Docs_Merge_1.pdf"))


class TestAnalizarYRenombrarPDF(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.analizar = cargar_modulo(
            "analizar_pdf", TOOLS_DIR / "analizar-pdf" / "analizar_pdf.py"
        )
        cls.renombrar = cargar_modulo(
            "renombrador_pdfs", TOOLS_DIR / "renombrador-pdf" / "renombrador_pdfs.py"
        )

    def test_analizar_recolectar_y_ruta_unica(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pdf1 = Path(tmp) / "paper.pdf"
            txt1 = Path(tmp) / "notas.txt"
            pdf1.write_bytes(b"%PDF-1.4")
            txt1.write_text("hola", encoding="utf-8")

            encontrados = self.analizar.recolectar_pdfs([tmp])
            self.assertEqual(len(encontrados), 1)
            self.assertEqual(Path(encontrados[0]).name, "paper.pdf")

            salida = self.analizar.obtener_ruta_salida_unica(str(pdf1))
            self.assertTrue(salida.endswith("paper_contexto.md"))

    def test_renombrador_sanitizar_y_recolectar(self) -> None:
        self.assertEqual(
            self.renombrar.sanitizar_nombre('`Vaswani2017_Attention?.pdf`'),
            "Vaswani2017_Attention",
        )
        with tempfile.TemporaryDirectory() as tmp:
            sub = Path(tmp) / "Articulos"
            sub.mkdir()
            pdf = sub / "doc.pdf"
            pdf.write_bytes(b"%PDF-1.4")

            grupos = self.renombrar.recolectar_objetivos([str(sub)])
            self.assertEqual(len(grupos), 1)
            carpeta_salida = next(iter(grupos.keys()))
            self.assertTrue(carpeta_salida.endswith("Articulos_Renombrados"))


class TestCLIHigieneYPortabilidad(unittest.TestCase):
    def test_help_todos_los_scripts(self) -> None:
        scripts = [
            TOOLS_DIR / "analizar-pdf" / "analizar_pdf.py",
            TOOLS_DIR / "convertir-md" / "convertir_md.py",
            TOOLS_DIR / "renombrador-pdf" / "renombrador_pdfs.py",
            TOOLS_DIR / "unir-pdfs" / "unir_pdfs.py",
        ]
        for script in scripts:
            with self.subTest(script=script.name):
                proc = subprocess.run(
                    [sys.executable, str(script), "--help"],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(proc.returncode, 0, msg=proc.stderr)
                self.assertIn("usage:", proc.stdout.lower())

    def test_sin_secretos_ni_rutas_personales(self) -> None:
        extensiones_texto = {".py", ".bat", ".toml", ".txt", ".md", ".yml", ".yaml", ".example"}
        patron_api_key = re.compile(r"AIza[0-9A-Za-z\-_]{20,}")

        for ruta in REPO_ROOT.rglob("*"):
            if not ruta.is_file():
                continue
            if any(part in {".git", ".venv", "__pycache__"} for part in ruta.parts):
                continue
            self.assertNotEqual(ruta.name, ".env", msg=f"Archivo .env detectado: {ruta}")
            self.assertNotEqual(
                ruta.name, "redact_names.txt", msg=f"Lista personal detectada: {ruta}"
            )
            if ruta.suffix.lower() not in extensiones_texto:
                continue
            if ruta.resolve() == Path(__file__).resolve():
                continue
            contenido = ruta.read_text(encoding="utf-8", errors="ignore")
            self.assertNotIn("C:\\Tools", contenido, msg=f"Ruta fija en {ruta}")
            self.assertNotIn("py -3.14", contenido, msg=f"Versión fija de Python en {ruta}")
            self.assertIsNone(
                patron_api_key.search(contenido),
                msg=f"Posible API key real detectada en {ruta}",
            )


if __name__ == "__main__":
    unittest.main()
