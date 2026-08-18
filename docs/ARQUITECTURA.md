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

### 2.2 Reconocimiento de letras manuscritas: clasificación por casilla, no OCR de texto libre

**Decisión de producto:** las preguntas son de **opción múltiple tipo Icfes (A, B, C, D)** y el estudiante responde **escribiendo la letra a mano**; la prioridad es la **máxima precisión**. Eso descarta el OCR genérico de página completa como motor principal — leer texto libre manuscrito en una foto de celular ronda el 85–95% de acierto por carácter incluso con los mejores modelos, lo cual es inaceptable para calificar.

Que el alfabeto sea solo **A–D** es la mejor noticia posible para la precisión: el clasificador decide entre 4 clases, no 26. La plantilla puede ofrecer dos formatos de respuesta, y el pipeline soporta ambos:

| Formato de respuesta | Motor | Precisión esperada |
|---|---|---|
| El estudiante **escribe la letra** (A–D) en una casilla | CNN/EMNIST de 4 clases (TFLite, on-device) | >99% con revisión de dudosas |
| El estudiante **rellena una burbuja** ○A ○B ○C ○D (Icfes clásico) | OMR con OpenCV (medir relleno, sin red neuronal) | ~100%, el modo más robusto |

Recomendación: incluir ambos en el generador de plantillas y dejar que el docente elija por examen; el modo burbuja es el más infalible, el modo letra escrita es el que el usuario definió como principal.

La forma correcta de llevar la precisión por encima del 99% es **convertir el problema de OCR en un problema de clasificación**:

1. **Plantilla con casillas:** el examen se imprime desde una plantilla generada por la app, con una casilla por pregunta donde el estudiante escribe una sola letra, y marcas fiduciales en las esquinas. Como la geometría de la plantilla es conocida, cada casilla se recorta con exactitud tras la corrección de perspectiva — no hay que "encontrar" el texto.
2. **Clasificador restringido:** cada recorte pasa por una **CNN entrenada con EMNIST** (dataset público de letras manuscritas, sucesor de MNIST) restringida al alfabeto del examen: **A, B, C y D** (más una clase "vacía/ilegible"). Clasificar entre 4 clases es un problema resuelto: >99% de acierto es alcanzable con un modelo de <5 MB.
3. **On-device:** el modelo se entrena en **PyTorch o TensorFlow/Keras** y se exporta a **TFLite** (o **ONNX Runtime Mobile**) para ejecutarse en el teléfono en milisegundos, sin internet. En Flutter: paquete `tflite_flutter`.
4. **Umbral de confianza (human-in-the-loop):** toda casilla con confianza bajo el umbral (p. ej. softmax <0.95), vacía, o con más de un trazo dominante, se marca para **confirmación manual con un toque**. La precisión efectiva del sistema pasa a ser ~100% porque el modelo solo decide cuando está seguro.
5. **Segunda opinión en backend (opcional):** las casillas dudosas pueden enviarse a **TrOCR** (`microsoft/trocr-base-handwritten`, MIT) o **PaddleOCR** (Apache 2.0) en el backend; si ambos motores coinciden se acepta sin intervención del docente.
6. **Mejora continua:** cada corrección manual del docente se guarda (recorte + etiqueta) y sirve para hacer *fine-tuning* periódico del modelo con la letra real de sus estudiantes — la precisión sube con el uso.

Motores complementarios:

- **Tesseract 5** (Apache 2.0): solo para leer la **clave** cuando viene impresa/escaneada; no para el manuscrito de los estudiantes.
- **TrOCR / PaddleOCR** (backend): para una fase futura de respuestas de texto libre (palabras, operaciones), donde sí se necesita OCR secuencial.

Si algún examen usa burbujas de opción múltiple, el mismo pipeline sirve en modo **OMR** (medir relleno de la burbuja con OpenCV), que es aún más simple.

### 2.3 Backend: Python + FastAPI (opcional en el MVP)

- **FastAPI** (MIT) expone endpoints REST: `POST /grade` recibe la imagen + id de la clave y devuelve el detalle de calificación.
- Python da acceso directo a OpenCV, PaddleOCR, NumPy.
- Se empaqueta con **Docker** para que la institución pueda auto-hospedarlo (requisito de datos de estudiantes).
- **PostgreSQL** para cursos, estudiantes, exámenes e historial; **SQLite** en el teléfono para modo offline con sincronización posterior.

