from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path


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


def sanitizar_etiqueta(texto: str) -> str:
    limpio = re.sub(r'[\\/*?:"<>|]+', "", texto).strip()
    limpio = re.sub(r"\s+", "_", limpio)
    return limpio[:50] or "parte"


def parsear_rangos(especificacion: str, total_paginas: int) -> list[tuple[int, int]]:
    """Convierte '1-3, 5, 7-9' en lista de tuplas 1-based validadas [(1,3), (5,5), (7,9)]."""
    if total_paginas <= 0:
        return []
    rangos: list[tuple[int, int]] = []
    for segmento in especificacion.split(","):
        trozo = segmento.strip()
        if not trozo:
            continue
        if "-" in trozo:
            partes = trozo.split("-", 1)
            ini_txt, fin_txt = partes[0].strip(), partes[1].strip()
            ini = int(ini_txt) if ini_txt else 1
            fin = int(fin_txt) if fin_txt else total_paginas
        else:
            ini = fin = int(trozo)
        ini = max(1, min(ini, total_paginas))
        fin = max(1, min(fin, total_paginas))
        if ini > fin:
            ini, fin = fin, ini
        rangos.append((ini, fin))
    return rangos


def calcular_rangos_cada_n(total_paginas: int, cada_n: int) -> list[tuple[int, int]]:
    if total_paginas <= 0 or cada_n < 1:
        return []
    rangos: list[tuple[int, int]] = []
    for ini in range(1, total_paginas + 1, cada_n):
        fin = min(ini + cada_n - 1, total_paginas)
        rangos.append((ini, fin))
    return rangos


def calcular_rangos_por_bookmarks(doc) -> list[tuple[int, int, str]]:
    """Extrae rangos de nivel 1 a partir del TOC del PDF."""
    total_paginas = len(doc)
    toc = doc.get_toc() or []
    nivel1 = [(titulo, max(1, min(pag, total_paginas))) for lvl, titulo, pag in toc if lvl == 1]
    if not nivel1:
        return []

    resultado: list[tuple[int, int, str]] = []
    for i, (titulo, pag_ini) in enumerate(nivel1):
        if i + 1 < len(nivel1):
            pag_fin = max(pag_ini, nivel1[i + 1][1] - 1)
        else:
            pag_fin = total_paginas
        resultado.append((pag_ini, pag_fin, sanitizar_etiqueta(titulo)))
    return resultado


def dividir_pdf(
    ruta_pdf: str,
    ranges_spec: str | None = None,
    every: int | None = None,
    by_bookmarks: bool = False,
    output_dir: str | None = None,
) -> list[str]:
    import pymupdf as fitz

    ruta_abs = Path(ruta_pdf).resolve()
    doc = fitz.open(str(ruta_abs))
    generados: list[str] = []
    try:
        total_paginas = len(doc)
        if total_paginas == 0:
            print(f"[AVISO] '{ruta_abs.name}' no contiene páginas.")
            return []

        carpeta_salida = (
            Path(output_dir).resolve()
            if output_dir
            else ruta_abs.parent / f"{ruta_abs.stem}_Dividido"
        )
        carpeta_salida.mkdir(parents=True, exist_ok=True)

        segmentos: list[tuple[int, int, str]] = []
        if by_bookmarks:
            segmentos = calcular_rangos_por_bookmarks(doc)
            if not segmentos:
                print(f"[AVISO] '{ruta_abs.name}' no tiene marcadores/capítulos de nivel 1.")
                return []
        elif ranges_spec:
            rangos = parsear_rangos(ranges_spec, total_paginas)
            segmentos = [(ini, fin, f"pags_{ini}-{fin}") for ini, fin in rangos]
        else:
            paso = every or 1
            rangos = calcular_rangos_cada_n(total_paginas, paso)
            segmentos = [
                (ini, fin, f"pag_{ini}" if ini == fin else f"pags_{ini}-{fin}")
                for ini, fin in rangos
            ]

        print(f"\nDividiendo '{ruta_abs.name}' ({total_paginas} págs.) -> {carpeta_salida}")
        for idx, (ini, fin, etiqueta) in enumerate(segmentos, start=1):
            nombre_out = f"{idx:02d}_{ruta_abs.stem}_{etiqueta}.pdf"
            ruta_out = carpeta_salida / nombre_out
            nuevo = fitz.open()
            try:
                nuevo.insert_pdf(doc, from_page=ini - 1, to_page=fin - 1)
                nuevo.save(str(ruta_out))
            finally:
                nuevo.close()
            generados.append(str(ruta_out))
            print(f"  [OK] {nombre_out} (págs. {ini}-{fin})")
    finally:
        doc.close()

    return generados


