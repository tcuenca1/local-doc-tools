from __future__ import annotations

import argparse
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


def configurar_consola() -> None:
    if os.name == "nt":
        os.system("chcp 65001 > nul")
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def cargar_entorno(env_file: str | None = None) -> Path:
    """Carga variables desde --env-file, directorio actual, carpeta local o carpeta padre."""
    from dotenv import load_dotenv

    script_dir = Path(__file__).resolve().parent
    ruta_env_local = script_dir / ".env"

    if env_file:
        load_dotenv(dotenv_path=Path(env_file))
        return Path(env_file)

    candidatos = [
        Path.cwd() / ".env",
        ruta_env_local,
        script_dir.parent / ".env",
    ]
    for candidato in candidatos:
        if candidato.exists():
            load_dotenv(dotenv_path=candidato)
            return candidato

    load_dotenv()
    return ruta_env_local


def resolver_configuracion(
    modelo_cli: str | None = None,
    env_file: str | None = None,
) -> tuple[str, str]:
    """Resuelve (api_key, modelo) desde entorno o prompt interactivo si hay TTY."""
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
    """Elimina caracteres no permitidos en sistemas de archivos y extensiones redundantes."""
    limpio = re.sub(r'[\\/*?:"<>|]', "", nombre)
    limpio = limpio.replace("`", "").strip()
    if limpio.lower().endswith(".pdf"):
        limpio = limpio[:-4].strip()
    return limpio


def extraer_texto_inicial(ruta_pdf: str, max_paginas: int = PAGINAS_INICIALES_DEFECTO) -> str:
    """Extrae texto de las primeras páginas para ahorrar tokens y tiempo."""
    from pypdf import PdfReader

    try:
        reader = PdfReader(ruta_pdf)
        texto = ""
        paginas_a_leer = min(max_paginas, len(reader.pages))
        for i in range(paginas_a_leer):
            texto += (reader.pages[i].extract_text() or "") + "\n"
        return texto
    except Exception as exc:
        print(f"[AVISO] Error al leer {os.path.basename(ruta_pdf)}: {exc}")
        return ""


def generar_nombre_con_ia(
    client,
    modelo: str,
    texto: str,
    intentos: int = MAX_REINTENTOS,
) -> str | None:
    """Llama a Gemini con manejo de límites de cuota (Rate Limiting)."""
    prompt = (
        "Analiza el siguiente texto extraído del inicio de un documento académico o artículo. "
        "Genera UN nombre de archivo representativo usando ESTRICTAMENTE este formato: "
        "ApellidoAño_TemaCorto (ejemplo: Vaswani2017_AttentionIsAllYouNeed). "
        "REGLAS ESTRICTAS:\n"
        "- NO incluyas espacios.\n"
        "- NO incluyas la extensión .pdf.\n"
        "- Responde ÚNICAMENTE con el nombre generado, sin texto adicional ni comillas.\n\n"
        f"Texto:\n{texto[:3000]}"
    )

    for intento in range(intentos):
        try:
            response = client.models.generate_content(
                model=modelo,
                contents=prompt,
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
    """
    Agrupa los PDFs (provenientes de 1 archivo, múltiples archivos o carpetas)
    según su carpeta de salida (<CarpetaOrigen>_Renombrados o --output-dir).
    """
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


def procesar_entradas(
    client,
    modelo: str,
    argumentos: list[str],
    max_paginas: int = PAGINAS_INICIALES_DEFECTO,
    output_dir: str | None = None,
) -> int:
    grupos = recolectar_objetivos(argumentos, output_dir=output_dir)
    if not grupos:
        print("[AVISO] No se encontraron archivos PDF válidos en las rutas proporcionadas.")
        return 0

    total_archivos = sum(len(lista) for lista in grupos.values())
    procesados = 0
    renombrados = 0

    for carpeta_salida, lista_pdfs in grupos.items():
        os.makedirs(carpeta_salida, exist_ok=True)
        print(f"\nCarpeta de salida: {carpeta_salida}\n")

        for ruta_original in lista_pdfs:
            procesados += 1
            archivo = os.path.basename(ruta_original)
            print(f"[{procesados}/{total_archivos}] Analizando: {archivo} ...", end=" ", flush=True)

            texto_pdf = extraer_texto_inicial(ruta_original, max_paginas=max_paginas)
            if not texto_pdf.strip():
                print("[OMITIDO - Sin texto]")
                continue

            nuevo_nombre = generar_nombre_con_ia(client, modelo, texto_pdf)

            if nuevo_nombre:
                ruta_nueva = os.path.join(carpeta_salida, f"{nuevo_nombre}.pdf")
                contador = 1
                while os.path.exists(ruta_nueva):
                    ruta_nueva = os.path.join(carpeta_salida, f"{nuevo_nombre}_{contador}.pdf")
                    contador += 1

                shutil.copy2(ruta_original, ruta_nueva)
                renombrados += 1
                print(f"[OK] -> {os.path.basename(ruta_nueva)}")

                if procesados < total_archivos:
                    time.sleep(PAUSA_ENTRE_LLAMADAS_SEG)
            else:
                print("[ERROR - La IA no devolvió nombre]")

    return renombrados


def crear_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="renombrador-pdf",
        description=(
            "Analiza las primeras páginas de PDFs con Google Gemini y crea copias "
            "renombradas con formato ApellidoAño_TemaCorto.pdf."
        ),
    )
    parser.add_argument(
        "paths",
        nargs="+",
        help="Uno o más archivos .pdf o carpetas que contengan PDFs.",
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
    return parser


def main(argv: list[str] | None = None) -> int:
    configurar_consola()
    parser = crear_parser()
    args = parser.parse_args(argv)

    if args.pages < 1:
        print("[ERROR] --pages debe ser mayor o igual a 1.")
        return 1

    try:
        import pypdf  # noqa: F401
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

    client = genai.Client(api_key=api_key)
    procesar_entradas(
        client=client,
        modelo=modelo,
        argumentos=args.paths,
        max_paginas=args.pages,
        output_dir=args.output_dir,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
