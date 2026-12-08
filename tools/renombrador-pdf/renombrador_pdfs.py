from __future__ import annotations

import argparse
import csv
import os
import re
import shutil
import sys
import time
from pathlib import Path

MODELO_POR_DEFECTO = "gemini-2.5-flash-lite"
PAGINAS_INICIALES_DEFECTO = 2
PAUSA_ENTRE_LLAMADAS_SEG = 4
PAUSA_CUOTA_429_SEG = 32
MAX_REINTENTOS = 3

FORMATOS_NOMBRE = {
    "ApellidoAño_Tema": (
        "ApellidoAño_TemaCorto",
        "Vaswani2017_AttentionIsAllYouNeed",
    ),
    "Año_Apellido_Tema": (
        "Año_Apellido_TemaCorto",
        "2017_Vaswani_AttentionIsAllYouNeed",
    ),
    "Tema_Año": (
        "TemaCorto_Año",
        "AttentionIsAllYouNeed_2017",
    ),
    "Autor_Titulo": (
        "ApellidoAutor_TituloCorto",
        "Vaswani_AttentionIsAllYouNeed",
    ),
}
FORMATO_POR_DEFECTO = "ApellidoAño_Tema"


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


def cargar_entorno(env_file: str | None = None) -> Path:
    from dotenv import load_dotenv

    script_dir = Path(__file__).resolve().parent
    ruta_env_local = script_dir / ".env"

    if env_file:
        load_dotenv(dotenv_path=Path(env_file))
        return Path(env_file)

    for candidato in (Path.cwd() / ".env", ruta_env_local, script_dir.parent / ".env"):
        if candidato.exists():
            load_dotenv(dotenv_path=candidato)
            return candidato

    load_dotenv()
    return ruta_env_local


def resolver_configuracion(
    modelo_cli: str | None = None,
    env_file: str | None = None,
) -> tuple[str, str]:
    ruta_env_destino = cargar_entorno(env_file)
    api_key = os.getenv("GEMINI_API_KEY", "").strip()

    if not api_key:
        if not sys.stdin.isatty():
            raise RuntimeError(
                "No se encontró GEMINI_API_KEY en el entorno ni en .env. "
                "Define GEMINI_API_KEY o copia .env.example a .env."
            )

        print("\n=======================================================")
        print(" CONFIGURACIÓN INICIAL: API KEY DE GEMINI")
        print("=======================================================")
        print("No se encontró GEMINI_API_KEY en ningún archivo .env.")
        print("Puedes obtener una API Key en https://aistudio.google.com/apikey")
        print(f"La clave se guardará localmente en: {ruta_env_destino}\n")
        clave_input = input("Pega tu GEMINI_API_KEY aquí: ").strip()
        if not clave_input:
            raise RuntimeError("No se proporcionó ninguna API Key. Proceso cancelado.")

        try:
            with open(ruta_env_destino, "a", encoding="utf-8") as f:
                f.write(f"GEMINI_API_KEY={clave_input}\n")
            print(f"\n[OK] API Key guardada en: {ruta_env_destino}\n")
        except OSError as exc:
            print(f"\n[AVISO] No se pudo guardar .env ({exc}); se usará solo en esta ejecución.")
        api_key = clave_input

    modelo = (modelo_cli or os.getenv("GEMINI_MODEL") or MODELO_POR_DEFECTO).strip()
    return api_key, modelo


def sanitizar_nombre(nombre: str) -> str:
    limpio = re.sub(r'[\\/*?:"<>|]', "", nombre)
    limpio = limpio.replace("`", "").replace(" ", "").strip()
    if limpio.lower().endswith(".pdf"):
        limpio = limpio[:-4].strip()
    return limpio


def extraer_texto_inicial(ruta_pdf: str, max_paginas: int = PAGINAS_INICIALES_DEFECTO) -> str:
    """Extrae texto de las primeras páginas usando PyMuPDF."""
    import pymupdf as fitz

    try:
        doc = fitz.open(ruta_pdf)
        try:
            paginas_a_leer = min(max_paginas, len(doc))
            partes = [doc[i].get_text("text") or "" for i in range(paginas_a_leer)]
            return "\n".join(partes)
        finally:
            doc.close()
    except Exception as exc:
        print(f"[AVISO] Error al leer {os.path.basename(ruta_pdf)}: {exc}")
        return ""


def extraer_primera_pagina_pdf_bytes(ruta_pdf: str) -> bytes | None:
    """Genera en memoria un mini-PDF de la primera página para fallback multimodal (PDFs escaneados)."""
    import pymupdf as fitz

    try:
        doc = fitz.open(ruta_pdf)
        try:
            if len(doc) == 0:
                return None
            doc_pag = fitz.open()
            try:
                doc_pag.insert_pdf(doc, from_page=0, to_page=0)
                return doc_pag.tobytes()
            finally:
                doc_pag.close()
        finally:
            doc.close()
    except Exception:
        return None


