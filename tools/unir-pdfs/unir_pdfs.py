from __future__ import annotations

import argparse
import os
import re
import sys
import tempfile
from pathlib import Path

WORD_PDF_FORMAT = 17
PPT_PDF_FORMAT = 32
EXTENSIONES_SOPORTADAS = {".pdf", ".doc", ".docx", ".ppt", ".pptx", ".md"}


def configurar_consola() -> None:
    if os.name == "nt":
        os.system("chcp 65001 > nul")
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def soporta_win32com() -> bool:
    if os.name != "nt":
        return False
    try:
        import win32com.client  # noqa: F401
        return True
    except ImportError:
        return False


def soporta_markdown() -> bool:
    try:
        import markdown  # noqa: F401
        return True
    except ImportError:
        return False


def convertir_a_pdf(ruta_origen: str) -> str | None:
    if not soporta_win32com():
        return None

    import win32com.client

    ruta_absoluta = os.path.abspath(ruta_origen)
    ext = os.path.splitext(ruta_absoluta)[1].lower()

    fd, ruta_temp = tempfile.mkstemp(suffix=".pdf")
    os.close(fd)

    try:
        if ext in (".doc", ".docx"):
            print(f"  [Word] Convirtiendo a PDF: {os.path.basename(ruta_absoluta)}")
            word = None
            doc = None
            try:
                word = win32com.client.DispatchEx("Word.Application")
                word.Visible = False
                word.DisplayAlerts = 0
                doc = word.Documents.Open(ruta_absoluta, ReadOnly=True)
                doc.SaveAs(ruta_temp, FileFormat=WORD_PDF_FORMAT)
            finally:
                if doc is not None:
                    try:
                        doc.Close(False)
                    except Exception:
                        pass
                if word is not None:
                    try:
                        word.Quit()
                    except Exception:
                        pass

        elif ext in (".ppt", ".pptx"):
            print(f"  [PPT] Convirtiendo a PDF: {os.path.basename(ruta_absoluta)}")
            ppt_app = None
            ppt = None
            try:
                ppt_app = win32com.client.DispatchEx("Powerpoint.Application")
                ppt = ppt_app.Presentations.Open(
                    ruta_absoluta, ReadOnly=True, WithWindow=False
                )
                ppt.SaveAs(ruta_temp, PPT_PDF_FORMAT)
            finally:
                if ppt is not None:
                    try:
                        ppt.Close()
                    except Exception:
                        pass
                if ppt_app is not None:
                    try:
                        ppt_app.Quit()
                    except Exception:
                        pass

        elif ext == ".md" and soporta_markdown():
            import markdown

            print(f"  [MD] Convirtiendo a PDF: {os.path.basename(ruta_absoluta)}")
            with open(ruta_absoluta, "r", encoding="utf-8") as f:
                html_texto = markdown.markdown(f.read())

            fd_html, ruta_html = tempfile.mkstemp(suffix=".html")
            os.close(fd_html)
            word = None
            doc = None
            try:
                with open(ruta_html, "w", encoding="utf-8") as f:
                    f.write(html_texto)

                word = win32com.client.DispatchEx("Word.Application")
                word.Visible = False
                word.DisplayAlerts = 0
                doc = word.Documents.Open(ruta_html, ReadOnly=True)
                doc.SaveAs(ruta_temp, FileFormat=WORD_PDF_FORMAT)
            finally:
                if doc is not None:
                    try:
                        doc.Close(False)
                    except Exception:
                        pass
                if word is not None:
                    try:
                        word.Quit()
                    except Exception:
                        pass
                if os.path.exists(ruta_html):
                    try:
                        os.remove(ruta_html)
                    except OSError:
                        pass
        else:
            if os.path.exists(ruta_temp):
                os.remove(ruta_temp)
            return None

        return ruta_temp
    except Exception as exc:
        print(f"  [ERROR] Fallo al convertir {os.path.basename(ruta_absoluta)}: {exc}")
        if os.path.exists(ruta_temp):
            try:
                os.remove(ruta_temp)
            except OSError:
                pass
        return None


def clave_ordenamiento_natural(ruta: str) -> list[int | str]:
    """Ordena numéricamente de forma humana (ej. cap_2.pdf antes de cap_10.pdf)."""
    nombre_archivo = os.path.basename(ruta)
    return [
        int(texto) if texto.isdigit() else texto.lower()
        for texto in re.split(r"(\d+)", nombre_archivo)
    ]


def obtener_ruta_unica(
    directorio: str,
    nombre_base: str = "Docs_Merge",
    ext: str = ".pdf",
) -> str:
    """Genera una ruta de salida sin sobrescribir archivos existentes."""
    candidato = os.path.join(directorio, f"{nombre_base}{ext}")
    contador = 1
    while os.path.exists(candidato):
        candidato = os.path.join(directorio, f"{nombre_base}_{contador}{ext}")
        contador += 1
    return candidato


