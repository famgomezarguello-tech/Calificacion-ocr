"""API de Calificación-OCR.

Endpoints:
- POST /exams                → crea un examen (layout + clave) y devuelve su id
- GET  /exams/{id}/template  → PDF imprimible de la hoja de respuestas
- POST /exams/{id}/grade     → sube la foto del examen y devuelve la calificación
- POST /exams/{id}/review    → aplica las decisiones manuales del docente

Almacenamiento en memoria por ahora; PostgreSQL entra en la fase 3 del roadmap.
"""

import io
import uuid
from dataclasses import asdict

import cv2
import numpy as np
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field, field_validator

from .grading.engine import ScoringRules, apply_manual_review, grade
from .omr.pipeline import SheetNotFoundError, read_sheet
from .templates.generator import render_pdf
from .templates.layout import CHOICES, build_layout

app = FastAPI(title="Calificacion-OCR", version="0.1.0")

_exams: dict[str, dict] = {}
_reports: dict[str, dict] = {}


class ExamIn(BaseModel):
    title: str = "Hoja de respuestas"
    mode: str = Field("bubbles", pattern="^(bubbles|letters)$")
    key: dict[int, str]  # pregunta -> letra correcta
    points_per_question: float = 1.0
    penalty_per_wrong: float = 0.0
    annulled: list[int] = []
    scale_max: float | None = 5.0

    @field_validator("key")
    @classmethod
    def _valid_key(cls, key: dict[int, str]) -> dict[int, str]:
        if not key:
            raise ValueError("la clave no puede estar vacía")
        for q, ans in key.items():
            if ans.strip().upper() not in CHOICES:
                raise ValueError(f"pregunta {q}: respuesta {ans!r} fuera de A-D")
        expected = set(range(1, len(key) + 1))
        if set(key) != expected:
            raise ValueError("las preguntas deben ser consecutivas desde 1")
        return {q: a.strip().upper() for q, a in key.items()}


class ReviewIn(BaseModel):
    attempt_id: str
    decisions: dict[int, str | None]


def _rules(exam: dict) -> ScoringRules:
    cfg = exam["config"]
    return ScoringRules(points_per_question=cfg.points_per_question,
                        penalty_per_wrong=cfg.penalty_per_wrong,
                        annulled=set(cfg.annulled), scale_max=cfg.scale_max)


@app.post("/exams", status_code=201)
def create_exam(data: ExamIn) -> dict:
    layout = build_layout(len(data.key), mode=data.mode, title=data.title)
    exam_id = uuid.uuid4().hex[:8]
    _exams[exam_id] = {"layout": layout, "config": data}
    return {"exam_id": exam_id, "num_questions": layout.num_questions,
            "mode": layout.mode}


@app.get("/exams/{exam_id}/template")
def exam_template(exam_id: str) -> Response:
    exam = _exams.get(exam_id)
    if exam is None:
        raise HTTPException(404, "examen no encontrado")
    pdf = render_pdf(exam["layout"])
    return Response(pdf, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="{exam_id}.pdf"'})


@app.post("/exams/{exam_id}/grade")
async def grade_sheet(exam_id: str, image: UploadFile = File(...)) -> dict:
    exam = _exams.get(exam_id)
    if exam is None:
        raise HTTPException(404, "examen no encontrado")
    if exam["layout"].mode == "letters":
        raise HTTPException(501, "el clasificador de letras se carga en la fase 3;"
                                 " use modo 'bubbles' o el modelo on-device de la app")

    raw = await image.read()
    img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise HTTPException(422, "el archivo no es una imagen válida")

    try:
        readings = read_sheet(img, exam["layout"])
    except SheetNotFoundError as exc:
        raise HTTPException(422, f"no se pudo alinear la hoja: {exc}. "
                                 "Verifique que las 4 marcas de las esquinas sean visibles")

    key = exam["config"].key
    report = grade(readings, key, _rules(exam))
    attempt_id = uuid.uuid4().hex[:8]
    _reports[attempt_id] = {"exam_id": exam_id, "report": report}
    return {"attempt_id": attempt_id, **asdict(report)}


@app.post("/exams/{exam_id}/review")
def review(exam_id: str, data: ReviewIn) -> dict:
    exam = _exams.get(exam_id)
    stored = _reports.get(data.attempt_id)
    if exam is None or stored is None or stored["exam_id"] != exam_id:
        raise HTTPException(404, "intento no encontrado")
    report = apply_manual_review(stored["report"], exam["config"].key,
                                 data.decisions, _rules(exam))
    stored["report"] = report
    return {"attempt_id": data.attempt_id, **asdict(report)}


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
