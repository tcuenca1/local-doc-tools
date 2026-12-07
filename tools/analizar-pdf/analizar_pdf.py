from __future__ import annotations

import argparse
import os
import sys
import tempfile
import time
from pathlib import Path

MODELO_POR_DEFECTO = "gemini-2.5-flash"
PAGINAS_POR_BLOQUE_DEFECTO = 3
PAUSA_ENTRE_LLAMADAS_SEG = 4
PAUSA_CUOTA_429_SEG = 32
MAX_REINTENTOS = 4

SYSTEM_PROMPT = (
    "Eres un motor experto de transcripción documental literal y análisis visual técnico. "
    "Tu objetivo es convertir páginas de documentos PDF en formato Markdown estructurado "
    "para que sirvan como contexto completo y autosuficiente a otro modelo de lenguaje.\n\n"
    "REGLAS ESTRICTAS E INQUEBRANTABLES:\n"
    "1. PROHIBIDO RESUMIR, OMITIR O PARAFRASEAR: Transcribe el texto palabra por palabra, "
    "conservando todos los párrafos, notas al pie, citas, listas, código y datos numéricos.\n"
    "2. JERARQUÍA Y FORMATO: Respeta títulos y subtítulos usando #, ##, ###. Usa listas y negritas "
    "según el documento original. Si hay fórmulas matemáticas, escríbelas en formato LaTeX ($...$ o $$...$$).\n"
    "3. TABLAS: Reconstruye todas las tablas íntegramente usando sintaxis de tablas Markdown con todas sus filas y columnas.\n"
    "4. IMÁGENES, GRÁFICOS Y DIAGRAMAS: Cuando aparezca cualquier elemento visual no textual "
    "(gráfico, diagrama de flujo, arquitectura, captura, fotografía o ilustración), NO lo omitas. "
    "Inserta exactamente en su posición el siguiente bloque detallado:\n"
    "   [IMAGEN: <Título o pie de figura si existe> | Descripción técnica exhaustiva: "
    "<describe todos los componentes visuales, ejes, etiquetas, valores numéricos, flechas de flujo, "
    "relaciones y conclusiones visuales para que un lector sin acceso a la imagen comprenda el 100% de su información>]\n"
    "5. NO envuelvas toda tu respuesta en un bloque de código ```markdown. Devuelve directamente el contenido Markdown."
)


def configurar_consola() -> None:
    if os.name == "nt":
        os.system("chcp 65001 > nul")
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def cargar_entorno(env_file: str | None = None) -> Path:
    """Carga variables desde --env-file, carpeta local, carpeta padre o directorio actual."""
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
    """Resuelve (api_key, modelo) desde variables de entorno o prompt interactivo si hay TTY."""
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


def obtener_ruta_salida_unica(ruta_pdf: str, output_dir: str | None = None) -> str:
    """Genera una ruta .md única sin sobrescribir archivos existentes."""
    ruta_abs = Path(ruta_pdf).resolve()
    directorio = Path(output_dir).resolve() if output_dir else ruta_abs.parent
    directorio.mkdir(parents=True, exist_ok=True)

    base = directorio / f"{ruta_abs.stem}_contexto"
    candidato = f"{base}.md"
    contador = 1
    while os.path.exists(candidato):
        candidato = f"{base}_{contador}.md"
        contador += 1
    return candidato


def extraer_bloque_pdf_temporal(doc_origen, pag_inicio: int, pag_fin: int) -> str:
    """Crea un PDF temporal con el rango de páginas [pag_inicio, pag_fin] (base 0)."""
    import pymupdf as fitz

    fd, ruta_temp = tempfile.mkstemp(
        suffix=".pdf",
        prefix=f"chunk_{pag_inicio + 1}_{pag_fin + 1}_",
    )
    os.close(fd)
    doc_bloque = fitz.open()
    try:
        doc_bloque.insert_pdf(doc_origen, from_page=pag_inicio, to_page=pag_fin)
        doc_bloque.save(ruta_temp)
    finally:
        doc_bloque.close()
    return ruta_temp


def transcribir_bloque_con_ia(
    client,
    modelo: str,
    ruta_chunk_pdf: str,
    num_pag_inicio: int,
    num_pag_fin: int,
) -> str:
    """Sube el bloque PDF a la File API, solicita transcripción literal y elimina el archivo remoto."""
    from google.genai import types

    archivo_remoto = None
    try:
        archivo_remoto = client.files.upload(
            file=ruta_chunk_pdf,
            config=types.UploadFileConfig(mime_type="application/pdf"),
        )

        while archivo_remoto.state and archivo_remoto.state.name == "PROCESSING":
            time.sleep(1)
            archivo_remoto = client.files.get(name=archivo_remoto.name)

        prompt_bloque = (
            f"Transcribe íntegramente y SIN RESUMIR todas las páginas de este fragmento PDF "
            f"(correspondientes a las páginas {num_pag_inicio} a {num_pag_fin} del documento original). "
            f"Al inicio de cada página del fragmento, coloca un separador claro: "
            f"`--- [Página X] ---` (usando la numeración {num_pag_inicio} a {num_pag_fin}). "
            f"Recuerda transcribir cada párrafo palabra por palabra y detallar exhaustivamente "
            f"cualquier imagen, gráfico o tabla usando [IMAGEN: ...]."
        )

        for intento in range(1, MAX_REINTENTOS + 1):
            try:
                respuesta = client.models.generate_content(
                    model=modelo,
                    contents=[archivo_remoto, prompt_bloque],
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        temperature=0.1,
                        max_output_tokens=8192,
                    ),
                )
                if respuesta and respuesta.text:
                    return respuesta.text.strip()
                return (
                    f"\n> [ADVERTENCIA: Respuesta vacía de la IA en páginas "
                    f"{num_pag_inicio}-{num_pag_fin}]\n"
                )
            except Exception as exc:
                msg = str(exc)
                if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
                    print(
                        f"\n   [Límite de cuota (429). Pausando {PAUSA_CUOTA_429_SEG}s... "
                        f"Intento {intento}/{MAX_REINTENTOS}]",
                        end=" ",
                        flush=True,
                    )
                    time.sleep(PAUSA_CUOTA_429_SEG)
                else:
                    print(
                        f"\n   [Error en llamada API (Intento {intento}/{MAX_REINTENTOS}): {exc}]",
                        end=" ",
                        flush=True,
                    )
                    if intento < MAX_REINTENTOS:
                        time.sleep(5)
                    else:
                        raise

        return (
            f"\n> [ERROR: No se pudo transcribir el bloque de páginas "
            f"{num_pag_inicio}-{num_pag_fin} tras {MAX_REINTENTOS} intentos]\n"
        )
    finally:
        if archivo_remoto is not None:
            try:
                client.files.delete(name=archivo_remoto.name)
            except Exception as exc_del:
                print(
                    f"\n   [Aviso: No se pudo eliminar archivo remoto "
                    f"{archivo_remoto.name}: {exc_del}]"
                )


