# dividir-pdf

[![Licencia: MIT](https://img.shields.io/badge/Licencia-MIT-blue.svg?style=flat)](../../LICENSE)
[![Python](https://img.shields.io/badge/Python-%3E%3D3.10-3776AB.svg?style=flat)](https://www.python.org/)
[![Offline](https://img.shields.io/badge/Ejecución-100%25%20Local-2EA44F.svg?style=flat)](#características-principales)

Herramienta independiente y 100 % local para dividir archivos PDF por rangos específicos, bloques de N páginas, página por página o automáticamente por capítulos/marcadores.

---

## Características principales

- **Cuatro modos de división:** por rangos (`1-5, 6-10`), cada `N` páginas, página por página o por marcadores/capítulos de nivel 1 (`--by-bookmarks`).
- **Uso guiado con flechas (Drag & Drop):** arrastra un PDF sobre `Dividir_PDF.bat` y elige el modo con `↑/↓` y `Enter` sin escribir comandos.
- **No destructivo:** conserva intacto el PDF original y guarda los fragmentos numerados en `<nombre>_Dividido/`.
- **Multiplataforma y ligera:** depende únicamente de `pymupdf`.

---

## Puesta en marcha

### Requisitos

- Python 3.10 o superior.

### Instalación y ejecución

#### Instalación selectiva con `pip` (solo esta herramienta)

```bash
pip install "git+https://github.com/tcuenca1/local-doc-tools.git#subdirectory=tools/dividir-pdf"
```

#### Uso desde carpeta local o `.zip` (Windows Drag & Drop)

1. Haz doble clic en `Dividir_PDF.bat` para crear el acceso directo en el Escritorio o preparar `.venv`.
2. Arrastra un archivo `.pdf` sobre el acceso directo y elige el modo con las flechas `↑/↓`.

#### Ejemplos por CLI

```bash
dividir-pdf libro.pdf --ranges "1-10,11-25"
dividir-pdf informe.pdf --every 5
dividir-pdf tesis.pdf --by-bookmarks --output-dir ./capitulos
```

---

## Licencia y autoría

Distribuido bajo licencia **MIT**. Consulta el archivo [LICENSE](../../LICENSE) para más detalles.

Desarrollado por **Terry Cuenca** ([@tcuenca1](https://github.com/tcuenca1)).
