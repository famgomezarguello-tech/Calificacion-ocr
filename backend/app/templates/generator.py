"""Genera el PDF imprimible de la hoja de respuestas a partir de un Layout."""

import io

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from .layout import FIDUCIAL_SIZE_MM, Layout


def render_pdf(layout: Layout) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    page_h = layout.page_h_mm

    def xy(x_mm: float, y_mm: float) -> tuple[float, float]:
        # reportlab usa origen abajo-izquierda; el layout, arriba-izquierda.
        return x_mm * mm, (page_h - y_mm) * mm

    c.setTitle(layout.title)
    c.setFont("Helvetica-Bold", 14)
    c.drawCentredString(*xy(layout.page_w_mm / 2, 26), layout.title)
    c.setFont("Helvetica", 8)
    instruccion = ("Rellene completamente la burbuja de su respuesta."
                   if layout.mode == "bubbles" else
                   "Escriba UNA letra mayúscula (A-D) dentro de cada casilla, sin salirse.")
    c.drawCentredString(*xy(layout.page_w_mm / 2, 31), instruccion)

    c.setFillGray(0)
    half = FIDUCIAL_SIZE_MM / 2
    for fx, fy in layout.fiducials_mm:
        x, y = xy(fx - half, fy + half)
        c.rect(x, y, FIDUCIAL_SIZE_MM * mm, FIDUCIAL_SIZE_MM * mm, stroke=0, fill=1)

    drawn_numbers = set()
    for cell in layout.cells:
        cx, cy = xy(cell.x_mm, cell.y_mm)
        if cell.question not in drawn_numbers:
            drawn_numbers.add(cell.question)
            c.setFont("Helvetica-Bold", 9)
            nx, ny = xy(cell.x_mm - (cell.w_mm / 2) - 9, cell.y_mm + 1.2)
            c.drawRightString(nx + 6 * mm, ny, f"{cell.question}.")

        if cell.kind == "bubble":
            c.setLineWidth(0.8)
            c.circle(cx, cy, (cell.w_mm / 2) * mm, stroke=1, fill=0)
            c.setFont("Helvetica", 6.5)
            c.drawCentredString(cx, cy - 2.2, cell.choice)
        else:
            c.setLineWidth(0.9)
            x, y = xy(cell.x_mm - cell.w_mm / 2, cell.y_mm + cell.h_mm / 2)
            c.rect(x, y, cell.w_mm * mm, cell.h_mm * mm, stroke=1, fill=0)

    c.setFont("Helvetica", 6)
    c.drawCentredString(*xy(layout.page_w_mm / 2, layout.page_h_mm - 12),
                        f"Calificacion-OCR · {layout.num_questions} preguntas · modo {layout.mode}")
    c.showPage()
    c.save()
    return buf.getvalue()
