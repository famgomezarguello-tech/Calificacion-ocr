# Calificación-OCR

Aplicación móvil (Android + iOS) para calificar evaluaciones automáticamente: el docente carga la **hoja de respuestas correctas** (clave) en un lado, toma una **foto o escaneo del examen del estudiante** en el otro, y la app compara ambas para marcar respuestas buenas/malas y generar la nota.

> Documento de planeación. Ver [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md) para el detalle técnico completo.

## Resumen del stack (100% open source)

| Capa | Tecnología | Licencia | Por qué |
|---|---|---|---|
| App móvil (Android + iOS) | **Flutter** (Dart) | BSD-3 | Un solo código para ambas plataformas, cámara y UI nativas |
| Cámara / captura | `camera` + `image_picker` (plugins Flutter) | BSD | Foto directa o importar escaneo/PDF |
| Procesamiento de imagen | **OpenCV** | Apache 2.0 | Enderezar la hoja (corrección de perspectiva), limpiar ruido, segmentar las casillas de respuesta |
| **Reconocimiento de letras manuscritas (núcleo)** | **CNN entrenada con EMNIST**, exportada a **TFLite/ONNX** para correr en el teléfono | Apache 2.0 / MIT | Preguntas tipo Icfes (A–D): clasificar una letra entre 4 opciones es mucho más preciso que OCR de texto libre — >99% alcanzable con casillas |
| OCR manuscrito de texto libre (palabras/frases) | **TrOCR** (`microsoft/trocr-base-handwritten`) o **PaddleOCR** en el backend | MIT / Apache 2.0 | Estado del arte open source para manuscrito; pesados → backend |
| OCR de texto impreso (clave escaneada) | **Tesseract 5** | Apache 2.0 | Suficiente para leer la clave si viene impresa |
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
                                 3. Segmentación de casillas de respuesta
                                 4. Clasificación de la letra manuscrita
                                    (CNN/EMNIST on-device; TrOCR en backend)
                                 5. Confianza < umbral → revisión manual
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

## Cómo se logra la máxima precisión con letras manuscritas

1. **Plantilla imprimible con casillas:** la app genera un PDF con una casilla por pregunta (el estudiante escribe UNA letra por casilla) y marcas de alineación en las esquinas. Segmentar casillas conocidas elimina el 90% de los errores del OCR de texto libre.
2. **Clasificador dedicado, no OCR genérico:** cada casilla recortada se clasifica con una CNN entrenada en EMNIST restringida al alfabeto tipo Icfes (solo A, B, C, D). Un problema de 4 clases es órdenes de magnitud más fácil que leer texto libre.
3. **Umbral de confianza + revisión humana:** si el modelo no está seguro (p. ej. <95%), la app muestra la casilla ampliada y el docente confirma con un toque. Así la nota final nunca depende de una adivinanza.
4. **Doble motor opcional:** en modo online, el backend re-verifica con TrOCR las casillas dudosas; si ambos motores coinciden, se acepta automáticamente.

## Fases sugeridas

1. **MVP:** clave manual, plantilla PDF con casillas, segmentación con OpenCV y clasificación de letras con CNN/EMNIST on-device (TFLite); revisión manual de casillas dudosas. Sin internet.
2. **Reportes:** exportar notas a CSV/Excel, estadísticas por pregunta, historial por curso.
3. **Backend FastAPI + TrOCR/PaddleOCR:** segunda opinión para casillas de baja confianza y soporte de respuestas de texto libre (palabras, números largos).
4. **Ajuste fino:** reentrenar la CNN con las casillas ya corregidas por los docentes (cada corrección manual se convierte en dato de entrenamiento).
