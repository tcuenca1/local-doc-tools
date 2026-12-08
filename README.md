# Local Doc Tools

[![Licencia: MIT](https://img.shields.io/badge/Licencia-MIT-blue.svg?style=flat)](./LICENSE)
[![Python](https://img.shields.io/badge/Python-%3E%3D3.10-3776AB.svg?style=flat)](https://www.python.org/)
[![Google Gemini](https://img.shields.io/badge/Google%20Gemini-API%20Opcional-8E75B2.svg?style=flat)](https://aistudio.google.com/apikey)
[![Plataforma](https://img.shields.io/badge/Plataforma-Windows%20%7C%20CLI-0078D6.svg?style=flat)](#puesta-en-marcha)

Suite modular de utilidades documentales en Python para convertir archivos ofimáticos a Markdown, unir, dividir y comprimir PDFs localmente, renombrar artículos académicos con IA y transcribir PDFs complejos con descripción visual técnica. Cada herramienta es **100 % independiente**, sin dependencias cruzadas, para que descargues e instales únicamente la que necesites.

---

## Características principales

- **Independencia total por herramienta:** cada carpeta bajo `tools/` tiene su propio `pyproject.toml`, `requirements.txt`, lanzador `.bat`, icono y documentación; instalar una herramienta no arrastra dependencias de las demás.
- **Drag & Drop guiado con flechas (sin comandos):** al arrastrar archivos sobre cualquier `.bat`, se muestra un resumen previo y basta con presionar `Enter` para ejecutar con valores por defecto o navegar con `↑/↓` para ajustar opciones.
- **Cuatro utilidades 100 % locales (sin API ni internet):** `convertir-md` (Office/PDF a Markdown + censura de nombres/PII), `unir-pdfs` (PDF + imágenes + Office/LibreOffice con marcadores), `dividir-pdf` (rangos, bloques o capítulos) y `comprimir-pdf` (3 niveles de reducción de peso).
- **Dos utilidades potenciadas con Google Gemini:** `renombrador-pdf` (vista previa, `manifest.csv`, plantillas y soporte de PDFs escaneados) y `analizar-pdf` (estimación de llamadas, rango de páginas, reanudación y visión técnica de diagramas).
- **Motor PDF unificado y privacidad por diseño:** todas las herramientas PDF usan `PyMuPDF`, las credenciales viven fuera del repositorio (`.env.example` + `.gitignore`) y las listas de censura se configuran externamente (`redact_names.txt`).

---

## Arquitectura

El repositorio sigue un diseño de **monorepo modular sin dependencias compartidas** entre herramientas:

| Herramienta | Propósito | Requiere IA / API | Dependencias principales | Documentación |
| :--- | :--- | :---: | :--- | :--- |
| [`analizar-pdf`](./tools/analizar-pdf) | Transcripción literal de PDF + descripción visual a Markdown (rango y reanudación) | Sí (`GEMINI_API_KEY`) | `pymupdf`, `google-genai`, `python-dotenv` | [README](./tools/analizar-pdf/README.md) |
| [`comprimir-pdf`](./tools/comprimir-pdf) | Reducción de peso de PDFs en 3 niveles (`ligero`, `equilibrado`, `maximo`) | No (100 % local) | `pymupdf` | [README](./tools/comprimir-pdf/README.md) |
| [`convertir-md`](./tools/convertir-md) | Conversor multiformato a Markdown con censura opcional de nombres y PII | No (100 % local) | `markitdown[pdf,docx,pptx,xlsx]` | [README](./tools/convertir-md/README.md) |
| [`dividir-pdf`](./tools/dividir-pdf) | División de PDFs por rangos, cada N páginas o por capítulos/marcadores | No (100 % local) | `pymupdf` | [README](./tools/dividir-pdf/README.md) |
| [`renombrador-pdf`](./tools/renombrador-pdf) | Renombrado no destructivo con vista previa, `manifest.csv` y fallback OCR | Sí (`GEMINI_API_KEY`) | `pymupdf`, `google-genai`, `python-dotenv` | [README](./tools/renombrador-pdf/README.md) |
| [`unir-pdfs`](./tools/unir-pdfs) | Fusión ordenada de PDFs, imágenes y Office/MD con marcadores automáticos | No (100 % local) | `pymupdf`, `markdown`, `pywin32` *(solo Windows)* | [README](./tools/unir-pdfs/README.md) |

---

## Puesta en marcha

### Requisitos

- **Python 3.10 o superior** (en Windows, marcado *Add Python to PATH*).
- **Google AI Studio API Key** (`GEMINI_API_KEY`): necesaria **únicamente** si usas `analizar-pdf` o `renombrador-pdf`.
- **Microsoft Office (Windows) o LibreOffice (`soffice`)**: necesarios **únicamente** si usas `unir-pdfs` para convertir `.doc`, `.docx`, `.ppt`, `.pptx` o `.md` (para unir `.pdf` e imágenes no hace falta Office).

### Instalación y ejecución

Elige la modalidad que mejor se adapte a tu flujo; en todos los casos puedes usar **solo la herramienta que necesites**:

#### Opción 1: Instalar solo 1 herramienta con `pip` (CLI)

```bash
# Instala únicamente la herramienta que necesites:
pip install "git+https://github.com/tcuenca1/local-doc-tools.git#subdirectory=tools/unir-pdfs"
pip install "git+https://github.com/tcuenca1/local-doc-tools.git#subdirectory=tools/dividir-pdf"
pip install "git+https://github.com/tcuenca1/local-doc-tools.git#subdirectory=tools/comprimir-pdf"
pip install "git+https://github.com/tcuenca1/local-doc-tools.git#subdirectory=tools/convertir-md"
pip install "git+https://github.com/tcuenca1/local-doc-tools.git#subdirectory=tools/renombrador-pdf"
pip install "git+https://github.com/tcuenca1/local-doc-tools.git#subdirectory=tools/analizar-pdf"
```

Una vez instalada, ejecuta su comando directamente:

```bash
unir-pdfs --help
dividir-pdf --help
comprimir-pdf --help
convertir-md --help
renombrador-pdf --help
analizar-pdf --help
```

#### Opción 2: Descargar el `.zip` individual en Windows (Drag & Drop)

1. Descarga únicamente el `.zip` de la herramienta deseada desde la sección de [Releases](https://github.com/tcuenca1/local-doc-tools/releases).
2. Descomprime la carpeta en cualquier ubicación.
3. Haz **doble clic** sobre su archivo `.bat` para crear el acceso directo con icono en el Escritorio (en el primer uso crea automáticamente un `.venv` local solo con sus dependencias).
4. Arrastra tus archivos o carpetas sobre el acceso directo y confirma con `Enter` (o usa las flechas `↑/↓` para ajustar opciones).

#### Opción 3: Clonar solo una subcarpeta con `git sparse-checkout`

```bash
git clone --filter=blob:none --sparse https://github.com/tcuenca1/local-doc-tools.git
cd local-doc-tools
git sparse-checkout set tools/dividir-pdf
cd tools/dividir-pdf
pip install -e .
```

---

## Estructura del proyecto

```text
local-doc-tools/
├── .github/workflows/
│   ├── ci.yml              # Pruebas unitarias y verificación de los 6 paquetes (Windows + Ubuntu)
│   └── release-tools.yml   # Empaqueta los 6 .zip independientes al publicar un tag v*
├── tools/
│   ├── analizar-pdf/       # Transcripción literal + análisis visual con Gemini
│   ├── comprimir-pdf/      # Reducción de peso de PDFs en 3 niveles
│   ├── convertir-md/       # Conversión multiformato a Markdown + censura de nombres y PII
│   ├── dividir-pdf/        # División de PDFs por rangos, cada N páginas o capítulos
│   ├── renombrador-pdf/    # Renombrado académico inteligente con vista previa y manifest.csv
│   └── unir-pdfs/          # Fusión ordenada de PDFs, imágenes y Office/MD con marcadores
├── tests/
│   └── test_tools.py       # Pruebas unitarias y auditoría de higiene del repositorio
├── .gitattributes
├── .gitignore
├── LICENSE
└── README.md
```

---

## Licencia y autoría

Distribuido bajo licencia **MIT**. Consulta el archivo [LICENSE](./LICENSE) para más detalles.

Desarrollado por **Terry Cuenca** ([@tcuenca1](https://github.com/tcuenca1)).
