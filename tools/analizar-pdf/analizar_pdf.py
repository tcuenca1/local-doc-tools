from __future__ import annotations

import argparse
import math
import os
import re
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


def obtener_ruta_salida_base(ruta_pdf: str, output_dir: str | None = None) -> Path:
    ruta_abs = Path(ruta_pdf).resolve()
    directorio = Path(output_dir).resolve() if output_dir else ruta_abs.parent
    directorio.mkdir(parents=True, exist_ok=True)
    return directorio / f"{ruta_abs.stem}_contexto.md"


def obtener_ruta_salida_unica(ruta_pdf: str, output_dir: str | None = None) -> str:
    base_md = obtener_ruta_salida_base(ruta_pdf, output_dir=output_dir)
    base_sin_ext = str(base_md.with_suffix(""))
    candidato = f"{base_sin_ext}.md"
    contador = 1
    while os.path.exists(candidato):
        candidato = f"{base_sin_ext}_{contador}.md"
        contador += 1
    return candidato


def detectar_ultima_pagina_procesada(ruta_md: Path) -> int:
    """Detecta la última página transcrita buscando marcadores `--- [Página X] ---`."""
    if not ruta_md.is_file():
        return 0
    contenido = ruta_md.read_text(encoding="utf-8", errors="ignore")
    coincidencias = re.findall(r"---\s*\[P[aá]gina\s+(\d+)\]\s*---", contenido, flags=re.IGNORECASE)
    if not coincidencias:
        return 0
    return max(int(num) for num in coincidencias)


def calcular_rango_y_llamadas(
    total_paginas: int,
    from_page: int | None,
    to_page: int | None,
    paginas_por_bloque: int,
    ultima_reanudada: int = 0,
) -> tuple[int, int, int]:
    """Devuelve (pagina_inicio_1based, pagina_fin_1based, cantidad_llamadas_api)."""
    if total_paginas <= 0:
        return 0, 0, 0
    inicio = max(1, from_page or 1, ultima_reanudada + 1)
    fin = min(total_paginas, to_page or total_paginas)
    if inicio > fin:
        return inicio, fin, 0
    paginas_objetivo = fin - inicio + 1
    llamadas = math.ceil(paginas_objetivo / max(1, paginas_por_bloque))
    return inicio, fin, llamadas


def extraer_bloque_pdf_temporal(doc_origen, pag_inicio: int, pag_fin: int) -> str:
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


def inspeccionar_plan_pdfs(
    lista_pdfs: list[str],
    paginas_por_bloque: int,
    from_page: int | None,
    to_page: int | None,
    resume: bool,
    output_dir: str | None,
) -> list[dict]:
    import pymupdf as fitz

    plan: list[dict] = []
    for ruta in lista_pdfs:
        try:
            doc = fitz.open(ruta)
            total = len(doc)
            doc.close()
        except Exception as exc:
            plan.append({"ruta": ruta, "error": str(exc), "total": 0, "llamadas": 0})
            continue

        ruta_base = obtener_ruta_salida_base(ruta, output_dir=output_dir)
        ultima = detectar_ultima_pagina_procesada(ruta_base) if resume else 0
        ini, fin, llamadas = calcular_rango_y_llamadas(
            total_paginas=total,
            from_page=from_page,
            to_page=to_page,
            paginas_por_bloque=paginas_por_bloque,
            ultima_reanudada=ultima,
        )
        plan.append(
            {
                "ruta": ruta,
                "total": total,
                "inicio": ini,
                "fin": fin,
                "llamadas": llamadas,
                "ultima_reanudada": ultima,
                "ruta_base": ruta_base,
                "error": None,
            }
        )
    return plan


def imprimir_resumen_plan(plan: list[dict], modelo: str, paginas_por_bloque: int, resume: bool) -> int:
    total_llamadas = sum(item["llamadas"] for item in plan)
    print("\n=======================================================")
    print(" RESUMEN PREVIO DE ANÁLISIS (ESTIMACIÓN DE LLAMADAS)")
    print("=======================================================")
    print(f"  Modelo: {modelo} | Páginas por bloque: {paginas_por_bloque} | Reanudar: {'Sí' if resume else 'No'}")
    for item in plan:
        nombre = os.path.basename(item["ruta"])
        if item["error"]:
            print(f"  - {nombre}: [ERROR al abrir: {item['error']}]")
        elif item["llamadas"] == 0:
            print(f"  - {nombre}: sin páginas pendientes (total {item['total']} págs.)")
        else:
            extra = f" (reanuda tras pág. {item['ultima_reanudada']})" if item["ultima_reanudada"] else ""
            print(
                f"  - {nombre}: págs. {item['inicio']}-{item['fin']} de {item['total']}"
                f" -> {item['llamadas']} llamada(s) a Gemini{extra}"
            )
    print(f"  Total estimado de llamadas a la API: {total_llamadas}")
    print("=======================================================")
    return total_llamadas


