"""Genera hojas de respuestas sintéticas para probar el pipeline.

Dibuja la hoja directamente desde el Layout (misma geometría que el PDF) y
luego la "fotografía": la proyecta con perspectiva sobre un fondo gris, como
una foto de celular tomada en ángulo.
"""

import cv2
import numpy as np

from app.templates.layout import FIDUCIAL_SIZE_MM, Layout

RENDER_PX_PER_MM = 6.0


def render_sheet(layout: Layout, marked: dict[int, str] | None = None,
                 letters: dict[int, str] | None = None,
                 weak: set[int] = frozenset()) -> np.ndarray:
    """Hoja "escaneada": burbujas rellenas según `marked`, letras según `letters`.

    `weak`: preguntas cuya marca se dibuja tenue (para probar el estado review).
    """
    k = RENDER_PX_PER_MM
    img = np.full((int(layout.page_h_mm * k), int(layout.page_w_mm * k)),
                  255, np.uint8)

    half = FIDUCIAL_SIZE_MM * k / 2
    for fx, fy in layout.fiducials_mm:
        cv2.rectangle(img, (int(fx * k - half), int(fy * k - half)),
                      (int(fx * k + half), int(fy * k + half)), 0, -1)

    for cell in layout.cells:
        cx, cy = int(cell.x_mm * k), int(cell.y_mm * k)
        if cell.kind == "bubble":
            r = int(cell.w_mm / 2 * k)
            cv2.circle(img, (cx, cy), r, 60, 2)
            if marked and marked.get(cell.question) == cell.choice:
                color = 170 if cell.question in weak else 20
                cv2.circle(img, (cx, cy), r - 2, color, -1)
        else:
            hw = int(cell.w_mm / 2 * k)
            cv2.rectangle(img, (cx - hw, cy - hw), (cx + hw, cy + hw), 60, 2)
            if letters and cell.question in letters:
                letter = letters[cell.question]
                scale, thick = 1.6, 3
                (tw, th), _ = cv2.getTextSize(letter, cv2.FONT_HERSHEY_SIMPLEX,
                                              scale, thick)
                cv2.putText(img, letter, (cx - tw // 2, cy + th // 2),
                            cv2.FONT_HERSHEY_SIMPLEX, scale, 20, thick)
    return img


def photograph(sheet: np.ndarray, tilt: float = 0.06,
               background: int = 130) -> np.ndarray:
    """Simula la foto: hoja en perspectiva sobre un fondo, con ruido leve."""
    h, w = sheet.shape
    out_w, out_h = int(w * 1.3), int(h * 1.3)
    dx, dy = w * tilt, h * tilt
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    dst = np.float32([
        [out_w * 0.12 + dx, out_h * 0.10],
        [out_w * 0.88, out_h * 0.12 + dy],
        [out_w * 0.86 - dx, out_h * 0.90],
        [out_w * 0.10, out_h * 0.88 - dy],
    ])
    matrix = cv2.getPerspectiveTransform(src, dst)
    photo = cv2.warpPerspective(sheet, matrix, (out_w, out_h),
                                borderMode=cv2.BORDER_CONSTANT,
                                borderValue=background)
    rng = np.random.default_rng(42)
    noise = rng.normal(0, 4, photo.shape)
    return np.clip(photo.astype(np.float32) + noise, 0, 255).astype(np.uint8)
