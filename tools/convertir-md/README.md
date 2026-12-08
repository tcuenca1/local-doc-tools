# convertir-md

[![Licencia: MIT](https://img.shields.io/badge/Licencia-MIT-blue.svg?style=flat)](../../LICENSE)
[![Python](https://img.shields.io/badge/Python-%3E%3D3.10-3776AB.svg?style=flat)](https://www.python.org/)
[![Offline](https://img.shields.io/badge/Ejecución-100%25%20Local-2EA44F.svg?style=flat)](#características-principales)

Herramienta independiente y 100 % local (sin API ni conexión a internet) para convertir documentos ofimáticos, PDFs, HTML y texto plano a Markdown (`.md`), con anonimización opcional de nombres propios y datos PII.

---

## Características principales

- **Formatos soportados:** `.pdf`, `.docx`, `.doc`, `.pptx`, `.ppt`, `.xlsx`, `.xls`, `.csv`, `.html`, `.htm`, `.txt`.
- **Censura inteligente de nombres:** detecta variantes con o sin tildes, `ñ/n` y orden invertido (`Nombre Apellido` y `Apellido, Nombre`).
- **Censura PII opcional (`--redact-pii`):** anonimiza correos electrónicos (`[CORREO_ELIMINADO]`), teléfonos (`[TELEFONO_ELIMINADO]`) e IDs numéricos (`[ID_ELIMINADO]`).
- **Uso guiado con flechas (Drag & Drop):** presiona `Enter` para convertir directo o navega con `↑/↓` para activar/desactivar censura de nombres o PII.
- **Sin sobrescritura destructiva:** genera sufijos incrementales (`documento_1.md`, `documento_2.md`).

---

## Puesta en marcha

### Requisitos

- Python 3.10 o superior.

### Instalación y ejecución

#### Instalación selectiva con `pip` (solo esta herramienta)

```bash
pip install "git+https://github.com/tcuenca1/local-doc-tools.git#subdirectory=tools/convertir-md"
```

#### Uso desde carpeta local o `.zip` (Windows Drag & Drop)

1. *(Opcional)* Copia `redact_names.example.txt` a `redact_names.txt` (ignorado por Git) y coloca un nombre por línea.
2. Haz doble clic en `Convertir_MD.bat` para crear el acceso directo en el Escritorio o preparar `.venv`.
3. Arrastra archivos o carpetas sobre el acceso directo y presiona `Enter`.

#### Ejemplos por CLI

```bash
convertir-md informe.docx
convertir-md ./documentos --redact-file redact_names.txt --redact-pii --output-dir ./markdown
```

---

## Licencia y autoría

Distribuido bajo licencia **MIT**. Consulta el archivo [LICENSE](../../LICENSE) para más detalles.

Desarrollado por **Terry Cuenca** ([@tcuenca1](https://github.com/tcuenca1)).
