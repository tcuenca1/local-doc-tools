from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

NIVELES = {
    "ligero": {
        "descripcion": "Sin pérdida visual (limpieza de objetos y compresión deflate)",
        "recompress_images": False,
        "dpi_max": 0,
        "jpeg_quality": 90,
    },
    "equilibrado": {
        "descripcion": "Recomendado: limpieza + imágenes optimizadas (150 DPI, calidad 75)",
        "recompress_images": True,
        "dpi_max": 150,
        "jpeg_quality": 75,
    },
    "maximo": {
        "descripcion": "Menor peso posible (110 DPI, calidad 55; ideal para portales con límite MB)",
        "recompress_images": True,
        "dpi_max": 110,
        "jpeg_quality": 55,
    },
}
NIVEL_POR_DEFECTO = "equilibrado"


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


def formatear_tamano(num_bytes: int) -> str:
    valor = float(num_bytes)
    for unidad in ("B", "KB", "MB", "GB"):
        if valor < 1024.0 or unidad == "GB":
            return f"{valor:.2f} {unidad}" if unidad != "B" else f"{int(valor)} B"
        valor /= 1024.0
    return f"{num_bytes} B"


def obtener_ruta_salida_unica(ruta_pdf: str, output_dir: str | None = None) -> str:
    ruta_abs = Path(ruta_pdf).resolve()
    directorio = Path(output_dir).resolve() if output_dir else ruta_abs.parent
    directorio.mkdir(parents=True, exist_ok=True)
    base = directorio / f"{ruta_abs.stem}_comprimido"
    candidato = f"{base}.pdf"
    contador = 1
    while os.path.exists(candidato):
        candidato = f"{base}_{contador}.pdf"
        contador += 1
    return candidato


def comprimir_pdf(
    ruta_pdf: str,
    nivel: str = NIVEL_POR_DEFECTO,
    output_dir: str | None = None,
) -> tuple[str, int, int]:
    """Comprime un PDF y devuelve (ruta_salida, bytes_original, bytes_final)."""
    import pymupdf as fitz

    cfg = NIVELES.get(nivel, NIVELES[NIVEL_POR_DEFECTO])
    ruta_abs = Path(ruta_pdf).resolve()
    tam_original = ruta_abs.stat().st_size
    ruta_salida = obtener_ruta_salida_unica(str(ruta_abs), output_dir=output_dir)

    doc = fitz.open(str(ruta_abs))
    try:
        if cfg["recompress_images"]:
            try:
                doc.rewrite_images(
                    dpi_threshold=cfg["dpi_max"],
                    dpi_target=cfg["dpi_max"],
                    quality=cfg["jpeg_quality"],
                    lossy=True,
                    lossless=True,
                    bitonal=False,
                    color=True,
                    gray=True,
                )
            except Exception:
                # Si la versión de PyMuPDF o un PDF concreto no admite rewrite_images,
                # continuamos con la compresión estructural sin fallar.
                pass

        doc.save(
            ruta_salida,
            garbage=4,
            deflate=True,
            deflate_images=True,
            deflate_fonts=True,
            clean=True,
        )
    finally:
        doc.close()

    tam_final = Path(ruta_salida).stat().st_size
    return ruta_salida, tam_original, tam_final


def recolectar_pdfs(argumentos: list[str]) -> list[str]:
    pdfs: list[str] = []
    for arg in argumentos:
        ruta = os.path.abspath(arg.rstrip("\\/"))
        if os.path.isdir(ruta):
            for nombre in sorted(os.listdir(ruta)):
                if nombre.lower().endswith(".pdf") and "_comprimido" not in nombre.lower():
                    pdfs.append(os.path.join(ruta, nombre))
        elif os.path.isfile(ruta) and ruta.lower().endswith(".pdf"):
            pdfs.append(ruta)
    return pdfs


def configurar_interactivo(args: argparse.Namespace, total_pdfs: int) -> bool:
    print("\n=======================================================")
    print(" RESUMEN PREVIO — COMPRIMIR PDF")
    print("=======================================================")
    print(f"  PDFs detectados: {total_pdfs}")
    print(f"  Nivel por defecto: {args.level} ({NIVELES[args.level]['descripcion']})")
    print("=======================================================")

    opcion = elegir_opcion_flechas(
        "Elige el nivel de compresión",
        [
            f"Equilibrado (Recomendado) — {NIVELES['equilibrado']['descripcion']}",
            f"Ligero (sin pérdida) — {NIVELES['ligero']['descripcion']}",
            f"Máximo (menor peso) — {NIVELES['maximo']['descripcion']}",
            "Cancelar",
        ],
        indice_inicial=0,
    )
    if opcion == 3 or opcion < 0:
        return False

    mapa = {0: "equilibrado", 1: "ligero", 2: "maximo"}
    args.level = mapa[opcion]
    return True


def crear_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="comprimir-pdf",
        description=(
            "Reduce el tamaño de archivos PDF localmente mediante limpieza estructural "
            "y optimización de imágenes con PyMuPDF."
        ),
    )
    parser.add_argument(
        "paths",
        nargs="+",
        help="Uno o más archivos .pdf o carpetas que contengan PDFs.",
    )
    parser.add_argument(
        "--level",
        choices=list(NIVELES.keys()),
        default=NIVEL_POR_DEFECTO,
        help=f"Nivel de compresión: ligero, equilibrado o maximo (por defecto '{NIVEL_POR_DEFECTO}').",
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Directorio opcional donde guardar los PDFs comprimidos.",
    )
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Muestra menú guiado con flechas antes de comprimir (usado por el .bat).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    configurar_consola()
    parser = crear_parser()
    args = parser.parse_args(argv)

    lista_pdfs = recolectar_pdfs(args.paths)
    if not lista_pdfs:
        print("[AVISO] No se encontraron archivos .pdf válidos.")
        return 1

    try:
        import pymupdf  # noqa: F401
    except ImportError:
        print(
            "[ERROR] Falta la dependencia 'pymupdf'. "
            "Instala con: pip install -r requirements.txt"
        )
        return 1

    if args.interactive and sys.stdin.isatty():
        if not configurar_interactivo(args, len(lista_pdfs)):
            print("\nOperación cancelada por el usuario.")
            return 0

    print("\n=======================================================")
    print(f" COMPRIMIENDO PDFs (Nivel: {args.level})")
    print("=======================================================")
    total_orig = 0
    total_final = 0

    for pdf in lista_pdfs:
        try:
            ruta_out, orig, final = comprimir_pdf(
                ruta_pdf=pdf,
                nivel=args.level,
                output_dir=args.output_dir,
            )
            total_orig += orig
            total_final += final
            ahorro = ((orig - final) / orig * 100.0) if orig > 0 else 0.0
            print(
                f"  [OK] {os.path.basename(pdf)} -> {os.path.basename(ruta_out)} | "
                f"{formatear_tamano(orig)} -> {formatear_tamano(final)} ({ahorro:+.1f}%)"
            )
        except Exception as exc:
            print(f"  [ERROR] {os.path.basename(pdf)}: {exc}")

    if total_orig > 0:
        ahorro_total = (total_orig - total_final) / total_orig * 100.0
        print("-------------------------------------------------------")
        print(
            f"  Total: {formatear_tamano(total_orig)} -> {formatear_tamano(total_final)} "
            f"(ahorro neto: {ahorro_total:.1f}%)"
        )
    print("=======================================================")
    return 0


if __name__ == "__main__":
    sys.exit(main())
