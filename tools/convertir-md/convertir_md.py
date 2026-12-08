from __future__ import annotations

import argparse
import os
import re
import sys
import unicodedata
from pathlib import Path

TEXTO_DE_REEMPLAZO_DEFECTO = "[ELIMINADO]"
NOMBRE_ARCHIVO_CENSURA = "redact_names.txt"
EXTENSIONES_SOPORTADAS = {
    ".pdf",
    ".doc",
    ".docx",
    ".txt",
    ".ppt",
    ".pptx",
    ".xls",
    ".xlsx",
    ".csv",
    ".html",
    ".htm",
}

MAPA_ACENTOS = str.maketrans(
    {
        "a": "[a\u00e1\u00e0\u00e4\u00e2]",
        "e": "[e\u00e9\u00e8\u00eb\u00ea]",
        "i": "[i\u00ed\u00ec\u00ef\u00ee]",
        "o": "[o\u00f3\u00f2\u00f6\u00f4]",
        "u": "[u\u00fa\u00f9\u00fc\u00fb]",
        "n": "[n\u00f1]",
    }
)

RE_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
RE_TELEFONO = re.compile(r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{2,4}\)?[\s.-]?){2,3}\d{3,4}(?!\w)")
RE_ID_NUMERICO = re.compile(r"\b\d{9,13}\b")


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


def cargar_nombres_desde_archivo(ruta_archivo: Path) -> list[str]:
    nombres: list[str] = []
    with open(ruta_archivo, "r", encoding="utf-8") as f:
        for linea in f:
            limpia = linea.strip()
            if limpia and not limpia.startswith("#"):
                nombres.append(limpia)
    return nombres


def resolver_nombres_a_censurar(
    redact_file: str | None = None,
    redact_cli: list[str] | None = None,
    no_redact: bool = False,
) -> list[str]:
    if no_redact:
        return []

    nombres: list[str] = []

    if redact_file:
        ruta = Path(redact_file)
        if not ruta.is_file():
            raise FileNotFoundError(f"No se encontró el archivo de nombres: {ruta}")
        nombres.extend(cargar_nombres_desde_archivo(ruta))
    else:
        script_dir = Path(__file__).resolve().parent
        for candidato in (Path.cwd() / NOMBRE_ARCHIVO_CENSURA, script_dir / NOMBRE_ARCHIVO_CENSURA):
            if candidato.is_file():
                nombres.extend(cargar_nombres_desde_archivo(candidato))
                break

    if redact_cli:
        nombres.extend(n.strip() for n in redact_cli if n.strip())

    vistos: set[str] = set()
    resultado: list[str] = []
    for nombre in nombres:
        clave = nombre.lower()
        if clave not in vistos:
            vistos.add(clave)
            resultado.append(nombre)
    return resultado


def token_a_regex(token: str) -> str:
    base = "".join(
        c for c in unicodedata.normalize("NFKD", token.lower()) if not unicodedata.combining(c)
    )
    return re.escape(base).translate(MAPA_ACENTOS)


def construir_patrones_censura(nombres: list[str]) -> list[re.Pattern]:
    patrones: list[re.Pattern] = []
    for nombre_completo in nombres:
        partes = nombre_completo.strip().split()
        if not partes:
            continue
        if len(partes) >= 2:
            nombre_rx = r"\s+".join(token_a_regex(p) for p in partes[:-1])
            apellido_rx = token_a_regex(partes[-1])
            expr = rf"\b(?:{nombre_rx}\s+{apellido_rx}|{apellido_rx},?\s+{nombre_rx})\b"
        else:
            expr = rf"\b{token_a_regex(partes[0])}\b"
        patrones.append(re.compile(expr, re.IGNORECASE))
    return patrones


