from __future__ import annotations

import csv
import importlib.util
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = REPO_ROOT / "tools"

try:
    import pymupdf as fitz

    HAS_FITZ = True
except ImportError:
    HAS_FITZ = False


def cargar_modulo(nombre: str, ruta: Path):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    assert spec is not None and spec.loader is not None
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def crear_pdf_prueba(ruta: Path, paginas: list[str], toc: list[list] | None = None) -> None:
    doc = fitz.open()
    try:
        for texto in paginas:
            page = doc.new_page()
            if texto:
                page.insert_text((72, 72), texto)
        if toc:
            doc.set_toc(toc)
        doc.save(str(ruta))
    finally:
        doc.close()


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

    def test_censura_pii_opcional(self) -> None:
        texto = "Contacto: persona@ejemplo.edu | Tel: +593 99 123 4567 | ID: 0701234567"
        sin_pii = self.mod.aplicar_privacidad(texto, [], redact_pii=False)
        self.assertEqual(sin_pii, texto)

        con_pii = self.mod.aplicar_privacidad(texto, [], redact_pii=True)
        self.assertIn("[CORREO_ELIMINADO]", con_pii)
        self.assertIn("[ID_ELIMINADO]", con_pii)
        self.assertIn("[TELEFONO_ELIMINADO]", con_pii)
        self.assertNotIn("persona@ejemplo.edu", con_pii)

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

    @unittest.skipUnless(HAS_FITZ, "Requiere PyMuPDF")
    def test_ensamblar_con_bookmarks_e_imagen(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            pdf1 = tmp_path / "01_intro.pdf"
            pdf2 = tmp_path / "02_desarrollo.pdf"
            crear_pdf_prueba(pdf1, ["Pagina 1", "Pagina 2"])
            crear_pdf_prueba(pdf2, ["Pagina 3"])

            # Crear imagen PNG simple con PyMuPDF
            pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 100, 100), False)
            pix.set_rect(pix.irect, (200, 220, 255))
            img_path = tmp_path / "03_figura.png"
            pix.save(str(img_path))

            img_pdf = self.mod.convertir_imagen_a_pdf(str(img_path))
            self.assertIsNotNone(img_pdf)
            salida = tmp_path / "unido.pdf"
            try:
                self.mod.ensamblar_pdfs(
                    [(str(pdf1), "01_intro"), (str(pdf2), "02_desarrollo"), (img_pdf, "03_figura")],
                    str(salida),
                    agregar_bookmarks=True,
                )
            finally:
                if img_pdf and Path(img_pdf).exists():
                    Path(img_pdf).unlink()

            doc = fitz.open(str(salida))
            try:
                self.assertEqual(len(doc), 4)
                toc = doc.get_toc()
                self.assertEqual([t[1] for t in toc], ["01_intro", "02_desarrollo", "03_figura"])
                self.assertEqual([t[2] for t in toc], [1, 3, 4])
            finally:
                doc.close()


