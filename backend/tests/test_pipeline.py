import numpy as np
import pytest

from app.grading.engine import grade
from app.omr.pipeline import (extract_letter_crops, read_bubbles, read_letters,
                              read_sheet, rectify)
from app.templates.layout import build_layout
from tests.synth import photograph, render_sheet

KEY_20 = {q: "ABCD"[(q * 3) % 4] for q in range(1, 21)}


def test_end_to_end_bubbles_from_tilted_photo():
    """Foto sintética en ángulo → pipeline completo → nota exacta."""
    layout = build_layout(20, mode="bubbles")
    student = dict(KEY_20)
    student[5] = "A" if KEY_20[5] != "A" else "B"   # una incorrecta
    student.pop(11)                                  # una en blanco
    photo = photograph(render_sheet(layout, marked=student))

    readings = read_sheet(photo, layout)
    detected = {r.question: r.answer for r in readings}
    for q, ans in student.items():
        assert detected[q] == ans, f"pregunta {q}: {detected[q]} != {ans}"
    assert detected[11] is None

    report = grade(readings, KEY_20)
    assert (report.correct, report.wrong, report.blank) == (18, 1, 1)
    assert report.final_score == 4.5


def test_weak_mark_goes_to_review():
    layout = build_layout(10, mode="bubbles")
    student = {q: "ABCD"[q % 4] for q in range(1, 11)}
    photo = photograph(render_sheet(layout, marked=student, weak={4}))
    readings = read_sheet(photo, layout)
    by_q = {r.question: r for r in readings}
    assert by_q[4].status in ("review", "blank")   # tenue: jamás se da por buena
    assert all(by_q[q].status == "ok" for q in student if q != 4)


def test_double_mark_detected():
    layout = build_layout(5, mode="bubbles")
    sheet = render_sheet(layout, marked={q: "A" for q in range(1, 6)})
    # Rellenar una segunda burbuja de la pregunta 2 directamente sobre la hoja.
    import cv2
    from tests.synth import RENDER_PX_PER_MM as k
    cell_b = [c for c in layout.cells_for(2) if c.choice == "B"][0]
    cv2.circle(sheet, (int(cell_b.x_mm * k), int(cell_b.y_mm * k)),
               int(cell_b.w_mm / 2 * k) - 2, 20, -1)
    readings = read_bubbles(rectify(photograph(sheet), layout), layout)
    by_q = {r.question: r for r in readings}
    assert by_q[2].status == "double" and by_q[2].answer is None
    assert by_q[1].status == "ok"


def test_letter_crops_normalized():
    layout = build_layout(6, mode="letters")
    letters = {1: "A", 2: "B", 3: "C", 4: "D", 5: "A"}  # la 6 queda vacía
    photo = photograph(render_sheet(layout, letters=letters))
    crops = extract_letter_crops(rectify(photo, layout), layout)
    assert set(crops) == {1, 2, 3, 4, 5, 6}
    for q in letters:
        crop = crops[q]
        assert crop.shape == (28, 28) and 0.03 < crop.mean() < 0.6
    assert crops[6].mean() < 0.01  # casilla vacía


def test_read_letters_with_stub_classifier():
    """El contrato del clasificador: baja confianza → review, vacía → blank."""
    layout = build_layout(4, mode="letters")
    letters = {1: "A", 2: "B", 3: "C"}
    photo = photograph(render_sheet(layout, letters=letters))
    fake = {1: ("A", 0.99), 2: ("B", 0.99), 3: ("B", 0.70), 4: ("A", 0.99)}

    def classifier(batch):
        return [fake[q] for q in range(1, len(batch) + 1)]

    readings = read_letters(rectify(photo, layout), layout, classifier)
    by_q = {r.question: r for r in readings}
    assert by_q[1].status == "ok" and by_q[1].answer == "A"
    assert by_q[3].status == "review"      # confianza 0.70 < 0.95
    assert by_q[4].status == "blank"       # sin tinta, ignora al clasificador


def test_unreadable_photo_raises():
    from app.omr.pipeline import SheetNotFoundError
    layout = build_layout(5, mode="bubbles")
    with pytest.raises(SheetNotFoundError):
        read_sheet(np.full((600, 400), 200, np.uint8), layout)