def construir_prompt_nombre(formato: str, texto: str | None = None) -> str:
    plantilla, ejemplo = FORMATOS_NOMBRE.get(formato, FORMATOS_NOMBRE[FORMATO_POR_DEFECTO])
    base = (
        "Analiza este documento académico, reporte o artículo y genera UN nombre de archivo "
        f"representativo usando ESTRICTAMENTE el formato: {plantilla} "
        f"(ejemplo: {ejemplo}).\n"
        "REGLAS ESTRICTAS:\n"
        "- NO incluyas espacios.\n"
        "- NO incluyas la extensión .pdf.\n"
        "- Responde ÚNICAMENTE con el nombre generado, sin texto adicional ni comillas.\n"
    )
    if texto:
        return f"{base}\nTexto:\n{texto[:3000]}"
    return f"{base}\nAnaliza visualmente la primera página adjunta del PDF."


def generar_nombre_con_ia(
    client,
    modelo: str,
    formato: str,
    texto: str | None = None,
    pdf_bytes: bytes | None = None,
    intentos: int = MAX_REINTENTOS,
) -> str | None:
    """Llama a Gemini con texto extraído o fallback multimodal en bytes para PDFs escaneados."""
    from google.genai import types

    if texto and texto.strip():
        contents = construir_prompt_nombre(formato, texto=texto)
    elif pdf_bytes:
        contents = [
            types.Part.from_bytes(data=pdf_bytes, mime_type="application/pdf"),
            construir_prompt_nombre(formato, texto=None),
        ]
    else:
        return None

    for intento in range(intentos):
        try:
            response = client.models.generate_content(
                model=modelo,
                contents=contents,
            )
            if not response or not response.text:
                return None
            return sanitizar_nombre(response.text)
        except Exception as exc:
            error_msg = str(exc)
            if "429" in error_msg or "RESOURCE_EXHAUSTED" in error_msg:
                print(
                    f"\n   [Límite de API alcanzado. Pausando {PAUSA_CUOTA_429_SEG}s... "
                    f"Intento {intento + 1}/{intentos}]",
                    end=" ",
                    flush=True,
                )
                time.sleep(PAUSA_CUOTA_429_SEG)
            else:
                print(f"[ERROR] Error con la API de Gemini: {exc}")
                return None
    return None


def recolectar_objetivos(
    argumentos: list[str],
    output_dir: str | None = None,
) -> dict[str, list[str]]:
    grupos: dict[str, list[str]] = {}
    salida_fija = os.path.abspath(output_dir) if output_dir else None

    for arg in argumentos:
        ruta = os.path.abspath(arg.rstrip("\\/"))
        if os.path.isdir(ruta):
            carpeta_base = os.path.dirname(ruta)
            nombre_entrada = os.path.basename(ruta)
            carpeta_salida = salida_fija or os.path.join(
                carpeta_base, f"{nombre_entrada}_Renombrados"
            )
            pdfs = [
                os.path.join(ruta, f)
                for f in sorted(os.listdir(ruta))
                if f.lower().endswith(".pdf")
            ]
            if pdfs:
                grupos.setdefault(carpeta_salida, []).extend(pdfs)
        elif os.path.isfile(ruta) and ruta.lower().endswith(".pdf"):
            carpeta_contenedora = os.path.dirname(ruta)
            carpeta_base = os.path.dirname(carpeta_contenedora)
            nombre_entrada = os.path.basename(carpeta_contenedora)
            carpeta_salida = salida_fija or os.path.join(
                carpeta_base if carpeta_base else carpeta_contenedora,
                f"{nombre_entrada}_Renombrados" if nombre_entrada else "PDFs_Renombrados",
            )
            grupos.setdefault(carpeta_salida, []).append(ruta)
    return grupos


def escribir_manifest_csv(carpeta_salida: str, filas: list[dict[str, str]]) -> str:
    ruta_csv = os.path.join(carpeta_salida, "manifest.csv")
    with open(ruta_csv, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["original", "renombrado", "modo", "estado"])
        writer.writeheader()
        writer.writerows(filas)
    return ruta_csv


