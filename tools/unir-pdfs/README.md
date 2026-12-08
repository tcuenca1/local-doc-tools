# unir-pdfs

[![Licencia: MIT](https://img.shields.io/badge/Licencia-MIT-blue.svg?style=flat)](../../LICENSE)
[![Python](https://img.shields.io/badge/Python-%3E%3D3.10-3776AB.svg?style=flat)](https://www.python.org/)
[![Offline](https://img.shields.io/badge/Ejecución-100%25%20Local-2EA44F.svg?style=flat)](#características-principales)

Herramienta independiente y 100 % local para fusionar archivos PDF, imágenes (`.png`, `.jpg`, `.webp`, etc.) y documentos de Word, PowerPoint y Markdown en un único PDF ordenado naturalmente y con marcadores automáticos.

---

## Características principales

- **Formatos soportados:** `.pdf`, imágenes (`.png`, `.jpg`, `.jpeg`, `.webp`, `.bmp`, `.tif`, `.tiff`) en cualquier SO; además `.doc`, `.docx`, `.ppt`, `.pptx` y `.md` mediante Microsoft Office (Windows) o **LibreOffice** (`soffice --headless`, multiplataforma).
- **Marcadores automáticos (TOC):** agrega un índice de marcadores en el PDF final con el nombre de cada archivo unido (desactivable con `--no-bookmarks`).
- **Ordenamiento natural:** ordena numéricamente de forma humana (`capitulo_2.pdf` antes de `capitulo_10.pdf`).
- **Uso guiado con flechas (Drag & Drop):** presiona `Enter` para unir con valores por defecto o navega con `↑/↓` para ajustar el nombre o marcadores.
- **Salida sin sobrescritura:** guarda `Docs_Merge.pdf` en la carpeta padre (o en `--output`) y evita re-incluir fusiones anteriores.

---

## Puesta en marcha

### Requisitos

- Python 3.10 o superior.
- *(Opcional)* Microsoft Office (Windows) o LibreOffice (`soffice` en `PATH`) únicamente si deseas convertir `.docx`, `.pptx` o `.md` antes de unirlos.

### Instalación y ejecución

#### Instalación selectiva con `pip` (solo esta herramienta)

```bash
pip install "git+https://github.com/tcuenca1/local-doc-tools.git#subdirectory=tools/unir-pdfs"
```

#### Uso desde carpeta local o `.zip` (Windows Drag & Drop)

1. Haz doble clic en `Unir_PDFs.bat` para crear el acceso directo en el Escritorio o preparar `.venv`.
2. Arrastra archivos o una carpeta completa sobre el acceso directo y presiona `Enter`.

#### Ejemplos por CLI

```bash
unir-pdfs ./carpeta_con_pdfs_e_imagenes
unir-pdfs portada.png doc1.pdf presentacion.pptx --output ./resultado_final.pdf
```

---

## Licencia y autoría

Distribuido bajo licencia **MIT**. Consulta el archivo [LICENSE](../../LICENSE) para más detalles.

Desarrollado por **Terry Cuenca** ([@tcuenca1](https://github.com/tcuenca1)).
