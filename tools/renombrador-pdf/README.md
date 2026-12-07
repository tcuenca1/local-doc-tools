# renombrador-pdf

[![Licencia: MIT](https://img.shields.io/badge/Licencia-MIT-blue.svg?style=flat)](../../LICENSE)
[![Python](https://img.shields.io/badge/Python-%3E%3D3.10-3776AB.svg?style=flat)](https://www.python.org/)
[![Google Gemini](https://img.shields.io/badge/Google%20Gemini-API-8E75B2.svg?style=flat)](https://aistudio.google.com/apikey)

Herramienta independiente que analiza el contenido inicial de documentos académicos, reportes o artículos PDF mediante Google Gemini y genera copias normalizadas con el formato `ApellidoAño_TemaCorto.pdf` (por ejemplo, `Vaswani2017_AttentionIsAllYouNeed.pdf`).

---

## Características principales

- **Bajo consumo de tokens:** extrae únicamente las 2 primeras páginas (configurable con `--pages`) para capturar título, autores y resumen.
- **No destructivo:** conserva intactos los archivos originales y guarda copias renombradas en `<Carpeta>_Renombrados/` (o en `--output-dir`).
- **Tolerancia a límites de cuota (`429`):** pausas preventivas y reintentos automáticos para procesar carpetas completas sin interrupciones.
- **Entrada flexible:** admite un PDF individual, múltiples archivos o carpetas enteras.

---

## Puesta en marcha

### Requisitos

- Python 3.10 o superior.
- API Key de [Google AI Studio](https://aistudio.google.com/apikey).

### Instalación y ejecución

#### Instalación selectiva con `pip` (solo esta herramienta)

```bash
pip install "git+https://github.com/tcuenca1/local-doc-tools.git#subdirectory=tools/renombrador-pdf"
```

#### Uso desde carpeta local o `.zip` (Windows Drag & Drop)

1. Copia `.env.example` a `.env` y coloca tu `GEMINI_API_KEY` (si omites este paso, la herramienta te la pedirá la primera vez en consola).
2. Haz doble clic en `Renombrar_PDFs.bat` para crear el acceso directo en el Escritorio o preparar `.venv`.
3. Arrastra PDFs o carpetas sobre el acceso directo.

#### Ejemplos por CLI

```bash
renombrador-pdf ./papers
renombrador-pdf articulo1.pdf articulo2.pdf --model gemini-2.5-flash-lite --output-dir ./renombrados
```

---

## Variables de entorno

| Variable | Obligatoria | Valor por defecto | Descripción |
| :--- | :---: | :--- | :--- |
| `GEMINI_API_KEY` | Sí | — | Clave de API de Google AI Studio. |
| `GEMINI_MODEL` | No | `gemini-2.5-flash-lite` | Modelo de Gemini utilizado para proponer los nombres. |

---

## Licencia y autoría

Distribuido bajo licencia **MIT**. Consulta el archivo [LICENSE](../../LICENSE) para más detalles.

Desarrollado por **Terry Cuenca** ([@tcuenca1](https://github.com/tcuenca1)).