class TestAnalizarYRenombrarPDF(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.analizar = cargar_modulo(
            "analizar_pdf", TOOLS_DIR / "analizar-pdf" / "analizar_pdf.py"
        )
        cls.renombrar = cargar_modulo(
            "renombrador_pdfs", TOOLS_DIR / "renombrador-pdf" / "renombrador_pdfs.py"
        )

    def test_analizar_rangos_llamadas_y_resume(self) -> None:
        ini, fin, llamadas = self.analizar.calcular_rango_y_llamadas(
            total_paginas=10,
            from_page=2,
            to_page=8,
            paginas_por_bloque=3,
            ultima_reanudada=0,
        )
        self.assertEqual((ini, fin, llamadas), (2, 8, 3))

        with tempfile.TemporaryDirectory() as tmp:
            md_parcial = Path(tmp) / "doc_contexto.md"
            md_parcial.write_text(
                "--- [Página 1] ---\nhola\n--- [Página 6] ---\nmundo",
                encoding="utf-8",
            )
            ultima = self.analizar.detectar_ultima_pagina_procesada(md_parcial)
            self.assertEqual(ultima, 6)
            ini2, fin2, llamadas2 = self.analizar.calcular_rango_y_llamadas(
                total_paginas=10,
                from_page=None,
                to_page=None,
                paginas_por_bloque=3,
                ultima_reanudada=ultima,
            )
            self.assertEqual((ini2, fin2, llamadas2), (7, 10, 2))

    def test_renombrador_sanitizar_formatos_y_manifest(self) -> None:
        self.assertEqual(
            self.renombrar.sanitizar_nombre('`Vaswani2017_Attention?.pdf`'),
            "Vaswani2017_Attention",
        )
        prompt = self.renombrar.construir_prompt_nombre("Año_Apellido_Tema", texto="Demo")
        self.assertIn("2017_Vaswani_AttentionIsAllYouNeed", prompt)

        with tempfile.TemporaryDirectory() as tmp:
            ruta_csv = self.renombrar.escribir_manifest_csv(
                tmp,
                [
                    {
                        "original": "doc1.pdf",
                        "renombrado": "Vaswani2017_Attention.pdf",
                        "modo": "texto",
                        "estado": "copiado",
                    }
                ],
            )
            with open(ruta_csv, "r", encoding="utf-8-sig") as f:
                filas = list(csv.DictReader(f))
            self.assertEqual(len(filas), 1)
            self.assertEqual(filas[0]["renombrado"], "Vaswani2017_Attention.pdf")

    @unittest.skipUnless(HAS_FITZ, "Requiere PyMuPDF")
    def test_renombrador_fallback_bytes_primera_pagina(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "escaneado.pdf"
            crear_pdf_prueba(pdf, ["", "Segunda"])
            texto = self.renombrar.extraer_texto_inicial(str(pdf), max_paginas=1)
            self.assertEqual(texto.strip(), "")
            mini_bytes = self.renombrar.extraer_primera_pagina_pdf_bytes(str(pdf))
            self.assertIsNotNone(mini_bytes)
            self.assertTrue(mini_bytes.startswith(b"%PDF"))


class TestDividirYComprimirPDF(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dividir = cargar_modulo(
            "dividir_pdf", TOOLS_DIR / "dividir-pdf" / "dividir_pdf.py"
        )
        cls.comprimir = cargar_modulo(
            "comprimir_pdf", TOOLS_DIR / "comprimir-pdf" / "comprimir_pdf.py"
        )

    def test_parseo_rangos_dividir(self) -> None:
        self.assertEqual(
            self.dividir.parsear_rangos("1-3, 5, 7-9", total_paginas=10),
            [(1, 3), (5, 5), (7, 9)],
        )
        self.assertEqual(
            self.dividir.calcular_rangos_cada_n(total_paginas=7, cada_n=3),
            [(1, 3), (4, 6), (7, 7)],
        )

    @unittest.skipUnless(HAS_FITZ, "Requiere PyMuPDF")
    def test_dividir_por_rangos_y_bookmarks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            pdf = tmp_path / "manual.pdf"
            crear_pdf_prueba(
                pdf,
                ["Cap 1 A", "Cap 1 B", "Cap 2 A", "Cap 2 B"],
                toc=[[1, "Capitulo 1", 1], [1, "Capitulo 2", 3]],
            )

            out_rangos = tmp_path / "out_rangos"
            archivos = self.dividir.dividir_pdf(
                str(pdf), ranges_spec="1-2,3-4", output_dir=str(out_rangos)
            )
            self.assertEqual(len(archivos), 2)

            out_bm = tmp_path / "out_bm"
            archivos_bm = self.dividir.dividir_pdf(
                str(pdf), by_bookmarks=True, output_dir=str(out_bm)
            )
            self.assertEqual(len(archivos_bm), 2)
            self.assertTrue(any("Capitulo_1" in a for a in archivos_bm))
            self.assertTrue(any("Capitulo_2" in a for a in archivos_bm))

    @unittest.skipUnless(HAS_FITZ, "Requiere PyMuPDF")
    def test_comprimir_pdf_genera_salida(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            pdf = tmp_path / "pesado.pdf"
            crear_pdf_prueba(pdf, ["Contenido repetido " * 200, "Mas texto " * 200])

            ruta_out, orig, final = self.comprimir.comprimir_pdf(
                str(pdf), nivel="equilibrado"
            )
            self.assertTrue(Path(ruta_out).is_file())
            self.assertGreater(orig, 0)
            self.assertGreater(final, 0)


class TestCLIHigieneYPortabilidad(unittest.TestCase):
    def test_help_todos_los_scripts(self) -> None:
        scripts = [
            TOOLS_DIR / "analizar-pdf" / "analizar_pdf.py",
            TOOLS_DIR / "comprimir-pdf" / "comprimir_pdf.py",
            TOOLS_DIR / "convertir-md" / "convertir_md.py",
            TOOLS_DIR / "dividir-pdf" / "dividir_pdf.py",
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

    def test_sin_secretos_rutas_personales_ni_pypdf(self) -> None:
        extensiones_texto = {".py", ".bat", ".toml", ".txt", ".md", ".yml", ".yaml", ".example"}
        patron_api_key = re.compile(r"AIza[0-9A-Za-z\-_]{20,}")

        for ruta in REPO_ROOT.rglob("*"):
            if not ruta.is_file():
                continue
            if any(part in {".git", ".venv", "__pycache__", "build", "dist"} or part.endswith(".egg-info") for part in ruta.parts):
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
            self.assertNotIn("from pypdf", contenido, msg=f"Dependencia pypdf residual en {ruta}")
            self.assertIsNone(
                patron_api_key.search(contenido),
                msg=f"Posible API key real detectada en {ruta}",
            )


if __name__ == "__main__":
    unittest.main()