def analizar_lote(
    client,
    modelo: str,
    grupos: dict[str, list[str]],
    formato: str = FORMATO_POR_DEFECTO,
    max_paginas: int = PAGINAS_INICIALES_DEFECTO,
) -> dict[str, list[dict[str, str]]]:
    """Consulta a Gemini para cada PDF y devuelve propuestas agrupadas por carpeta de salida."""
    total_archivos = sum(len(lista) for lista in grupos.values())
    procesados = 0
    propuestas_por_carpeta: dict[str, list[dict[str, str]]] = {}

    for carpeta_salida, lista_pdfs in grupos.items():
        usados_en_carpeta: set[str] = set()
        propuestas: list[dict[str, str]] = []

        for ruta_original in lista_pdfs:
            procesados += 1
            archivo = os.path.basename(ruta_original)
            print(f"[{procesados}/{total_archivos}] Analizando: {archivo} ...", end=" ", flush=True)

            texto_pdf = extraer_texto_inicial(ruta_original, max_paginas=max_paginas)
            modo = "texto"
            pdf_bytes = None

            if not texto_pdf.strip():
                modo = "vision_ocr"
                pdf_bytes = extraer_primera_pagina_pdf_bytes(ruta_original)
                if not pdf_bytes:
                    print("[OMITIDO - PDF vacío o ilegible]")
                    propuestas.append(
                        {
                            "ruta_original": ruta_original,
                            "original": archivo,
                            "renombrado": "",
                            "modo": "omitido",
                            "estado": "omitido_ilegible",
                        }
                    )
                    continue

            nuevo_nombre = generar_nombre_con_ia(
                client=client,
                modelo=modelo,
                formato=formato,
                texto=texto_pdf if modo == "texto" else None,
                pdf_bytes=pdf_bytes,
            )

            if nuevo_nombre:
                candidato = f"{nuevo_nombre}.pdf"
                contador = 1
                while (
                    candidato.lower() in usados_en_carpeta
                    or os.path.exists(os.path.join(carpeta_salida, candidato))
                ):
                    candidato = f"{nuevo_nombre}_{contador}.pdf"
                    contador += 1
                usados_en_carpeta.add(candidato.lower())
                print(f"[OK ({modo})] -> {candidato}")
                propuestas.append(
                    {
                        "ruta_original": ruta_original,
                        "original": archivo,
                        "renombrado": candidato,
                        "modo": modo,
                        "estado": "propuesto",
                    }
                )
                if procesados < total_archivos:
                    time.sleep(PAUSA_ENTRE_LLAMADAS_SEG)
            else:
                print("[ERROR - La IA no devolvió nombre]")
                propuestas.append(
                    {
                        "ruta_original": ruta_original,
                        "original": archivo,
                        "renombrado": "",
                        "modo": modo,
                        "estado": "error_ia",
                    }
                )

        propuestas_por_carpeta[carpeta_salida] = propuestas
    return propuestas_por_carpeta


def imprimir_vista_previa(propuestas_por_carpeta: dict[str, list[dict[str, str]]]) -> None:
    print("\n=======================================================")
    print(" VISTA PREVIA DE RENOMBRADO")
    print("=======================================================")
    for carpeta_salida, propuestas in propuestas_por_carpeta.items():
        print(f"\nDestino: {carpeta_salida}")
        for item in propuestas:
            if item["renombrado"]:
                print(f"  {item['original']}  ->  {item['renombrado']}  [{item['modo']}]")
            else:
                print(f"  {item['original']}  ->  (omitido: {item['estado']})")
    print("=======================================================")


def aplicar_copias(
    propuestas_por_carpeta: dict[str, list[dict[str, str]]],
    generar_manifest: bool = True,
) -> int:
    copiados = 0
    for carpeta_salida, propuestas in propuestas_por_carpeta.items():
        os.makedirs(carpeta_salida, exist_ok=True)
        filas_csv: list[dict[str, str]] = []

        for item in propuestas:
            if item["renombrado"]:
                destino = os.path.join(carpeta_salida, item["renombrado"])
                shutil.copy2(item["ruta_original"], destino)
                copiados += 1
                estado_final = "copiado"
            else:
                estado_final = item["estado"]

            filas_csv.append(
                {
                    "original": item["original"],
                    "renombrado": item["renombrado"],
                    "modo": item["modo"],
                    "estado": estado_final,
                }
            )

        if generar_manifest:
            ruta_csv = escribir_manifest_csv(carpeta_salida, filas_csv)
            print(f"[OK] Registro guardado en: {ruta_csv}")

    print(f"\n[OK] Proceso completado: {copiados} archivo(s) copiado(s).")
    return copiados