def censurar_pii(texto: str) -> str:
    """Censura correos electrónicos, identificaciones numéricas largas y teléfonos."""
    limpio = RE_EMAIL.sub("[CORREO_ELIMINADO]", texto)
    limpio = RE_ID_NUMERICO.sub("[ID_ELIMINADO]", limpio)
    limpio = RE_TELEFONO.sub(
        lambda m: "[TELEFONO_ELIMINADO]" if sum(c.isdigit() for c in m.group(0)) >= 7 else m.group(0),
        limpio,
    )
    return limpio


def aplicar_privacidad(
    texto: str,
    patrones: list[re.Pattern],
    reemplazo: str = TEXTO_DE_REEMPLAZO_DEFECTO,
    redact_pii: bool = False,
) -> str:
    if not texto:
        return ""
    texto_limpio = texto
    for patron in patrones:
        texto_limpio = patron.sub(reemplazo, texto_limpio)
    if redact_pii:
        texto_limpio = censurar_pii(texto_limpio)
    return texto_limpio


def obtener_ruta_unica(ruta_base: str, ext: str = ".md") -> str:
    candidato = f"{ruta_base}{ext}"
    contador = 1
    while os.path.exists(candidato):
        candidato = f"{ruta_base}_{contador}{ext}"
        contador += 1
    return candidato


def recolectar_archivos(rutas: list[str]) -> list[str]:
    lista_archivos: list[str] = []
    for ruta in rutas:
        ruta_abs = os.path.abspath(ruta.rstrip("\\/"))
        if os.path.isdir(ruta_abs):
            for f in sorted(os.listdir(ruta_abs)):
                candidato = os.path.join(ruta_abs, f)
                if os.path.isfile(candidato) and os.path.splitext(f)[1].lower() in EXTENSIONES_SOPORTADAS:
                    lista_archivos.append(candidato)
        elif os.path.isfile(ruta_abs) and os.path.splitext(ruta_abs)[1].lower() in EXTENSIONES_SOPORTADAS:
            lista_archivos.append(ruta_abs)
    return lista_archivos


def procesar_archivos(
    rutas: list[str],
    patrones: list[re.Pattern],
    reemplazo: str = TEXTO_DE_REEMPLAZO_DEFECTO,
    redact_pii: bool = False,
    output_dir: str | None = None,
) -> int:
    from markitdown import MarkItDown

    lista_archivos = recolectar_archivos(rutas)
    dir_salida = Path(output_dir).resolve() if output_dir else None
    if dir_salida:
        dir_salida.mkdir(parents=True, exist_ok=True)

    md = MarkItDown()
    archivos_procesados = 0

    print("\n========================================")
    print(" INICIANDO CONVERSIÓN A MARKDOWN")
    if patrones:
        print(f" Censura de nombres: {len(patrones)} patrón(es) -> {reemplazo}")
    else:
        print(" Censura de nombres: desactivada")
    print(f" Censura PII (correos/teléfonos/IDs): {'Sí' if redact_pii else 'No'}")
    print("========================================\n")

    for archivo in lista_archivos:
        print(f"Procesando: {os.path.basename(archivo)}")
        try:
            resultado = md.convert(archivo)
            texto_final = aplicar_privacidad(
                resultado.text_content or "",
                patrones=patrones,
                reemplazo=reemplazo,
                redact_pii=redact_pii,
            )

            stem = Path(archivo).stem
            base_salida = (
                str(dir_salida / stem) if dir_salida else os.path.splitext(archivo)[0]
            )
            ruta_salida = obtener_ruta_unica(base_salida, ".md")
            with open(ruta_salida, "w", encoding="utf-8") as f:
                f.write(texto_final)

            print(f"  [OK] Guardado como: {os.path.basename(ruta_salida)}")
            archivos_procesados += 1
        except Exception as exc:
            print(f"  [ERROR] Fallo en la conversión: {exc}")

    print("\n========================================")
    if archivos_procesados > 0:
        print(f" Tarea completada. {archivos_procesados} archivo(s) generado(s).")
    else:
        print(" No se encontraron archivos compatibles.")
    print("========================================")
    return archivos_procesados


