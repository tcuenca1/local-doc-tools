# Local Doc Tools

[![Licencia: MIT](https://img.shields.io/badge/Licencia-MIT-blue.svg?style=flat)](./LICENSE)
[![Python](https://img.shields.io/badge/Python-%3E%3D3.10-3776AB.svg?style=flat)](https://www.python.org/)
[![Google Gemini](https://img.shields.io/badge/Google%20Gemini-API%20Opcional-8E75B2.svg?style=flat)](https://aistudio.google.com/apikey)
[![Plataforma](https://img.shields.io/badge/Plataforma-Windows%20%7C%20CLI-0078D6.svg?style=flat)](#puesta-en-marcha)

Suite modular de utilidades documentales en Python para convertir archivos ofimáticos a Markdown, fusionar documentos en PDF, renombrar artículos académicos con IA y transcribir PDFs complejos con descripción visual técnica. Cada herramienta es **100 % independiente**, sin dependencias cruzadas, para que descargues e instales únicamente la que necesites.

---

## Características principales

- **Independencia total por herramienta:** cada carpeta bajo `tools/` tiene su propio `pyproject.toml`, `requirements.txt`, lanzador `.bat` y documentación; instalar una herramienta no arrastra dependencias de las demás.
- **Dos utilidades 100 % locales (sin API ni internet):** `convertir-md` convierte Office/PDF/HTML a Markdown con censura opcional de nombres propios, y `unir-pdfs` ensambla PDFs y documentos Office/Markdown en un único PDF ordenado naturalmente.
- **Dos utilidades potenciadas con Google Gemini:** `renombrador-pdf` normaliza nombres académicos (`ApellidoAño_TemaCorto.pdf`) y `analizar-pdf` transcribe PDFs complejos por bloques con descripción exhaustiva de gráficos y diagramas.
- **Uso dual (CLI multiplataforma + Drag & Drop en Windows):** funciona desde terminal (`pip install` con comando propio) o mediante lanzadores `.bat` que crean un `.venv` local automático y accesos directos con icono en el Escritorio.
- **Seguridad y privacidad por diseño:** credenciales fuera del repositorio (`.env.example` + `.gitignore`), lista de censura externalizada (`redact_names.txt`) y borrado automático de archivos temporales en la File API de Google.

---

## Arquitectura

El repositorio sigue un diseño de **monorepo modular sin dependencias compartidas** entre herramientas:

| Herramienta | Propósito | Requiere IA / API | Dependencias principales | Documentación |
| :--- | :--- | :---: | :--- | :--- |
| [`analizar-pdf`](./tools/analizar-pdf) | Transcripción literal de PDF + descripción técnica de imágenes a Markdown | Sí (`GEMINI_API_KEY`) | `pymupdf`, `google-genai`, `python-dotenv` | [README](./tools/analizar-pdf/README.md) |
| [`convertir-md`](./tools/convertir-md) | Conversor multiformato a Markdown con anonimización configurable de nombres | No (100 % local) | `markitdown[pdf,docx,pptx,xlsx]` | [README](./tools/convertir-md/README.md) |
| [`renombrador-pdf`](./tools/renombrador-pdf) | Renombrado no destructivo de PDFs a `ApellidoAño_TemaCorto.pdf` | Sí (`GEMINI_API_KEY`) | `pypdf`, `google-genai`, `python-dotenv` | [README](./tools/renombrador-pdf/README.md) |
| [`unir-pdfs`](./tools/unir-pdfs) | Ensamblador de PDF, Word, PowerPoint y Markdown en un solo PDF | No (100 % local) | `pymupdf`, `markdown`, `pywin32` *(solo Windows)* | [README](./tools/unir-pdfs/README.md) |

---

## Puesta en marcha

### Requisitos

- **Python 3.10 o superior** (en Windows, marcado *Add Python to PATH*).
- **Google AI Studio API Key** (`GEMINI_API_KEY`): necesaria **únicamente** si usas `analizar-pdf` o `renombrador-pdf`.
- **Microsoft Word / PowerPoint**: necesarios **únicamente** en Windows si usas `unir-pdfs` para convertir `.doc`, `.docx`, `.ppt`, `.pptx` o `.md` (para unir `.pdf` nativos no hace falta Office).

### Instalación y ejecución

Elige la modalidad que mejor se adapte a tu flujo; en todos los casos puedes usar **solo la herramienta que necesites**:

#### Opción 1: Instalar solo 1 herramienta con `pip` (CLI)

```bash
# Instala únicamente la herramienta que necesites (ej. unir-pdfs):
pip install "git+https://github.com/tcuenca1/local-doc-tools.git#subdirectory=tools/unir-pdfs"

# También disponible para las otras 3 herramientas:
pip install "git+https://github.com/tcuenca1/local-doc-tools.git#subdirectory=tools/convertir-md"
pip install "git+https://github.com/tcuenca1/local-doc-tools.git#subdirectory=tools/renombrador-pdf"
pip install "git+https://github.com/tcuenca1/local-doc-tools.git#subdirectory=tools/analizar-pdf"
```

Una vez instalada, ejecuta su comando directamente:

```bash
unir-pdfs --help
convertir-md --help
renombrador-pdf --help
analizar-pdf --help
```

#### Opción 2: Descargar el `.zip` individual en Windows (Drag & Drop)

1. Descarga únicamente el `.zip` de la herramienta deseada desde la sección de [Releases](https://github.com/tcuenca1/local-doc-tools/releases) (`analizar-pdf.zip`, `convertir-md.zip`, `renombrador-pdf.zip` o `unir-pdfs.zip`).
2. Descomprime la carpeta en cualquier ubicación.
3. Haz **doble clic** sobre su archivo `.bat`:
   - En el primer uso creará automáticamente un entorno virtual `.venv` local e instalará solo sus dependencias.
   - Podrás crear un acceso directo con icono en el Escritorio para arrastrar archivos o carpetas encima.

#### Opción 3: Clonar solo una subcarpeta con `git sparse-checkout`

```bash
git clone --filter=blob:none --sparse https://github.com/tcuenca1/local-doc-tools.git
cd local-doc-tools
git sparse-checkout set tools/convertir-md
cd tools/convertir-md
pip install -e .
```

---

## Estructura del proyecto

```text
local-doc-tools/
├── .github/workflows/
│   └── release-tools.yml   # Empaqueta los 4 .zip independientes al publicar un tag v*
├── tools/
│   ├── analizar-pdf/       # Transcripción literal + análisis visual con Gemini
│   ├── convertir-md/       # Conversión multiformato a Markdown + censura opcional
│   ├── renombrador-pdf/    # Renombrado académico inteligente con Gemini
│   └── unir-pdfs/          # Fusión ordenada de PDFs y documentos Office/MD
├── tests/
│   └── test_tools.py       # Pruebas unitarias y verificación de higiene del repo
├── .gitignore
├── LICENSE
└── README.md
```

---

## Licencia y autoría

Distribuido bajo licencia **MIT**. Consulta el archivo [LICENSE](./LICENSE) para más detalles.

Desarrollado por **Terry Cuenca** ([@tcuenca1](https://github.com/tcuenca1)).
