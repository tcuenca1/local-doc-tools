# analizar-pdf

[![Licencia: MIT](https://img.shields.io/badge/Licencia-MIT-blue.svg?style=flat)](../../LICENSE)
[![Python](https://img.shields.io/badge/Python-%3E%3D3.10-3776AB.svg?style=flat)](https://www.python.org/)
[![Google Gemini](https://img.shields.io/badge/Google%20Gemini-File%20API-8E75B2.svg?style=flat)](https://aistudio.google.com/apikey)

Herramienta independiente para transcribir PDFs complejos (artículos científicos, manuales técnicos, libros o reportes con diagramas) a Markdown íntegro mediante Google Gemini File API, conservando fórmulas LaTeX, tablas completas y descripciones técnicas exhaustivas de cada imagen.

---

## Características principales

- **Transcripción literal sin resúmenes:** conserva párrafos, listas, notas al pie, tablas Markdown y fórmulas matemáticas en LaTeX.
- **Descripción visual técnica:** inserta bloques `[IMAGEN: ...]` detallando ejes, valores, flechas, componentes y relaciones de gráficos o diagramas.
- **Procesamiento por bloques con guardado incremental:** divide el PDF con `PyMuPDF` (3 páginas por bloque por defecto) y escribe el progreso en disco conforme avanza.
- **Privacidad en Google File API:** elimina automáticamente cada fragmento remoto de los servidores de Google en un bloque `finally`.
- **Resiliencia ante cuota (`429`):** reintentos automáticos con pausa programada sin perder las páginas ya procesadas.

---

## Puesta en marcha

### Requisitos

- Python 3.10 o superior.
- API Key de [Google AI Studio](https://aistudio.google.com/apikey).

### Instalación y ejecución

#### Instalación selectiva con `pip` (solo esta herramienta)

```bash
pip install "git+https://github.com/tcuenca1/local-doc-tools.git#subdirectory=tools/analizar-pdf"
```

#### Uso desde carpeta local o `.zip` (Windows Drag & Drop)

1. Copia `.env.example` a `.env` y coloca tu `GEMINI_API_KEY` (si omites este paso, la herramienta te la pedirá la primera vez en consola).
2. Haz doble clic en `Analizar_PDF.bat` para crear el acceso directo en el Escritorio o preparar el entorno local `.venv`.
3. Arrastra uno o más `.pdf` (o una carpeta) sobre el acceso directo.

#### Ejemplos por CLI

```bash
analizar-pdf documento.pdf
analizar-pdf ./carpeta_pdfs --model gemini-2.5-flash --pages-per-chunk 3 --output-dir ./salida
```

---

## Variables de entorno

| Variable | Obligatoria | Valor por defecto | Descripción |
| :--- | :---: | :--- | :--- |
| `GEMINI_API_KEY` | Sí | — | Clave de API de Google AI Studio. |
| `GEMINI_MODEL` | No | `gemini-2.5-flash` | Modelo multimodal de Gemini utilizado para la transcripción. |

---

## Licencia y autoría

Distribuido bajo licencia **MIT**. Consulta el archivo [LICENSE](../../LICENSE) para más detalles.

Desarrollado por **Terry Cuenca** ([@tcuenca1](https://github.com/tcuenca1)).
