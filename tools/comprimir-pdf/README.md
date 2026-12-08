# comprimir-pdf

[![Licencia: MIT](https://img.shields.io/badge/Licencia-MIT-blue.svg?style=flat)](../../LICENSE)
[![Python](https://img.shields.io/badge/Python-%3E%3D3.10-3776AB.svg?style=flat)](https://www.python.org/)
[![Offline](https://img.shields.io/badge/Ejecución-100%25%20Local-2EA44F.svg?style=flat)](#características-principales)

Herramienta independiente y 100 % local para reducir el peso de archivos PDF mediante limpieza estructural y optimización de imágenes embebidas, ideal para portales con límite estricto de tamaño.

---

## Características principales

- **Tres niveles configurables (`--level`):**
  - `ligero`: limpieza de objetos duplicados y compresión `deflate` sin pérdida visual.
  - `equilibrado` *(por defecto)*: limpieza + optimización de imágenes (máx. 150 DPI, calidad 75).
  - `maximo`: máxima reducción de peso (máx. 110 DPI, calidad 55).
- **Reporte de ahorro inmediato:** muestra el tamaño original, el tamaño final y el porcentaje ahorrado por archivo y en total.
- **Uso guiado con flechas (Drag & Drop):** arrastra uno o más PDFs sobre `Comprimir_PDF.bat` y elige el nivel con `↑/↓` y `Enter`.
- **No destructivo:** conserva intacto el original y guarda `<nombre>_comprimido.pdf`.

---

## Puesta en marcha

### Requisitos

- Python 3.10 o superior.

### Instalación y ejecución

#### Instalación selectiva con `pip` (solo esta herramienta)

```bash
pip install "git+https://github.com/tcuenca1/local-doc-tools.git#subdirectory=tools/comprimir-pdf"
```

#### Uso desde carpeta local o `.zip` (Windows Drag & Drop)

1. Haz doble clic en `Comprimir_PDF.bat` para crear el acceso directo en el Escritorio o preparar `.venv`.
2. Arrastra PDFs o carpetas sobre el acceso directo y elige el nivel con `↑/↓` + `Enter`.

#### Ejemplos por CLI

```bash
comprimir-pdf informe_pesado.pdf
comprimir-pdf ./entregas --level maximo --output-dir ./comprimidos
```

---

## Licencia y autoría

Distribuido bajo licencia **MIT**. Consulta el archivo [LICENSE](../../LICENSE) para más detalles.

Desarrollado por **Terry Cuenca** ([@tcuenca1](https://github.com/tcuenca1)).
