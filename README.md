# Calificación-OCR

Aplicación móvil (Android + iOS) para calificar evaluaciones automáticamente: el docente carga la **hoja de respuestas correctas** (clave) en un lado, toma una **foto o escaneo del examen del estudiante** en el otro, y la app compara ambas para marcar respuestas buenas/malas y generar la nota.

> Documento de planeación. Ver [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md) para el detalle técnico completo.

## Resumen del stack (100% open source)

| Capa | Tecnología | Licencia | Por qué |
|---|---|---|---|
| App móvil (Android + iOS) | **Flutter** (Dart) | BSD-3 | Un solo código para ambas plataformas, cámara y UI nativas |
| Cámara / captura | `camera` + `image_picker` (plugins Flutter) | BSD | Foto directa o importar escaneo/PDF |
| Procesamiento de imagen | **OpenCV** | Apache 2.0 | Enderezar la hoja (corrección de perspectiva), limpiar ruido, detectar casillas |
| OCR (texto impreso) | **Tesseract 5** | Apache 2.0 | Motor OCR open source maduro, funciona incluso on-device |
| OCR (manuscrito) / precisión alta | **PaddleOCR** o **TrOCR** (en el backend) | Apache 2.0 / MIT | Mucho mejor que Tesseract para letra a mano |
| OMR (hojas de burbujas tipo Icfes) | **OpenCV** (detección de círculos rellenos) | Apache 2.0 | Para opción múltiple no se necesita OCR, solo detectar la burbuja marcada |
| Backend API | **Python + FastAPI** | MIT | Ecosistema de visión/ML en Python; API ligera |
| Base de datos | **PostgreSQL** + **SQLite** (offline en el teléfono) | PostgreSQL / dominio público | Historial de exámenes, cursos, estudiantes; SQLite permite calificar sin internet |
| Despliegue | **Docker / Docker Compose** | Apache 2.0 | Backend auto-hospedable en cualquier servidor |

## Flujo de la aplicación

```
┌─────────────────────────┐      ┌─────────────────────────┐
│  IZQUIERDA: Clave       │      │  DERECHA: Examen        │
│  (respuestas correctas) │      │  (foto o escaneo)       │
│  - Manual en la app     │      │  - Cámara               │
│  - Foto de la clave     │      │  - Galería / PDF        │
└───────────┬─────────────┘      └───────────┬─────────────┘
            │                                │
            ▼                                ▼
      Normalización              1. Corrección de perspectiva (OpenCV)
      de la clave                2. Binarización y limpieza
                                 3. OCR (Tesseract/PaddleOCR)
                                    u OMR (burbujas, OpenCV)
            │                                │
            └────────────┬───────────────────┘
                         ▼
              Motor de comparación
         (respuesta detectada vs. clave)
                         ▼
              Calificación y reporte
        (nota, aciertos ✔, errores ✘, export CSV/PDF)
```

## Estructura de carpetas propuesta

```
Calificacion-ocr/
├── app/                        # Aplicación Flutter (Android + iOS)
│   ├── lib/
│   │   ├── features/
│   │   │   ├── clave/          # Registro de respuestas correctas
│   │   │   ├── captura/        # Cámara, escaneo, recorte de la hoja
│   │   │   ├── calificacion/   # Vista dividida clave | examen y resultados
│   │   │   └── reportes/       # Historial, exportar CSV/PDF
│   │   ├── core/               # Modelos, cliente API, base de datos local
│   │   └── main.dart
│   └── pubspec.yaml
├── backend/                    # API Python (FastAPI)
│   ├── app/
│   │   ├── api/                # Endpoints REST
│   │   ├── ocr/                # Tesseract / PaddleOCR
│   │   ├── omr/                # Detección de burbujas (OpenCV)
│   │   ├── grading/            # Comparación contra la clave y nota
│   │   └── models/             # Esquemas y persistencia
│   ├── tests/
│   ├── requirements.txt
│   └── Dockerfile
├── docs/
│   └── ARQUITECTURA.md         # Este plan, en detalle
└── docker-compose.yml
```

## Fases sugeridas

1. **MVP – opción múltiple (OMR):** clave manual en la app, foto del examen, detección de burbujas con OpenCV, calificación local. Es lo más confiable y no requiere backend.
2. **OCR de texto:** respuestas cortas impresas (letras A/B/C/D escritas, números) con Tesseract on-device.
3. **Backend con PaddleOCR:** letra manuscrita y mayor precisión; sincronización de cursos y reportes.
4. **Extras:** exportar notas a CSV/Excel, estadísticas por pregunta, plantillas de examen imprimibles con marcas de alineación (mejoran muchísimo la precisión).