def procesar_pdf(
    client,
    modelo: str,
    ruta_pdf: str,
    paginas_por_bloque: int = PAGINAS_POR_BLOQUE_DEFECTO,
    output_dir: str | None = None,
) -> str | None:
    import pymupdf as fitz

    nombre_archivo = os.path.basename(ruta_pdf)
    print("\n=======================================================")
    print(f"Procesando: {nombre_archivo}")
    print("=======================================================")

    try:
        doc = fitz.open(ruta_pdf)
    except Exception as exc:
        print(f"[ERROR] No se pudo abrir el PDF '{nombre_archivo}': {exc}")
        return None

    total_paginas = len(doc)
    if total_paginas == 0:
        print(f"[AVISO] El archivo '{nombre_archivo}' no contiene páginas.")
        doc.close()
        return None

    ruta_salida = obtener_ruta_salida_unica(ruta_pdf, output_dir=output_dir)
    print(f"Total de páginas: {total_paginas} (bloques de {paginas_por_bloque} págs.)")
    print(f"Modelo: {modelo}")
    print(f"Archivo de salida: {os.path.basename(ruta_salida)}\n")

    encabezado = (
        f"# Transcripción Íntegra y Contexto Visual: {nombre_archivo}\n\n"
        f"- **Archivo origen**: `{nombre_archivo}`\n"
        f"- **Total de páginas**: {total_paginas}\n"
        f"- **Modelo de extracción**: `{modelo}`\n\n"
        f"---\n\n"
    )
    with open(ruta_salida, "w", encoding="utf-8") as f_out:
        f_out.write(encabezado)

    try:
        for inicio in range(0, total_paginas, paginas_por_bloque):
            fin = min(inicio + paginas_por_bloque - 1, total_paginas - 1)
            pag_humana_ini = inicio + 1
            pag_humana_fin = fin + 1

            print(
                f"  -> Analizando páginas {pag_humana_ini} a {pag_humana_fin} de {total_paginas} ...",
                end=" ",
                flush=True,
            )
            ruta_temp_chunk = None
            try:
                ruta_temp_chunk = extraer_bloque_pdf_temporal(doc, inicio, fin)
                texto_md_bloque = transcribir_bloque_con_ia(
                    client,
                    modelo,
                    ruta_temp_chunk,
                    pag_humana_ini,
                    pag_humana_fin,
                )

                with open(ruta_salida, "a", encoding="utf-8") as f_out:
                    f_out.write(f"\n\n{texto_md_bloque}\n\n")

                print("[OK]")
            except Exception as exc_bloque:
                print(f"[ERROR: {exc_bloque}]")
                with open(ruta_salida, "a", encoding="utf-8") as f_out:
                    f_out.write(
                        f"\n\n> **[ERROR EN PÁGINAS {pag_humana_ini}-{pag_humana_fin}: "
                        f"{exc_bloque}]**\n\n"
                    )
            finally:
                if ruta_temp_chunk and os.path.exists(ruta_temp_chunk):
                    try:
                        os.remove(ruta_temp_chunk)
                    except OSError:
                        pass

            if fin + 1 < total_paginas:
                time.sleep(PAUSA_ENTRE_LLAMADAS_SEG)
    finally:
        doc.close()

    print(f"\n[OK] Finalizado: {ruta_salida}")
    return ruta_salida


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


def crear_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="analizar-pdf",
        description=(
            "Transcribe PDFs complejos a Markdown conservando tablas, fórmulas LaTeX "
            "y descripciones técnicas de imágenes mediante Google Gemini File API."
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
        "--pages-per-chunk",
        type=int,
        default=PAGINAS_POR_BLOQUE_DEFECTO,
        help=f"Número de páginas por bloque enviado a la API (por defecto {PAGINAS_POR_BLOQUE_DEFECTO}).",
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Directorio opcional donde guardar los archivos *_contexto.md generados.",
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

    if args.pages_per_chunk < 1:
        print("[ERROR] --pages-per-chunk debe ser mayor o igual a 1.")
        return 1

    lista_pdfs = recolectar_pdfs(args.paths)
    if not lista_pdfs:
        print("[AVISO] No se encontraron archivos .pdf válidos en las rutas proporcionadas.")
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

    client = genai.Client(api_key=api_key)
    for pdf_path in lista_pdfs:
        procesar_pdf(
            client=client,
            modelo=modelo,
            ruta_pdf=pdf_path,
            paginas_por_bloque=args.pages_per_chunk,
            output_dir=args.output_dir,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
