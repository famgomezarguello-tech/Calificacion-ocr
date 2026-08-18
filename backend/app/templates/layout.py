"""Geometría de la hoja de respuestas.

El layout es el contrato entre el generador de PDF y el pipeline de lectura:
describe, en milímetros sobre una página A4, dónde están las marcas
fiduciales y dónde está la zona de respuesta de cada pregunta. El lector
nunca "busca" las respuestas en la foto — corrige la perspectiva usando las
fiduciales y recorta cada zona por estas coordenadas.

Modos de respuesta:
- "bubbles": burbujas ○A ○B ○C ○D que el estudiante rellena (OMR).
- "letters": una casilla vacía donde el estudiante escribe la letra (CNN).
"""

from dataclasses import dataclass, field, asdict

PAGE_W_MM = 210.0  # A4
PAGE_H_MM = 297.0

FIDUCIAL_SIZE_MM = 8.0
FIDUCIAL_MARGIN_MM = 10.0

BUBBLE_RADIUS_MM = 3.2
LETTER_BOX_MM = 12.0

GRID_TOP_MM = 40.0
GRID_BOTTOM_MM = 25.0
ROW_MIN_STEP_MM = 9.0

CHOICES = ["A", "B", "C", "D"]


@dataclass
class Cell:
    """Zona de respuesta de una opción: centro y tamaño en mm de página."""

    question: int
    choice: str
    x_mm: float
    y_mm: float
    w_mm: float
    h_mm: float
    kind: str  # "bubble" | "letter_box"


@dataclass
class Layout:
    title: str
    mode: str  # "bubbles" | "letters"
    num_questions: int
    choices: list[str]
    page_w_mm: float = PAGE_W_MM
    page_h_mm: float = PAGE_H_MM
    # Centros de las 4 fiduciales en orden TL, TR, BR, BL (mm, origen arriba-izquierda).
    fiducials_mm: list[tuple[float, float]] = field(default_factory=list)
    cells: list[Cell] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Layout":
        cells = [Cell(**c) for c in data.pop("cells")]
        fids = [tuple(f) for f in data.pop("fiducials_mm")]
        return cls(**data, fiducials_mm=fids, cells=cells)

    def cells_for(self, question: int) -> list[Cell]:
        return [c for c in self.cells if c.question == question]


def _fiducial_centers() -> list[tuple[float, float]]:
    m = FIDUCIAL_MARGIN_MM + FIDUCIAL_SIZE_MM / 2
    return [
        (m, m),
        (PAGE_W_MM - m, m),
        (PAGE_W_MM - m, PAGE_H_MM - m),
        (m, PAGE_H_MM - m),
    ]


def build_layout(num_questions: int, mode: str = "bubbles",
                 title: str = "Hoja de respuestas",
                 choices: list[str] | None = None) -> Layout:
    if mode not in ("bubbles", "letters"):
        raise ValueError(f"modo desconocido: {mode!r}")
    if not 1 <= num_questions <= 120:
        raise ValueError("num_questions debe estar entre 1 y 120")
    choices = choices or list(CHOICES)

    layout = Layout(title=title, mode=mode, num_questions=num_questions,
                    choices=choices, fiducials_mm=_fiducial_centers())

    # Preguntas repartidas en columnas de máximo 25 filas.
    rows_per_col = min(25, num_questions)
    n_cols = -(-num_questions // rows_per_col)  # ceil
    usable_h = PAGE_H_MM - GRID_TOP_MM - GRID_BOTTOM_MM
    row_step = max(ROW_MIN_STEP_MM, usable_h / rows_per_col)
    col_w = (PAGE_W_MM - 2 * (FIDUCIAL_MARGIN_MM + FIDUCIAL_SIZE_MM)) / n_cols
    col_x0 = FIDUCIAL_MARGIN_MM + FIDUCIAL_SIZE_MM

    for q in range(1, num_questions + 1):
        col = (q - 1) // rows_per_col
        row = (q - 1) % rows_per_col
        y = GRID_TOP_MM + row * row_step + row_step / 2
        x_base = col_x0 + col * col_w + 14.0  # deja sitio al número de pregunta

        if mode == "bubbles":
            gap = 11.0
            for i, ch in enumerate(choices):
                layout.cells.append(Cell(
                    question=q, choice=ch,
                    x_mm=x_base + i * gap, y_mm=y,
                    w_mm=BUBBLE_RADIUS_MM * 2, h_mm=BUBBLE_RADIUS_MM * 2,
                    kind="bubble",
                ))
        else:
            # La casilla nunca debe tocar la de la fila siguiente.
            box = min(LETTER_BOX_MM, row_step - 2.0)
            layout.cells.append(Cell(
                question=q, choice="*",  # la letra la decide el clasificador
                x_mm=x_base + box / 2, y_mm=y,
                w_mm=box, h_mm=box,
                kind="letter_box",
            ))

    return layout
