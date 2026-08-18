# Arquitectura — Calificación-OCR

## 1. Objetivo

Permitir que un docente califique evaluaciones físicas de forma automática:

- **Panel izquierdo:** la clave de respuestas correctas (ingresada manualmente o fotografiada).
- **Panel derecho:** foto o escaneo del examen resuelto por el estudiante.
- La app detecta las respuestas del estudiante, las compara con la clave y muestra aciertos, errores y la nota final.

Restricciones: todo el stack debe ser **open source** y la app debe correr en **Android e iOS**.

## 2. Decisiones de stack

### 2.1 Framework móvil: Flutter

| Opción | Pros | Contras |
|---|---|---|
| **Flutter (recomendado)** | Un código para Android/iOS, excelente rendimiento de cámara/UI, BSD-3, integración con OpenCV y Tesseract vía FFI | Dart es un lenguaje adicional |
| React Native | JavaScript, gran comunidad | El puente JS penaliza procesamiento de imagen intensivo |
| Kotlin Multiplatform | Nativo | UI de iOS aún requiere trabajo separado o Compose Multiplatform (más inmaduro) |

Flutter es la mejor relación esfuerzo/resultado para una app cuyo núcleo es cámara + procesamiento de imagen.

### 2.2 Reconocimiento: OMR primero, OCR después

Es clave distinguir dos problemas distintos:

- **OMR (Optical Mark Recognition):** exámenes de opción múltiple con burbujas o casillas. Se resuelve solo con **OpenCV** (umbralización + detección de contornos/círculos + medir el relleno de cada burbuja). Es **mucho más preciso que el OCR** y funciona 100% en el teléfono, sin internet.
- **OCR (Optical Character Recognition):** respuestas escritas (letras, números, palabras).
  - **Tesseract 5** (Apache 2.0): bueno para texto impreso, corre on-device (paquetes `flutter_tesseract_ocr` / `tesseract_ocr`).
  - **PaddleOCR** (Apache 2.0) o **TrOCR** (MIT, Hugging Face): muy superiores para **manuscrito**, pero pesados → se ejecutan en el backend.

Recomendación: el MVP se construye sobre OMR (offline, confiable) y el OCR se agrega en fases posteriores.

### 2.3 Backend: Python + FastAPI (opcional en el MVP)

- **FastAPI** (MIT) expone endpoints REST: `POST /grade` recibe la imagen + id de la clave y devuelve el detalle de calificación.
- Python da acceso directo a OpenCV, PaddleOCR, NumPy.
- Se empaqueta con **Docker** para que la institución pueda auto-hospedarlo (requisito de datos de estudiantes).
- **PostgreSQL** para cursos, estudiantes, exámenes e historial; **SQLite** en el teléfono para modo offline con sincronización posterior.

## 3. Pipeline de procesamiento de imagen

1. **Captura:** foto con guía en pantalla (marco donde debe caber la hoja) o importación de escaneo/PDF.
2. **Detección de la hoja:** OpenCV — bordes (Canny) → contorno mayor de 4 vértices → **corrección de perspectiva** (homografía) para "aplanar" la foto.
3. **Normalización:** escala de grises, umbral adaptativo, eliminación de ruido y sombras.
4. **Alineación con plantilla:** si el examen usa una plantilla impresa con marcas fiduciales (cuadros negros en las esquinas, tipo Icfes/Saber), la alineación es exacta y la precisión sube drásticamente. La app debería poder **generar plantillas imprimibles en PDF**.
5. **Extracción de respuestas:**
   - OMR: para cada pregunta se mide el porcentaje de píxeles oscuros de cada burbuja; la más rellena gana; doble marca o vacía se reporta como anómala.
   - OCR: se recorta la zona de respuesta de cada pregunta y se pasa al motor (Tesseract on-device o PaddleOCR en backend).
6. **Comparación con la clave:** respuesta detectada vs. clave, con reglas configurables (puntaje por pregunta, penalización por error, preguntas anuladas).
7. **Resultado:** superposición visual sobre la foto (✔ verde / ✘ rojo), nota, y detalle exportable.

## 4. Modelo de datos (mínimo)

```
Curso        (id, nombre)
Estudiante   (id, curso_id, nombre, codigo)
Examen       (id, curso_id, titulo, num_preguntas, tipo: OMR|OCR, reglas_puntaje)
Clave        (id, examen_id, respuestas: [{pregunta, valor}])
Intento      (id, examen_id, estudiante_id, imagen, respuestas_detectadas,
              aciertos, errores, anomalias, nota, fecha)
```

## 5. Estructura del código

```
app/ (Flutter)
  lib/features/clave/         → crear/editar clave manual o por foto
  lib/features/captura/       → cámara con guía, recorte, corrección de perspectiva
  lib/features/calificacion/  → vista dividida (clave | examen), resultado con overlay
  lib/features/reportes/      → historial, estadísticas por pregunta, export CSV/PDF
  lib/core/                   → modelos, SQLite (drift/sqflite), cliente HTTP, FFI a OpenCV

backend/ (FastAPI)
  app/api/       → /grade, /keys, /exams, /reports
  app/omr/       → pipeline OpenCV de burbujas
  app/ocr/       → adaptadores Tesseract y PaddleOCR
  app/grading/   → comparación y reglas de puntaje
  app/models/    → SQLAlchemy + Pydantic
```

## 6. Roadmap

| Fase | Alcance | Depende de internet |
|---|---|---|
| 1 (MVP) | Clave manual, OMR con OpenCV on-device, nota y overlay visual | No |
| 2 | Plantillas PDF imprimibles con marcas de alineación; export CSV | No |
| 3 | OCR impreso con Tesseract on-device (respuestas cortas) | No |
| 4 | Backend FastAPI + PaddleOCR para manuscrito; cursos y sincronización | Sí |
| 5 | Estadísticas por pregunta, detección de doble marca, lectura de código del estudiante | — |

## 7. Riesgos y mitigaciones

- **Fotos torcidas / con sombra:** guía de encuadre en la cámara + umbral adaptativo + exigir plantilla con marcas en fases avanzadas.
- **Manuscrito ilegible:** nunca calificar en automático con baja confianza; la app muestra la zona dudosa para confirmación manual (human-in-the-loop).
- **Privacidad de datos de estudiantes:** procesamiento on-device en el MVP; backend auto-hospedado (Docker) en vez de servicios de nube propietarios.
- **Doble marca o respuesta vacía:** se marca como anomalía y se lista para revisión, no se adivina.
