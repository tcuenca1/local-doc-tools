from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

WORD_PDF_FORMAT = 17
PPT_PDF_FORMAT = 32
EXTENSIONES_IMAGEN = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
EXTENSIONES_OFFICE = {".doc", ".docx", ".ppt", ".pptx"}
EXTENSIONES_SOPORTADAS = {".pdf", ".md"} | EXTENSIONES_OFFICE | EXTENSIONES_IMAGEN


def configurar_consola() -> None:
    if os.name == "nt":
        os.system("chcp 65001 > nul")
        os.system("")
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def elegir_opcion_flechas(
    titulo: str,
    opciones: list[str],
    indice_inicial: int = 0,
) -> int:
    """Selector interactivo con flechas ↑/↓ y Enter sin dependencias externas."""
    if not opciones:
        return -1
    if not sys.stdin.isatty():
        return indice_inicial

    idx = max(0, min(indice_inicial, len(opciones) - 1))
    print(f"\n{titulo} (usa ↑/↓ y presiona Enter):")

    def _dibujar(primera_vez: bool) -> None:
        if not primera_vez:
            sys.stdout.write(f"\x1b[{len(opciones)}A")
        for i, texto in enumerate(opciones):
            prefijo = "  ▶ " if i == idx else "    "
            sys.stdout.write(f"\r\x1b[2K{prefijo}{texto}\n")
        sys.stdout.flush()

    _dibujar(primera_vez=True)

    try:
        if os.name == "nt":
            import msvcrt

            while True:
                tecla = msvcrt.getwch()
                if tecla in ("\x00", "\xe0"):
                    especial = msvcrt.getwch()
                    if especial == "H":
                        idx = (idx - 1) % len(opciones)
                        _dibujar(primera_vez=False)
                    elif especial == "P":
                        idx = (idx + 1) % len(opciones)
                        _dibujar(primera_vez=False)
                elif tecla in ("\r", "\n"):
                    return idx
                elif tecla == "\x03":
                    raise KeyboardInterrupt
        else:
            import termios
            import tty

            fd = sys.stdin.fileno()
            viejo = termios.tcgetattr(fd)
            try:
                tty.setraw(fd)
                while True:
                    ch = sys.stdin.read(1)
                    if ch == "\x1b":
                        seq = sys.stdin.read(2)
                        if seq == "[A":
                            idx = (idx - 1) % len(opciones)
                            _dibujar(primera_vez=False)
                        elif seq == "[B":
                            idx = (idx + 1) % len(opciones)
                            _dibujar(primera_vez=False)
                    elif ch in ("\r", "\n"):
                        return idx
                    elif ch == "\x03":
                        raise KeyboardInterrupt
            finally:
                termios.tcsetattr(fd, termios.TCSADRAIN, viejo)
    except Exception:
        return idx


def soporta_win32com() -> bool:
    if os.name != "nt":
        return False
    try:
        import win32com.client  # noqa: F401
        return True
    except ImportError:
        return False


def buscar_libreoffice() -> str | None:
    return shutil.which("soffice") or shutil.which("libreoffice")


def soporta_markdown() -> bool:
    try:
        import markdown  # noqa: F401
        return True
    except ImportError:
        return False


def convertir_imagen_a_pdf(ruta_imagen: str) -> str | None:
    """Convierte una imagen (.png, .jpg, .webp, etc.) a un PDF temporal con PyMuPDF."""
    import pymupdf as fitz

    fd, ruta_temp = tempfile.mkstemp(suffix=".pdf")
    os.close(fd)
    try:
        print(f"  [IMG] Convirtiendo a PDF: {os.path.basename(ruta_imagen)}")
        img_doc = fitz.open(ruta_imagen)
        try:
            pdf_bytes = img_doc.convert_to_pdf()
        finally:
            img_doc.close()
        with open(ruta_temp, "wb") as f:
            f.write(pdf_bytes)
        return ruta_temp
    except Exception as exc:
        print(f"  [ERROR] Fallo al convertir imagen {os.path.basename(ruta_imagen)}: {exc}")
        if os.path.exists(ruta_temp):
            try:
                os.remove(ruta_temp)
            except OSError:
                pass
        return None


