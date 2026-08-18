"""Pipeline de lectura de la hoja de respuestas.

Pasos:
1. Localizar las 4 marcas fiduciales (cuadros negros de las esquinas).
2. Homografía foto → marco de referencia del layout (mm a escala fija).
3. Leer cada zona de respuesta:
   - modo "bubbles": porcentaje de tinta de cada burbuja (OMR puro).
   - modo "letters": recorte normalizado 28x28 de cada casilla, listo para
     el clasificador CNN (A-D). El clasificador es inyectable.
"""

from dataclasses import dataclass

import cv2
import numpy as np

from ..templates.layout import Layout

PX_PER_MM = 4.0  # resolución del marco rectificado (~101 dpi, suficiente para OMR)

# Umbrales OMR sobre el porcentaje de píxeles oscuros dentro de la burbuja.
FILL_MARKED = 0.45      # por encima: burbuja marcada
FILL_EMPTY = 0.22       # por debajo: burbuja vacía
DOUBLE_MARK_RATIO = 0.75  # segunda burbuja con >=75% del relleno de la primera → doble marca


@dataclass
class QuestionReading:
    question: int
    answer: str | None      # letra detectada, o None
    status: str             # "ok" | "blank" | "double" | "review"
    confidence: float
    fills: dict[str, float] | None = None  # modo burbujas: % de tinta por opción


class SheetNotFoundError(Exception):
    """No se pudieron localizar las 4 marcas fiduciales."""


def _binarize(gray: np.ndarray) -> np.ndarray:
    return cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                 cv2.THRESH_BINARY_INV, 51, 10)