def recolectar_pdfs(argumentos: list[str]) -> list[str]:
    pdfs: list[str] = []
    for arg in argumentos:
        ruta = os.path.abspath(arg.rstrip("\\/"))
        if os.path.isdir(ruta):
            for nombre in sorted(os.listdir(ruta)):
                if nombre.lower().endswith(".pdf"):
                    pdfs.append(os.path.join(ruta, nombre))
        elif os.path.isfile(ruta) and ruta.lower().endswith(".pdf"):
            pdfs.append(ruta)
    return pdfs


def configurar_interactivo(args: argparse.Namespace, total_pdfs: int) -> bool:
    print("\n=======================================================")
    print(" RESUMEN PREVIO — DIVIDIR PDF")
    print("=======================================================")
    print(f"  PDFs detectados: {total_pdfs}")
    print("=======================================================")

    opcion = elegir_opcion_flechas(
        "Elige cómo deseas dividir el PDF",
        [
            "Por rangos específicos (ej. 1-5, 6-10)",
            "Cada N páginas (ej. bloques de 5 páginas)",
            "Página por página (1 PDF por cada página)",
            "Por capítulos / marcadores del PDF",
            "Cancelar",
        ],
        indice_inicial=0,
    )
    if opcion == 4 or opcion < 0:
        return False

    args.ranges = None
    args.every = None
    args.by_bookmarks = False

    if opcion == 0:
        spec = input("\nEscribe los rangos separados por coma (ej. 1-5, 6-10): ").strip()
        if not spec:
            print("[AVISO] No ingresaste rangos.")
            return False
        args.ranges = spec
    elif opcion == 1:
        n_txt = input("\n¿Cada cuántas páginas dividir? (Enter = 5): ").strip()
        args.every = int(n_txt) if n_txt.isdigit() and int(n_txt) >= 1 else 5
    elif opcion == 2:
        args.every = 1
    elif opcion == 3:
        args.by_bookmarks = True

    return True


def crear_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dividir-pdf",
        description=(
            "Divide archivos PDF localmente por rangos de páginas, cada N páginas "
            "o por marcadores/capítulos, sin modificar el archivo original."
        ),
    )
    parser.add_argument(
        "paths",
        nargs="+",
        help="Uno o más archivos .pdf o carpetas que contengan PDFs.",
    )
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument(
        "--ranges",
        default=None,
        help="Rangos 1-based separados por coma, ej. '1-5,6-10,12'.",
    )
    grupo.add_argument(
        "--every",
        type=int,
        default=None,
        help="Divide el PDF en bloques de N páginas (usa 1 para página por página).",
    )
    grupo.add_argument(
        "--by-bookmarks",
        action="store_true",
        help="Divide el PDF automáticamente usando sus marcadores/capítulos de nivel 1.",
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Directorio opcional donde guardar los fragmentos generados.",
    )
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Muestra menú guiado con flechas antes de dividir (usado por el .bat).",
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
    elif not args.ranges and not args.every and not args.by_bookmarks:
        args.every = 1

    total_generados = 0
    for pdf in lista_pdfs:
        try:
            generados = dividir_pdf(
                ruta_pdf=pdf,
                ranges_spec=args.ranges,
                every=args.every,
                by_bookmarks=args.by_bookmarks,
                output_dir=args.output_dir,
            )
            total_generados += len(generados)
        except ValueError as exc:
            print(f"[ERROR] Rango inválido: {exc}")
            return 1

    print(f"\n[OK] Tarea completada. {total_generados} archivo(s) generado(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
