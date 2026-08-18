import pytest

from app.grading.engine import ScoringRules, apply_manual_review, grade
from app.omr.pipeline import QuestionReading


def make_readings(answers: dict[int, str | None], status: str = "ok"):
    return [QuestionReading(q, a, "blank" if a is None else status, 0.99)
            for q, a in answers.items()]


KEY = {1: "A", 2: "B", 3: "C", 4: "D", 5: "A"}


def test_all_correct():
    report = grade(make_readings({1: "A", 2: "B", 3: "C", 4: "D", 5: "A"}), KEY)
    assert report.correct == 5 and report.wrong == 0
    assert report.final_score == 5.0  # escala 0-5 por defecto


def test_mixed_answers():
    report = grade(make_readings({1: "A", 2: "C", 3: "C", 4: None, 5: "B"}), KEY)
    assert (report.correct, report.wrong, report.blank) == (2, 2, 1)
    assert report.final_score == 2.0


def test_penalty_never_negative():
    rules = ScoringRules(penalty_per_wrong=2.0, scale_max=None)
    report = grade(make_readings({1: "B", 2: "C", 3: "A", 4: "A", 5: "C"}), KEY, rules)
    assert report.raw_score == 0.0


def test_annulled_question_excluded():
    rules = ScoringRules(annulled={3})
    report = grade(make_readings({1: "A", 2: "B", 3: "D", 4: "D", 5: "A"}), KEY, rules)
    assert report.max_score == 4.0
    assert report.final_score == 5.0  # 4/4 correctas contables


def test_review_not_guessed():
    readings = make_readings({1: "A", 2: "B", 3: "C", 4: "D", 5: "A"})
    readings[2] = QuestionReading(3, "C", "review", 0.6)
    report = grade(readings, KEY)
    assert report.needs_review == [3]
    assert report.correct == 4  # la dudosa no suma hasta confirmarse


def test_manual_review_updates_score():
    readings = make_readings({1: "A", 2: "B", 3: "C", 4: "D", 5: "A"})
    readings[2] = QuestionReading(3, "C", "review", 0.6)
    report = grade(readings, KEY)
    fixed = apply_manual_review(report, KEY, {3: "C"})
    assert fixed.correct == 5 and fixed.needs_review == []
    assert fixed.final_score == 5.0


def test_missing_key_raises():
    with pytest.raises(KeyError):
        grade(make_readings({1: "A", 2: "B", 3: "C", 4: "D", 5: "A", 6: "B"}), KEY)
