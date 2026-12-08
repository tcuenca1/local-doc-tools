# renombrador-pdf

[![Licencia: MIT](https://img.shields.io/badge/Licencia-MIT-blue.svg?style=flat)](../../LICENSE)
[![Python](https://img.shields.io/badge/Python-%3E%3D3.10-3776AB.svg?style=flat)](https://www.python.org/)
[![Google Gemini](https://img.shields.io/badge/Google%20Gemini-API-8E75B2.svg?style=flat)](https://aistudio.google.com/apikey)

Herramienta independiente que analiza documentos académicos, reportes o artículos PDF mediante PyMuPDF y Google Gemini, genera una vista previa de nombres normalizados y crea copias no destructivas junto con un `manifest.csv`.

---

## Características principales

- **Vista previa antes de copiar:** muestra la tabla `original -> renombrado` y permite confirmar con flechas/Enter (o simular en CLI con `--dry-run`).
- **Plantillas de nombre configurables (`--format`):** `ApellidoAño_Tema` *(defecto)*, `Año_Apellido_Tema`, `Tema_Año` y `Autor_Titulo`.
- **Soporte para PDFs escaneados:** si el PDF no tiene texto seleccionable, envía automáticamente la primera página en modo multimodal a Gemini.
- **Trazabilidad con `manifest.csv`:** registra en CSV el mapeo exacto entre el nombre original y el renombrado.
- **No destructivo:** conserva intactos los archivos originales y guarda copias en `<Carpeta>_Renombrados/`.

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

1. Copia `.env.example` a `.env` y coloca tu `GEMINI_API_KEY` (o ingrésala la primera vez en consola).
2. Haz doble clic en `Renombrar_PDFs.bat` para crear el acceso directo en el Escritorio o preparar `.venv`.
3. Arrastra PDFs o carpetas sobre el acceso directo; revisa la tabla propuesta y presiona `Enter` para confirmar.

#### Ejemplos por CLI

```bash
renombrador-pdf ./papers --dry-run
renombrador-pdf ./papers --format Año_Apellido_Tema --output-dir ./renombrados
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
