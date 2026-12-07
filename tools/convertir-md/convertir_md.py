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


def configurar_consola() -> None:
    if os.name == "nt":
        os.system("chcp 65001 > nul")
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def cargar_nombres_desde_archivo(ruta_archivo: Path) -> list[str]:
    """Lee nombres a censurar (uno por línea, ignorando vacías y comentarios #)."""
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
    """Resuelve la lista final de nombres a censurar sin depender de valores hardcodeados."""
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
        candidatos = [
            Path.cwd() / NOMBRE_ARCHIVO_CENSURA,
            script_dir / NOMBRE_ARCHIVO_CENSURA,
        ]
        for candidato in candidatos:
            if candidato.is_file():
                nombres.extend(cargar_nombres_desde_archivo(candidato))
                break

    if redact_cli:
        nombres.extend(n.strip() for n in redact_cli if n.strip())

    # Deduplicar manteniendo orden
    vistos: set[str] = set()
    resultado: list[str] = []
    for nombre in nombres:
        clave = nombre.lower()
        if clave not in vistos:
            vistos.add(clave)
            resultado.append(nombre)
    return resultado


def token_a_regex(token: str) -> str:
    """Normaliza tildes/ñ y genera un patrón regex insensible a acentos."""
    base = "".join(
        c for c in unicodedata.normalize("NFKD", token.lower()) if not unicodedata.combining(c)
    )
    return re.escape(base).translate(MAPA_ACENTOS)


def construir_patrones_censura(nombres: list[str]) -> list[re.Pattern]:
    """Genera patrones que detectan 'Nombre Apellido' y 'Apellido, Nombre' con o sin tildes."""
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


def aplicar_privacidad(
    texto: str,
    patrones: list[re.Pattern],
    reemplazo: str = TEXTO_DE_REEMPLAZO_DEFECTO,
) -> str:
    if not texto:
        return ""
    texto_limpio = texto
    for patron in patrones:
        texto_limpio = patron.sub(reemplazo, texto_limpio)
    return texto_limpio


def obtener_ruta_unica(ruta_base: str, ext: str = ".md") -> str:
    """Evita sobrescribir archivos existentes agregando un sufijo incremental."""
    candidato = f"{ruta_base}{ext}"
    contador = 1
    while os.path.exists(candidato):
        candidato = f"{ruta_base}_{contador}{ext}"
        contador += 1
    return candidato


def procesar_archivos(
    rutas: list[str],
    patrones: list[re.Pattern],
    reemplazo: str = TEXTO_DE_REEMPLAZO_DEFECTO,
    output_dir: str | None = None,
) -> int:
    from markitdown import MarkItDown

    lista_archivos: list[str] = []
    for ruta in rutas:
        ruta_abs = os.path.abspath(ruta.rstrip("\\/"))
        if os.path.isdir(ruta_abs):
            lista_archivos.extend(
                os.path.join(ruta_abs, f) for f in sorted(os.listdir(ruta_abs))
            )
        elif os.path.isfile(ruta_abs):
            lista_archivos.append(ruta_abs)

    dir_salida = Path(output_dir).resolve() if output_dir else None
    if dir_salida:
        dir_salida.mkdir(parents=True, exist_ok=True)

    md = MarkItDown()
    archivos_procesados = 0

    print("\n========================================")
    print(" INICIANDO CONVERSIÓN A MARKDOWN")
    if patrones:
        print(f" Censura activa: {len(patrones)} patrón(es) -> {reemplazo}")
    else:
        print(" Censura: desactivada (sin nombres configurados)")
    print("========================================\n")

    for archivo in lista_archivos:
        ext = os.path.splitext(archivo)[1].lower()
        if ext not in EXTENSIONES_SOPORTADAS:
            continue

        print(f"Procesando: {os.path.basename(archivo)}")
        try:
            resultado = md.convert(archivo)
            texto_final = aplicar_privacidad(
                resultado.text_content or "",
                patrones=patrones,
                reemplazo=reemplazo,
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


def crear_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="convertir-md",
        description=(
            "Convierte documentos ofimáticos, PDFs, HTML y texto a Markdown localmente, "
            "con anonimización opcional de nombres propios."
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
        "--replacement",
        default=TEXTO_DE_REEMPLAZO_DEFECTO,
        help=f"Texto de reemplazo para nombres censurados (por defecto '{TEXTO_DE_REEMPLAZO_DEFECTO}').",
    )
    parser.add_argument(
        "--no-redact",
        action="store_true",
        help="Desactiva la censura incluso si existe redact_names.txt.",
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Directorio opcional donde guardar los archivos .md resultantes.",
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
        output_dir=args.output_dir,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