def procesar_pdf(
    client,
    modelo: str,
    item_plan: dict,
    paginas_por_bloque: int = PAGINAS_POR_BLOQUE_DEFECTO,
    resume: bool = False,
    output_dir: str | None = None,
) -> str | None:
    import pymupdf as fitz

    ruta_pdf = item_plan["ruta"]
    nombre_archivo = os.path.basename(ruta_pdf)

    if item_plan["error"] or item_plan["llamadas"] == 0:
        print(f"\n[OMITIDO] {nombre_archivo}: no hay páginas pendientes por procesar.")
        return None

    doc = fitz.open(ruta_pdf)
    total_paginas = item_plan["total"]
    pag_ini_1 = item_plan["inicio"]
    pag_fin_1 = item_plan["fin"]

    if resume and item_plan["ruta_base"].exists():
        ruta_salida = str(item_plan["ruta_base"])
        print(f"\nReanudando '{nombre_archivo}' en: {os.path.basename(ruta_salida)}")
    else:
        ruta_salida = obtener_ruta_salida_unica(ruta_pdf, output_dir=output_dir)
        encabezado = (
            f"# Transcripción Íntegra y Contexto Visual: {nombre_archivo}\n\n"
            f"- **Archivo origen**: `{nombre_archivo}`\n"
            f"- **Total de páginas**: {total_paginas}\n"
            f"- **Rango procesado**: {pag_ini_1}-{pag_fin_1}\n"
            f"- **Modelo de extracción**: `{modelo}`\n\n"
            f"---\n\n"
        )
        with open(ruta_salida, "w", encoding="utf-8") as f_out:
            f_out.write(encabezado)
        print(f"\nProcesando '{nombre_archivo}' -> {os.path.basename(ruta_salida)}")

    try:
        inicio_idx = pag_ini_1 - 1
        fin_idx_max = pag_fin_1 - 1
        for inicio in range(inicio_idx, fin_idx_max + 1, paginas_por_bloque):
            fin = min(inicio + paginas_por_bloque - 1, fin_idx_max)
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

            if fin < fin_idx_max:
                time.sleep(PAUSA_ENTRE_LLAMADAS_SEG)
    finally:
        doc.close()

    print(f"[OK] Finalizado: {ruta_salida}")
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


def configurar_interactivo(args: argparse.Namespace, lista_pdfs: list[str], modelo: str) -> tuple[bool, list[dict]]:
    plan = inspeccionar_plan_pdfs(
        lista_pdfs,
        paginas_por_bloque=args.pages_per_chunk,
        from_page=args.from_page,
        to_page=args.to_page,
        resume=args.resume,
        output_dir=args.output_dir,
    )
    imprimir_resumen_plan(plan, modelo, args.pages_per_chunk, args.resume)

    while True:
        opcion = elegir_opcion_flechas(
            "¿Cómo deseas continuar?",
            [
                "Ejecutar ahora con esta configuración",
                "Configurar opciones (rango de páginas, bloque o reanudación)",
                "Cancelar",
            ],
            indice_inicial=0,
        )
        if opcion == 0:
            return True, plan
        if opcion == 2 or opcion < 0:
            return False, plan

        desde_txt = input(
            f"\nPágina inicial (Enter = {args.from_page or 1}): "
        ).strip()
        if desde_txt.isdigit() and int(desde_txt) >= 1:
            args.from_page = int(desde_txt)

        hasta_txt = input(
            f"Página final (Enter = {args.to_page or 'última'}): "
        ).strip()
        if hasta_txt.isdigit() and int(hasta_txt) >= 1:
            args.to_page = int(hasta_txt)

        bloque_txt = input(
            f"Páginas por bloque (Enter = {args.pages_per_chunk}): "
        ).strip()
        if bloque_txt.isdigit() and int(bloque_txt) >= 1:
            args.pages_per_chunk = int(bloque_txt)

        reanudar_idx = elegir_opcion_flechas(
            "¿Reanudar si ya existe un archivo *_contexto.md previo?",
            ["Sí, reanudar desde la última página procesada", "No, crear un archivo nuevo"],
            indice_inicial=0 if args.resume else 1,
        )
        args.resume = reanudar_idx == 0

        plan = inspeccionar_plan_pdfs(
            lista_pdfs,
            paginas_por_bloque=args.pages_per_chunk,
            from_page=args.from_page,
            to_page=args.to_page,
            resume=args.resume,
            output_dir=args.output_dir,
        )
        imprimir_resumen_plan(plan, modelo, args.pages_per_chunk, args.resume)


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
        "--from-page",
        type=int,
        default=None,
        help="Página inicial (base 1) desde la cual transcribir.",
    )
    parser.add_argument(
        "--to-page",
        type=int,
        default=None,
        help="Página final (base 1) hasta la cual transcribir.",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Continúa en el archivo *_contexto.md existente desde la última página procesada.",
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
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Muestra menú guiado con flechas antes de ejecutar (usado por el lanzador .bat).",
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

    if args.interactive and sys.stdin.isatty():
        continuar, plan = configurar_interactivo(args, lista_pdfs, modelo)
        if not continuar:
            print("\nOperación cancelada por el usuario.")
            return 0
    else:
        plan = inspeccionar_plan_pdfs(
            lista_pdfs,
            paginas_por_bloque=args.pages_per_chunk,
            from_page=args.from_page,
            to_page=args.to_page,
            resume=args.resume,
            output_dir=args.output_dir,
        )
        imprimir_resumen_plan(plan, modelo, args.pages_per_chunk, args.resume)

    client = genai.Client(api_key=api_key)
    for item in plan:
        procesar_pdf(
            client=client,
            modelo=modelo,
            item_plan=item,
            paginas_por_bloque=args.pages_per_chunk,
            resume=args.resume,
            output_dir=args.output_dir,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