def find_fiducials(image: np.ndarray) -> np.ndarray:
    """Devuelve los centros de las 4 fiduciales ordenados TL, TR, BR, BL."""
    gray = image if image.ndim == 2 else cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    binary = _binarize(gray)
    binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))

    contours, _ = cv2.findContours(binary, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    img_h, img_w = gray.shape
    img_area = img_h * img_w
    candidates = []
    for cnt in contours:
        area = cv2.contourArea(cnt)
        # Una fiducial de 8 mm en A4 ocupa ~0.1% de la página; margen amplio
        # para fotos que incluyen fondo alrededor de la hoja.
        if not (img_area * 1e-4 < area < img_area * 6e-3):
            continue
        x, y, w, h = cv2.boundingRect(cnt)
        if not 0.6 < w / h < 1.6:
            continue
        if area / (w * h) < 0.7:  # debe ser macizo (cuadro relleno)
            continue
        candidates.append((x + w / 2, y + h / 2))

    if len(candidates) < 4:
        raise SheetNotFoundError(
            f"solo se encontraron {len(candidates)} marcas fiduciales")

    # Las burbujas rellenas también son manchas sólidas: lo que distingue a
    # las fiduciales es su posición extrema — son los blobs más cercanos a
    # cada esquina de la foto.
    corners = [(0, 0), (img_w, 0), (img_w, img_h), (0, img_h)]
    pts = []
    for cx, cy in corners:
        nearest = min(candidates,
                      key=lambda c: (c[0] - cx) ** 2 + (c[1] - cy) ** 2)
        pts.append(nearest)
    if len(set(pts)) < 4:
        raise SheetNotFoundError("las marcas fiduciales no forman un cuadrilátero")
    return np.array(pts, dtype=np.float32)  # ya en orden TL, TR, BR, BL


def rectify(image: np.ndarray, layout: Layout) -> np.ndarray:
    """Corrige la perspectiva y devuelve la hoja en el marco del layout."""
    gray = image if image.ndim == 2 else cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    src = find_fiducials(gray)
    dst = np.array([[fx * PX_PER_MM, fy * PX_PER_MM]
                    for fx, fy in layout.fiducials_mm], dtype=np.float32)
    h_matrix = cv2.getPerspectiveTransform(src, dst)
    size = (int(layout.page_w_mm * PX_PER_MM), int(layout.page_h_mm * PX_PER_MM))
    return cv2.warpPerspective(gray, h_matrix, size)


def _cell_roi(warped: np.ndarray, x_mm: float, y_mm: float,
              w_mm: float, h_mm: float, pad: float = 0.85) -> np.ndarray:
    """Recorta la zona interior de una celda (pad<1 evita el borde impreso)."""
    cx, cy = x_mm * PX_PER_MM, y_mm * PX_PER_MM
    hw, hh = w_mm * PX_PER_MM * pad / 2, h_mm * PX_PER_MM * pad / 2
    y0, y1 = max(0, int(cy - hh)), int(cy + hh)
    x0, x1 = max(0, int(cx - hw)), int(cx + hw)
    return warped[y0:y1, x0:x1]


def read_bubbles(warped: np.ndarray, layout: Layout) -> list[QuestionReading]:
    # El relleno se mide en escala de grises relativo al blanco del papel:
    # una marca tenue (lápiz suave) debe leerse como tenue, no como negra,
    # para poder mandarla a revisión en vez de darla por buena.
    smooth = cv2.GaussianBlur(warped, (3, 3), 0)
    paper_white = float(np.percentile(smooth, 75))
    readings = []
    for q in range(1, layout.num_questions + 1):
        fills = {}
        for cell in layout.cells_for(q):
            roi = _cell_roi(smooth, cell.x_mm, cell.y_mm, cell.w_mm, cell.h_mm)
            if roi.size == 0:
                fills[cell.choice] = 0.0
                continue
            darkness = np.clip(1.0 - roi.astype(np.float32) / paper_white, 0, 1)
            fills[cell.choice] = float(darkness.mean())

        ranked = sorted(fills.items(), key=lambda kv: kv[1], reverse=True)
        (top_ch, top), (_, second) = ranked[0], ranked[1]

        if top < FILL_EMPTY:
            readings.append(QuestionReading(q, None, "blank", 1.0 - top, fills))
        elif second > FILL_EMPTY and second / top >= DOUBLE_MARK_RATIO:
            readings.append(QuestionReading(q, None, "double", top, fills))
        elif top < FILL_MARKED:
            # Marca tenue: se propone la más rellena pero se pide revisión.
            readings.append(QuestionReading(q, top_ch, "review", top, fills))
        else:
            confidence = min(1.0, top * (1.0 - second / top))
            readings.append(QuestionReading(q, top_ch, "ok", confidence, fills))
    return readings


def extract_letter_crops(warped: np.ndarray, layout: Layout,
                         size: int = 28) -> dict[int, np.ndarray]:
    """Recorta y normaliza cada casilla de letra al formato EMNIST (size x size).

    Devuelve {pregunta: imagen float32 en [0,1], tinta en blanco sobre negro},
    lista para pasar al clasificador CNN.
    """
    binary = _binarize(warped)
    crops = {}
    for q in range(1, layout.num_questions + 1):
        cell = layout.cells_for(q)[0]
        roi = _cell_roi(binary, cell.x_mm, cell.y_mm, cell.w_mm, cell.h_mm, pad=0.8)
        crops[q] = _normalize_glyph(roi, size)
    return crops


def _normalize_glyph(roi: np.ndarray, size: int) -> np.ndarray:
    """Centra el trazo y lo escala manteniendo proporción, como EMNIST."""
    out = np.zeros((size, size), dtype=np.float32)
    if roi.size == 0:
        return out
    ys, xs = np.nonzero(roi)
    if len(xs) == 0:
        return out
    glyph = roi[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    target = int(size * 0.8)
    scale = target / max(glyph.shape)
    new_w = max(1, int(round(glyph.shape[1] * scale)))
    new_h = max(1, int(round(glyph.shape[0] * scale)))
    glyph = cv2.resize(glyph, (new_w, new_h), interpolation=cv2.INTER_AREA)
    y0 = (size - new_h) // 2
    x0 = (size - new_w) // 2
    out[y0:y0 + new_h, x0:x0 + new_w] = glyph.astype(np.float32) / 255.0
    return out


def read_letters(warped: np.ndarray, layout: Layout, classifier,
                 min_confidence: float = 0.95) -> list[QuestionReading]:
    """Lee casillas de letra con un clasificador inyectable.

    `classifier(batch)` recibe un array (N, size, size) y devuelve una lista de
    (letra, confianza). Con confianza baja o casilla vacía se pide revisión.
    """
    crops = extract_letter_crops(warped, layout)
    questions = sorted(crops)
    batch = np.stack([crops[q] for q in questions])
    ink = batch.reshape(len(questions), -1).mean(axis=1)
    results = classifier(batch)

    readings = []
    for q, ink_q, (letter, conf) in zip(questions, ink, results):
        if ink_q < 0.01:
            readings.append(QuestionReading(q, None, "blank", 1.0))
        elif conf < min_confidence or letter not in layout.choices:
            readings.append(QuestionReading(q, letter, "review", float(conf)))
        else:
            readings.append(QuestionReading(q, letter, "ok", float(conf)))
    return readings


def read_sheet(image: np.ndarray, layout: Layout,
               classifier=None) -> list[QuestionReading]:
    """Pipeline completo: foto → lecturas por pregunta."""
    warped = rectify(image, layout)
    if layout.mode == "bubbles":
        return read_bubbles(warped, layout)
    if classifier is None:
        raise ValueError("el modo 'letters' requiere un clasificador")
    return read_letters(warped, layout, classifier)
