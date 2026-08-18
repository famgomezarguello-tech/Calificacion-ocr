"""Genera una plantilla PDF desde la línea de comandos (sin levantar la API).

Uso:
    python scripts/make_template.py 20 bubbles quiz1.pdf "Quiz de Biología"
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.templates.generator import render_pdf  # noqa: E402
from app.templates.layout import build_layout  # noqa: E402


def main() -> None:
    num = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    mode = sys.argv[2] if len(sys.argv) > 2 else "bubbles"
    out = sys.argv[3] if len(sys.argv) > 3 else f"plantilla_{num}_{mode}.pdf"
    title = sys.argv[4] if len(sys.argv) > 4 else "Hoja de respuestas"

    layout = build_layout(num, mode=mode, title=title)
    Path(out).write_bytes(render_pdf(layout))
    print(f"{out}: {num} preguntas, modo {mode}")


if __name__ == "__main__":
    main()
