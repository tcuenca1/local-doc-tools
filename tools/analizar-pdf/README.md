# analizar-pdf

[![Licencia: MIT](https://img.shields.io/badge/Licencia-MIT-blue.svg?style=flat)](../../LICENSE)
[![Python](https://img.shields.io/badge/Python-%3E%3D3.10-3776AB.svg?style=flat)](https://www.python.org/)
[![Google Gemini](https://img.shields.io/badge/Google%20Gemini-File%20API-8E75B2.svg?style=flat)](https://aistudio.google.com/apikey)

Herramienta independiente para transcribir PDFs complejos (artículos científicos, manuales técnicos, libros o reportes con diagramas) a Markdown íntegro mediante Google Gemini File API, conservando fórmulas LaTeX, tablas completas y descripciones técnicas exhaustivas de cada imagen.

---

## Características principales

- **Resumen previo siempre visible:** antes de consumir cuota, muestra total de páginas, rango efectivo, tamaño de bloque y llamadas estimadas a Gemini.
- **Rango de páginas y reanudación (`--from-page`, `--to-page`, `--resume`):** procesa solo las páginas necesarias o continúa desde la última página transcrita sin reprocesar todo el documento.
- **Transcripción literal + visión técnica:** conserva tablas Markdown, fórmulas LaTeX e inserta bloques `[IMAGEN: ...]` detallando gráficos, ejes y diagramas.
- **Uso guiado con flechas (Drag & Drop):** al arrastrar PDFs sobre `Analizar_PDF.bat`, confirma con un `Enter` o ajusta opciones navegando con `↑/↓` sin escribir comandos.
- **Privacidad en Google File API:** elimina automáticamente cada fragmento remoto al terminar cada bloque.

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

1. Copia `.env.example` a `.env` y coloca tu `GEMINI_API_KEY` (si omites este paso, se solicitará en el primer uso).
2. Haz doble clic en `Analizar_PDF.bat` para crear el acceso directo en el Escritorio o preparar `.venv`.
3. Arrastra uno o más `.pdf` (o una carpeta) sobre el acceso directo; revisa la estimación de llamadas y presiona `Enter` para iniciar.

#### Ejemplos por CLI

```bash
analizar-pdf documento.pdf
analizar-pdf libro.pdf --from-page 10 --to-page 30 --pages-per-chunk 3
analizar-pdf libro.pdf --resume --output-dir ./salida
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