def calcular_directorio_salida(primer_argumento: str) -> str:
    """Ubica el PDF resultante en el directorio padre (/raiz/carpeta/Archivos => /raiz/Docs_Merge.pdf)."""
    ruta_abs = os.path.abspath(primer_argumento.rstrip("\\/"))
    carpeta_contenedora = os.path.dirname(ruta_abs) if os.path.isfile(ruta_abs) else ruta_abs
    directorio_padre = os.path.dirname(carpeta_contenedora)
    return directorio_padre if directorio_padre else carpeta_contenedora


def procesar_archivos(
    rutas: list[str],
    nombre_base_salida: str = "Docs_Merge",
) -> tuple[list[str], list[str]]:
    lista_archivos: list[str] = []
    for ruta in rutas:
        ruta_abs = os.path.abspath(ruta.rstrip("\\/"))
        if os.path.isdir(ruta_abs):
            lista_archivos.extend(
                os.path.join(ruta_abs, f) for f in os.listdir(ruta_abs)
            )
        elif os.path.isfile(ruta_abs):
            lista_archivos.append(ruta_abs)

    lista_archivos.sort(key=clave_ordenamiento_natural)

    pdfs_finales: list[str] = []
    temporales: list[str] = []
    has_win32 = soporta_win32com()
    has_markdown = soporta_markdown()
    patron_salida = re.compile(
        rf"^{re.escape(nombre_base_salida)}(_\d+)?\.pdf$",
        re.IGNORECASE,
    )

    print("\n========================================")
    print(" INICIANDO PROCESO DE UNIÓN")
    print("========================================\n")

    for archivo in lista_archivos:
        nombre_base = os.path.basename(archivo)
        ext = os.path.splitext(nombre_base)[1].lower()
        if ext not in EXTENSIONES_SOPORTADAS:
            continue
        if patron_salida.match(nombre_base):
            continue

        if ext == ".pdf":
            print(f"[PDF] Listo para unir: {nombre_base}")
            pdfs_finales.append(archivo)
        else:
            if not has_win32:
                print(
                    f"[OMITIDO] Se ignoró '{nombre_base}' "
                    "(la conversión Office/MD requiere Windows + pywin32 + Microsoft Office)"
                )
                continue
            if ext == ".md" and not has_markdown:
                print(f"[OMITIDO] Se ignoró '{nombre_base}' (falta el paquete 'markdown')")
                continue

            pdf_temp = convertir_a_pdf(archivo)
            if pdf_temp:
                pdfs_finales.append(pdf_temp)
                temporales.append(pdf_temp)

    return pdfs_finales, temporales


def ensamblar_pdfs(pdfs: list[str], ruta_salida: str) -> None:
    import pymupdf as fitz

    Path(ruta_salida).parent.mkdir(parents=True, exist_ok=True)
    doc_final = fitz.open()
    try:
        for pdf in pdfs:
            try:
                doc_actual = fitz.open(pdf)
                try:
                    doc_final.insert_pdf(doc_actual)
                finally:
                    doc_actual.close()
            except Exception as exc:
                print(f"[ERROR] No se pudo adjuntar {pdf}: {exc}")

        doc_final.save(ruta_salida)
    finally:
        doc_final.close()


def crear_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="unir-pdfs",
        description=(
            "Fusiona múltiples archivos PDF (y en Windows también Word, PowerPoint y Markdown) "
            "en un único documento PDF ordenado naturalmente."
        ),
    )
    parser.add_argument(
        "paths",
        nargs="+",
        help="Uno o más archivos o carpetas a fusionar.",
    )
    parser.add_argument(
        "-o",
        "--output",
        default=None,
        help="Ruta exacta del archivo PDF de salida (sobrescribe el cálculo automático de carpeta padre).",
    )
    parser.add_argument(
        "--name",
        default="Docs_Merge",
        help="Nombre base del PDF resultante cuando no se usa --output (por defecto 'Docs_Merge').",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    configurar_consola()
    parser = crear_parser()
    args = parser.parse_args(argv)

    try:
        import pymupdf  # noqa: F401
    except ImportError:
        print(
            "[ERROR] Falta la dependencia 'pymupdf'. "
            "Instala con: pip install -r requirements.txt"
        )
        return 1

    if args.output:
        ruta_salida = os.path.abspath(args.output)
        nombre_base_salida = Path(ruta_salida).stem
    else:
        dir_salida = calcular_directorio_salida(args.paths[0])
        ruta_salida = obtener_ruta_unica(dir_salida, args.name, ".pdf")
        nombre_base_salida = args.name

    pdfs, temporales = procesar_archivos(
        args.paths,
        nombre_base_salida=nombre_base_salida,
    )

    try:
        if pdfs:
            print("\nEnsamblando documento final...")
            ensamblar_pdfs(pdfs, ruta_salida)
            print("\n========================================")
            print("ÉXITO: Documento guardado como:")
            print(ruta_salida)
            print("========================================")
            return 0

        print("\nNo se detectaron archivos válidos para procesar.")
        return 1
    finally:
        for temp in temporales:
            try:
                os.remove(temp)
            except OSError:
                pass


if __name__ == "__main__":
    sys.exit(main())
