# unir-pdfs

[![Licencia: MIT](https://img.shields.io/badge/Licencia-MIT-blue.svg?style=flat)](../../LICENSE)
[![Python](https://img.shields.io/badge/Python-%3E%3D3.10-3776AB.svg?style=flat)](https://www.python.org/)
[![Offline](https://img.shields.io/badge/Ejecución-100%25%20Local-2EA44F.svg?style=flat)](#características-principales)

Herramienta independiente y 100 % local para fusionar múltiples archivos PDF (y en Windows también documentos de Word, PowerPoint y Markdown) en un único archivo PDF ordenado naturalmente, sin modificar los archivos originales.

---

## Características principales

- **Formatos soportados:** `.pdf` en cualquier sistema operativo; además `.doc`, `.docx`, `.ppt`, `.pptx` y `.md` en Windows con Microsoft Office instalado.
- **Ordenamiento natural:** ordena numéricamente de forma humana (`capitulo_2.pdf` antes de `capitulo_10.pdf`).
- **Cierre seguro de procesos Office:** libera instancias invisibles de Word/PowerPoint en bloques `finally` para evitar bloqueos de archivos.
- **Salida sin sobrescritura:** guarda `Docs_Merge.pdf` en la carpeta padre (o la ruta indicada en `--output`) y evita re-incluir fusiones anteriores.

---

## Puesta en marcha

### Requisitos

- Python 3.10 o superior.
- *(Opcional, solo Windows)* Microsoft Word y PowerPoint instalados si deseas convertir `.docx`, `.pptx` o `.md` antes de unirlos.

### Instalación y ejecución

#### Instalación selectiva con `pip` (solo esta herramienta)

```bash
pip install "git+https://github.com/tcuenca1/local-doc-tools.git#subdirectory=tools/unir-pdfs"
```

#### Uso desde carpeta local o `.zip` (Windows Drag & Drop)

1. Haz doble clic en `Unir_PDFs.bat` para crear el acceso directo en el Escritorio o preparar `.venv`.
2. Arrastra varios archivos seleccionados o una carpeta completa sobre el acceso directo.

#### Ejemplos por CLI

```bash
unir-pdfs ./carpeta_con_pdfs
unir-pdfs doc1.pdf presentacion.pptx anexo.docx --output ./resultado_final.pdf
```

---

## Licencia y autoría

Distribuido bajo licencia **MIT**. Consulta el archivo [LICENSE](../../LICENSE) para más detalles.

Desarrollado por **Terry Cuenca** ([@tcuenca1](https://github.com/tcuenca1)).
