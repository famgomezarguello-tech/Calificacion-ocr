import cv2
from fastapi.testclient import TestClient

from app.main import app
from app.templates.layout import build_layout
from tests.synth import photograph, render_sheet

client = TestClient(app)

KEY = {str(q): "ABCD"[q % 4] for q in range(1, 11)}


def _create_exam(**overrides):
    payload = {"title": "Quiz 1", "mode": "bubbles", "key": KEY, **overrides}
    resp = client.post("/exams", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()["exam_id"]


def test_create_exam_and_download_template():
    exam_id = _create_exam()
    resp = client.get(f"/exams/{exam_id}/template")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.content.startswith(b"%PDF")


def test_invalid_key_rejected():
    resp = client.post("/exams", json={"key": {"1": "E"}})
    assert resp.status_code == 422
    resp = client.post("/exams", json={"key": {"1": "A", "3": "B"}})
    assert resp.status_code == 422  # no consecutivas


def test_grade_endpoint_full_cycle():
    exam_id = _create_exam()
    layout = build_layout(10, mode="bubbles", title="Quiz 1")
    student = {q: KEY[str(q)] for q in range(1, 11)}
    student[7] = "A" if student[7] != "A" else "B"
    photo = photograph(render_sheet(layout, marked=student))
    ok, png = cv2.imencode(".png", photo)
    assert ok

    resp = client.post(f"/exams/{exam_id}/grade",
                       files={"image": ("foto.png", png.tobytes(), "image/png")})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["correct"] == 9 and body["wrong"] == 1
    assert body["final_score"] == 4.5


def test_grade_unreadable_image_422():
    exam_id = _create_exam()
    resp = client.post(f"/exams/{exam_id}/grade",
                       files={"image": ("x.png", b"not-an-image", "image/png")})
    assert resp.status_code == 422