def configurar_interactivo(args: argparse.Namespace, total_pdfs: int, modelo: str) -> bool:
    print("\n=======================================================")
    print(" RESUMEN PREVIO — RENOMBRADOR DE PDFs")
    print("=======================================================")
    print(f"  PDFs detectados: {total_pdfs}")
    print(f"  Formato: {args.format} | Modelo: {modelo} | Manifest CSV: {'Sí' if not args.no_manifest else 'No'}")
    print("=======================================================")

    opcion = elegir_opcion_flechas(
        "¿Cómo deseas continuar?",
        [
            f"Analizar con formato por defecto ({args.format}) y ver vista previa",
            "Configurar opciones (formato de nombre / manifest CSV)",
            "Cancelar",
        ],
        indice_inicial=0,
    )
    if opcion == 0:
        return True
    if opcion == 2 or opcion < 0:
        return False

    claves = list(FORMATOS_NOMBRE.keys())
    etiquetas = [f"{k}  (ej. {FORMATOS_NOMBRE[k][1]}.pdf)" for k in claves]
    idx_fmt = elegir_opcion_flechas(
        "Elige el formato de nombre",
        etiquetas,
        indice_inicial=claves.index(args.format) if args.format in claves else 0,
    )
    args.format = claves[idx_fmt]

    idx_csv = elegir_opcion_flechas(
        "¿Generar archivo manifest.csv con el mapeo original -> renombrado?",
        ["Sí, generar manifest.csv", "No generar manifest.csv"],
        indice_inicial=0 if not args.no_manifest else 1,
    )
    args.no_manifest = idx_csv == 1
    return True


def crear_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="renombrador-pdf",
        description=(
            "Analiza PDFs (texto o visión multimodal si es escaneado) con Google Gemini y "
            "crea copias renombradas no destructivas junto con manifest.csv."
        ),
    )
    parser.add_argument(
        "paths",
        nargs="+",
        help="Uno o más archivos .pdf o carpetas que contengan PDFs.",
    )
    parser.add_argument(
        "--format",
        choices=list(FORMATOS_NOMBRE.keys()),
        default=FORMATO_POR_DEFECTO,
        help=f"Plantilla de nombre a generar (por defecto '{FORMATO_POR_DEFECTO}').",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Solo muestra los nombres propuestos sin copiar archivos ni crear manifest.csv.",
    )
    parser.add_argument(
        "--no-manifest",
        action="store_true",
        help="Omite la generación de manifest.csv en la carpeta de salida.",
    )
    parser.add_argument(
        "--model",
        default=None,
        help=f"Modelo de Gemini a usar (por defecto GEMINI_MODEL o '{MODELO_POR_DEFECTO}').",
    )
    parser.add_argument(
        "--pages",
        type=int,
        default=PAGINAS_INICIALES_DEFECTO,
        help=f"Cantidad de páginas iniciales a leer por PDF (por defecto {PAGINAS_INICIALES_DEFECTO}).",
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Carpeta de salida explícita para las copias renombradas.",
    )
    parser.add_argument(
        "--env-file",
        default=None,
        help="Ruta explícita a un archivo .env con GEMINI_API_KEY.",
    )
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Muestra menú guiado con flechas y vista previa antes de copiar (usado por el .bat).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    configurar_consola()
    parser = crear_parser()
    args = parser.parse_args(argv)

    if args.pages < 1:
        print("[ERROR] --pages debe ser mayor o igual a 1.")
        return 1

    grupos = recolectar_objetivos(args.paths, output_dir=args.output_dir)
    if not grupos:
        print("[AVISO] No se encontraron archivos PDF válidos en las rutas proporcionadas.")
        return 1

    try:
        import pymupdf  # noqa: F401
        from google import genai
    except ImportError as exc:
        print(
            f"[ERROR] Falta una dependencia requerida ({exc.name}). "
            "Instala con: pip install -r requirements.txt"
        )
        return 1

    try:
        api_key, modelo = resolver_configuracion(
            modelo_cli=args.model,
            env_file=args.env_file,
        )
    except RuntimeError as exc:
        print(f"[ERROR] {exc}")
        return 1

    total_pdfs = sum(len(lista) for lista in grupos.values())
    if args.interactive and sys.stdin.isatty():
        if not configurar_interactivo(args, total_pdfs, modelo):
            print("\nOperación cancelada por el usuario.")
            return 0

    client = genai.Client(api_key=api_key)
    propuestas = analizar_lote(
        client=client,
        modelo=modelo,
        grupos=grupos,
        formato=args.format,
        max_paginas=args.pages,
    )
    imprimir_vista_previa(propuestas)

    if args.dry_run:
        print("\n[INFO] Modo --dry-run activo: no se copió ningún archivo.")
        return 0

    if args.interactive and sys.stdin.isatty():
        confirmar = elegir_opcion_flechas(
            "¿Confirmas copiar los archivos con estos nombres?",
            [
                "Sí, copiar archivos y generar manifest.csv"
                if not args.no_manifest
                else "Sí, copiar archivos",
                "Cancelar sin copiar nada",
            ],
            indice_inicial=0,
        )
        if confirmar != 0:
            print("\nOperación cancelada sin modificar archivos.")
            return 0

    aplicar_copias(propuestas, generar_manifest=not args.no_manifest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