def configurar_interactivo(args: argparse.Namespace, total_archivos: int, total_nombres: int) -> bool:
    print("\n=======================================================")
    print(" RESUMEN PREVIO — CONVERTIR A MARKDOWN")
    print("=======================================================")
    print(f"  Archivos compatibles detectados: {total_archivos}")
    print(
        f"  Censura de nombres: {total_nombres} nombre(s) | "
        f"Censura PII (correos/teléfonos/IDs): {'Sí' if args.redact_pii else 'No'}"
    )
    print("=======================================================")

    opcion = elegir_opcion_flechas(
        "¿Cómo deseas continuar?",
        [
            "Ejecutar con valores por defecto",
            "Configurar opciones (censura de nombres / censura PII)",
            "Cancelar",
        ],
        indice_inicial=0,
    )
    if opcion == 0:
        return True
    if opcion == 2 or opcion < 0:
        return False

    idx_nom = elegir_opcion_flechas(
        "¿Aplicar censura de nombres (redact_names.txt)?",
        ["Sí, usar lista de nombres si existe", "No censurar nombres"],
        indice_inicial=0 if not args.no_redact else 1,
    )
    args.no_redact = idx_nom == 1

    idx_pii = elegir_opcion_flechas(
        "¿Activar censura automática de PII (correos, teléfonos e IDs numéricos)?",
        ["No, dejar correos y números intactos", "Sí, censurar correos, teléfonos e IDs"],
        indice_inicial=1 if args.redact_pii else 0,
    )
    args.redact_pii = idx_pii == 1
    return True


def crear_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="convertir-md",
        description=(
            "Convierte documentos ofimáticos, PDFs, HTML y texto a Markdown localmente, "
            "con anonimización opcional de nombres propios y datos PII."
        ),
    )
    parser.add_argument(
        "paths",
        nargs="+",
        help="Uno o más archivos o carpetas a convertir.",
    )
    parser.add_argument(
        "--redact-file",
        default=None,
        help="Archivo de texto con nombres a censurar (uno por línea).",
    )
    parser.add_argument(
        "--redact",
        action="append",
        default=None,
        help="Nombre propio adicional a censurar (se puede repetir varias veces).",
    )
    parser.add_argument(
        "--redact-pii",
        action="store_true",
        help="Censura además correos electrónicos, teléfonos e IDs numéricos largos.",
    )
    parser.add_argument(
        "--replacement",
        default=TEXTO_DE_REEMPLAZO_DEFECTO,
        help=f"Texto de reemplazo para nombres censurados (por defecto '{TEXTO_DE_REEMPLAZO_DEFECTO}').",
    )
    parser.add_argument(
        "--no-redact",
        action="store_true",
        help="Desactiva la censura de nombres incluso si existe redact_names.txt.",
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Directorio opcional donde guardar los archivos .md resultantes.",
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
        nombres = resolver_nombres_a_censurar(
            redact_file=args.redact_file,
            redact_cli=args.redact,
            no_redact=args.no_redact,
        )
    except FileNotFoundError as exc:
        print(f"[ERROR] {exc}")
        return 1

    archivos_previos = recolectar_archivos(args.paths)
    if args.interactive and sys.stdin.isatty():
        if not configurar_interactivo(args, len(archivos_previos), len(nombres)):
            print("\nOperación cancelada por el usuario.")
            return 0
        nombres = resolver_nombres_a_censurar(
            redact_file=args.redact_file,
            redact_cli=args.redact,
            no_redact=args.no_redact,
        )

    try:
        import markitdown  # noqa: F401
    except ImportError:
        print(
            "[ERROR] Falta la dependencia 'markitdown'. "
            "Instala con: pip install -r requirements.txt"
        )
        return 1

    patrones = construir_patrones_censura(nombres)
    procesar_archivos(
        rutas=args.paths,
        patrones=patrones,
        reemplazo=args.replacement,
        redact_pii=args.redact_pii,
        output_dir=args.output_dir,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