def convertir_con_libreoffice(ruta_origen: str, soffice_bin: str) -> str | None:
    """Fallback multiplataforma para convertir documentos Office/HTML con LibreOffice headless."""
    tmp_dir = tempfile.mkdtemp(prefix="unir_pdfs_lo_")
    try:
        print(f"  [LibreOffice] Convirtiendo a PDF: {os.path.basename(ruta_origen)}")
        proc = subprocess.run(
            [soffice_bin, "--headless", "--convert-to", "pdf", "--outdir", tmp_dir, ruta_origen],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            print(f"  [ERROR] LibreOffice devolvió código {proc.returncode}: {proc.stderr.strip()}")
            return None

        pdfs_generados = [f for f in os.listdir(tmp_dir) if f.lower().endswith(".pdf")]
        if not pdfs_generados:
            return None

        fd, ruta_temp = tempfile.mkstemp(suffix=".pdf")
        os.close(fd)
        shutil.copy2(os.path.join(tmp_dir, pdfs_generados[0]), ruta_temp)
        return ruta_temp
    except Exception as exc:
        print(f"  [ERROR] Fallo LibreOffice en {os.path.basename(ruta_origen)}: {exc}")
        return None
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def convertir_a_pdf(ruta_origen: str) -> str | None:
    ruta_absoluta = os.path.abspath(ruta_origen)
    ext = os.path.splitext(ruta_absoluta)[1].lower()

    if ext in EXTENSIONES_IMAGEN:
        return convertir_imagen_a_pdf(ruta_absoluta)

    has_win32 = soporta_win32com()
    soffice_bin = buscar_libreoffice()

    if ext == ".md":
        if not soporta_markdown():
            return None
        import markdown

        with open(ruta_absoluta, "r", encoding="utf-8") as f:
            html_texto = markdown.markdown(f.read())

        fd_html, ruta_html = tempfile.mkstemp(suffix=".html")
        os.close(fd_html)
        try:
            with open(ruta_html, "w", encoding="utf-8") as f:
                f.write(html_texto)
            if has_win32:
                return _convertir_con_win32com(ruta_html, ".docx", etiqueta="MD", nombre_visible=os.path.basename(ruta_absoluta))
            if soffice_bin:
                return convertir_con_libreoffice(ruta_html, soffice_bin)
            return None
        finally:
            if os.path.exists(ruta_html):
                try:
                    os.remove(ruta_html)
                except OSError:
                    pass

    if ext in EXTENSIONES_OFFICE:
        if has_win32:
            return _convertir_con_win32com(ruta_absoluta, ext)
        if soffice_bin:
            return convertir_con_libreoffice(ruta_absoluta, soffice_bin)
        return None

    return None


def _convertir_con_win32com(
    ruta_absoluta: str,
    ext: str,
    etiqueta: str | None = None,
    nombre_visible: str | None = None,
) -> str | None:
    import win32com.client

    fd, ruta_temp = tempfile.mkstemp(suffix=".pdf")
    os.close(fd)
    nombre_mostrar = nombre_visible or os.path.basename(ruta_absoluta)

    try:
        if ext in (".doc", ".docx"):
            print(f"  [{etiqueta or 'Word'}] Convirtiendo a PDF: {nombre_mostrar}")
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
            print(f"  [{etiqueta or 'PPT'}] Convirtiendo a PDF: {nombre_mostrar}")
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
        else:
            if os.path.exists(ruta_temp):
                os.remove(ruta_temp)
            return None

        return ruta_temp
    except Exception as exc:
        print(f"  [ERROR] Fallo al convertir {nombre_mostrar}: {exc}")
        if os.path.exists(ruta_temp):
            try:
                os.remove(ruta_temp)
            except OSError:
                pass
        return None


def clave_ordenamiento_natural(ruta: str) -> list[int | str]:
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
    candidato = os.path.join(directorio, f"{nombre_base}{ext}")
    contador = 1
    while os.path.exists(candidato):
        candidato = os.path.join(directorio, f"{nombre_base}_{contador}{ext}")
        contador += 1
    return candidato


def calcular_directorio_salida(primer_argumento: str) -> str:
    ruta_abs = os.path.abspath(primer_argumento.rstrip("\\/"))
    carpeta_contenedora = os.path.dirname(ruta_abs) if os.path.isfile(ruta_abs) else ruta_abs
    directorio_padre = os.path.dirname(carpeta_contenedora)
    return directorio_padre if directorio_padre else carpeta_contenedora


def recolectar_candidatos(rutas: list[str], nombre_base_salida: str = "Docs_Merge") -> list[str]:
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
    patron_salida = re.compile(
        rf"^{re.escape(nombre_base_salida)}(_\d+)?\.pdf$",
        re.IGNORECASE,
    )
    filtrados: list[str] = []
    for archivo in lista_archivos:
        nombre_base = os.path.basename(archivo)
        ext = os.path.splitext(nombre_base)[1].lower()
        if ext not in EXTENSIONES_SOPORTADAS:
            continue
        if patron_salida.match(nombre_base):
            continue
        filtrados.append(archivo)
    return filtrados


def procesar_archivos(
    rutas: list[str],
    nombre_base_salida: str = "Docs_Merge",
) -> tuple[list[tuple[str, str]], list[str]]:
    """Devuelve lista de tuplas (ruta_pdf_a_unir, titulo_bookmark) y lista de temporales."""
    candidatos = recolectar_candidatos(rutas, nombre_base_salida=nombre_base_salida)
    entradas_finales: list[tuple[str, str]] = []
    temporales: list[str] = []
    has_office = soporta_win32com() or (buscar_libreoffice() is not None)
    has_markdown = soporta_markdown()

    print("\n========================================")
    print(" INICIANDO PROCESO DE UNIÓN")
    print("========================================\n")

    for archivo in candidatos:
        nombre_base = os.path.basename(archivo)
        titulo_bookmark = Path(nombre_base).stem
        ext = os.path.splitext(nombre_base)[1].lower()

        if ext == ".pdf":
            print(f"[PDF] Listo para unir: {nombre_base}")
            entradas_finales.append((archivo, titulo_bookmark))
        elif ext in EXTENSIONES_IMAGEN:
            pdf_temp = convertir_imagen_a_pdf(archivo)
            if pdf_temp:
                entradas_finales.append((pdf_temp, titulo_bookmark))
                temporales.append(pdf_temp)
        else:
            if not has_office:
                print(
                    f"[OMITIDO] Se ignoró '{nombre_base}' "
                    "(requiere Microsoft Office en Windows o LibreOffice en PATH)"
                )
                continue
            if ext == ".md" and not has_markdown:
                print(f"[OMITIDO] Se ignoró '{nombre_base}' (falta el paquete 'markdown')")
                continue

            pdf_temp = convertir_a_pdf(archivo)
            if pdf_temp:
                entradas_finales.append((pdf_temp, titulo_bookmark))
                temporales.append(pdf_temp)

    return entradas_finales, temporales


def ensamblar_pdfs(
    entradas: list[tuple[str, str]],
    ruta_salida: str,
    agregar_bookmarks: bool = True,
) -> None:
    import pymupdf as fitz

    Path(ruta_salida).parent.mkdir(parents=True, exist_ok=True)
    doc_final = fitz.open()
    toc: list[list] = []
    try:
        for pdf, titulo in entradas:
            try:
                pagina_inicio_1based = len(doc_final) + 1
                doc_actual = fitz.open(pdf)
                try:
                    if len(doc_actual) == 0:
                        continue
                    doc_final.insert_pdf(doc_actual)
                    if agregar_bookmarks:
                        toc.append([1, titulo, pagina_inicio_1based])
                finally:
                    doc_actual.close()
            except Exception as exc:
                print(f"[ERROR] No se pudo adjuntar {pdf}: {exc}")

        if agregar_bookmarks and toc:
            doc_final.set_toc(toc)
        doc_final.save(ruta_salida)
    finally:
        doc_final.close()


def configurar_interactivo(args: argparse.Namespace, total_candidatos: int) -> bool:
    print("\n=======================================================")
    print(" RESUMEN PREVIO — UNIR DOCUMENTOS A PDF")
    print("=======================================================")
    print(f"  Archivos compatibles detectados: {total_candidatos}")
    print(
        f"  Nombre base: {args.name}.pdf | Marcadores automáticos: "
        f"{'Sí' if not args.no_bookmarks else 'No'}"
    )
    print("=======================================================")

    opcion = elegir_opcion_flechas(
        "¿Cómo deseas continuar?",
        [
            "Ejecutar con valores por defecto",
            "Configurar opciones (nombre de salida / marcadores)",
            "Cancelar",
        ],
        indice_inicial=0,
    )
    if opcion == 0:
        return True
    if opcion == 2 or opcion < 0:
        return False

    nuevo_nombre = input(f"\nNombre base del PDF resultante (Enter = {args.name}): ").strip()
    if nuevo_nombre:
        args.name = nuevo_nombre[:-4] if nuevo_nombre.lower().endswith(".pdf") else nuevo_nombre

    idx_bm = elegir_opcion_flechas(
        "¿Agregar marcadores (índice) automáticos con el nombre de cada archivo?",
        ["Sí, agregar marcadores", "No agregar marcadores"],
        indice_inicial=0 if not args.no_bookmarks else 1,
    )
    args.no_bookmarks = idx_bm == 1
    return True


def crear_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="unir-pdfs",
        description=(
            "Fusiona PDFs, imágenes (.png, .jpg, .webp, etc.) y documentos Office/Markdown "
            "en un único PDF ordenado naturalmente con marcadores automáticos."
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
        help="Ruta exacta del archivo PDF de salida (sobrescribe el cálculo automático).",
    )
    parser.add_argument(
        "--name",
        default="Docs_Merge",
        help="Nombre base del PDF resultante cuando no se usa --output (por defecto 'Docs_Merge').",
    )
    parser.add_argument(
        "--no-bookmarks",
        action="store_true",
        help="Desactiva la creación automática de marcadores (TOC) por cada documento unido.",
    )
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Muestra menú guiado con flechas antes de ejecutar (usado por el .bat).",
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

    candidatos_previos = recolectar_candidatos(args.paths, nombre_base_salida=args.name)
    if args.interactive and sys.stdin.isatty():
        if not configurar_interactivo(args, len(candidatos_previos)):
            print("\nOperación cancelada por el usuario.")
            return 0

    if args.output:
        ruta_salida = os.path.abspath(args.output)
        nombre_base_salida = Path(ruta_salida).stem
    else:
        dir_salida = calcular_directorio_salida(args.paths[0])
        ruta_salida = obtener_ruta_unica(dir_salida, args.name, ".pdf")
        nombre_base_salida = args.name

    entradas, temporales = procesar_archivos(
        args.paths,
        nombre_base_salida=nombre_base_salida,
    )

    try:
        if entradas:
            print("\nEnsamblando documento final...")
            ensamblar_pdfs(
                entradas,
                ruta_salida,
                agregar_bookmarks=not args.no_bookmarks,
            )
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