## 3. Pipeline de procesamiento de imagen

1. **Captura:** foto con guía en pantalla (marco donde debe caber la hoja) o importación de escaneo/PDF.
2. **Detección de la hoja:** OpenCV — bordes (Canny) → contorno mayor de 4 vértices → **corrección de perspectiva** (homografía) para "aplanar" la foto.
3. **Normalización:** escala de grises, umbral adaptativo, eliminación de ruido y sombras.
4. **Alineación con plantilla:** el examen usa una plantilla impresa generada por la app con marcas fiduciales (cuadros negros en las esquinas, tipo Icfes/Saber), así la alineación es exacta y cada casilla se localiza por geometría, no por detección. La app **genera las plantillas imprimibles en PDF** (paquete `pdf` de Flutter, BSD).
5. **Extracción de respuestas (letra manuscrita):**
   - Recorte exacto de cada casilla según la geometría de la plantilla.
   - Normalización del trazo: centrado, escala a 28×28 ó 64×64, grosor uniforme (igual que el preprocesado de EMNIST).
   - Clasificación con la CNN (TFLite on-device) restringida al alfabeto del examen → letra + confianza.
   - Casilla vacía, doble letra o confianza baja → cola de revisión manual (y opcionalmente segunda opinión con TrOCR en backend).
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
  lib/features/plantillas/    → generar PDF de examen con casillas y marcas fiduciales
  lib/features/captura/       → cámara con guía, recorte, corrección de perspectiva
  lib/features/calificacion/  → vista dividida (clave | examen), overlay ✔/✘,
                                cola de revisión de casillas dudosas
  lib/features/reportes/      → historial, estadísticas por pregunta, export CSV/PDF
  lib/core/                   → modelos, SQLite (drift/sqflite), cliente HTTP,
                                FFI a OpenCV, inferencia TFLite
  assets/models/              → letters_cnn.tflite (clasificador EMNIST)

ml/ (entrenamiento del clasificador)
  train.py                    → entrena la CNN con EMNIST (+ datos propios corregidos)
  export.py                   → exporta a TFLite / ONNX
  data/                       → recortes corregidos por docentes (fine-tuning)

backend/ (FastAPI, opcional)
  app/api/       → /grade, /keys, /exams, /reports, /second-opinion
  app/ocr/       → TrOCR / PaddleOCR (segunda opinión y texto libre)
  app/omr/       → pipeline OpenCV de burbujas (si se usan)
  app/grading/   → comparación y reglas de puntaje
  app/models/    → SQLAlchemy + Pydantic
```

## 6. Roadmap

| Fase | Alcance | Depende de internet |
|---|---|---|
| 1 (MVP) | Plantilla PDF con casillas, clave manual, pipeline OpenCV + CNN/EMNIST on-device (TFLite), overlay ✔/✘, revisión manual de dudosas | No |
| 2 | Export CSV/Excel, estadísticas por pregunta, historial por curso | No |
| 3 | Backend FastAPI: segunda opinión TrOCR/PaddleOCR para casillas dudosas; sincronización de cursos | Sí |
| 4 | Fine-tuning del clasificador con las correcciones de los docentes | — |
| 5 | Respuestas de texto libre (palabras/números) con TrOCR; lectura de código del estudiante | Sí |

## 7. Riesgos y mitigaciones

- **Fotos torcidas / con sombra:** guía de encuadre en la cámara + umbral adaptativo + marcas fiduciales de la plantilla (obligatorias desde el MVP, son la base de la precisión).
- **Manuscrito ilegible o ambiguo (p. ej. B/D, C/E):** nunca calificar en automático con baja confianza; la app muestra la casilla ampliada para confirmación manual (human-in-the-loop) y, en modo online, pide segunda opinión a TrOCR.
- **Estudiante escribe fuera de la casilla o corrige encima:** instrucciones impresas en la plantilla + detección de trazos múltiples → cola de revisión.
- **Privacidad de datos de estudiantes:** procesamiento on-device en el MVP; backend auto-hospedado (Docker) en vez de servicios de nube propietarios.
- **Doble marca o respuesta vacía:** se marca como anomalía y se lista para revisión, no se adivina.
