"""Motor de calificación: compara lecturas contra la clave y calcula la nota."""

from dataclasses import dataclass, field

from ..omr.pipeline import QuestionReading


@dataclass
class ScoringRules:
    points_per_question: float = 1.0
    penalty_per_wrong: float = 0.0     # >0 resta por respuesta incorrecta
    annulled: set[int] = field(default_factory=set)  # preguntas anuladas (no cuentan)
    scale_max: float | None = 5.0      # nota final escalada (p. ej. 0-5); None = puntos crudos


@dataclass
class QuestionResult:
    question: int
    expected: str | None
    detected: str | None
    status: str    # "correct" | "wrong" | "blank" | "review" | "annulled"
    confidence: float


@dataclass
class GradeReport:
    results: list[QuestionResult]
    correct: int
    wrong: int
    blank: int
    needs_review: list[int]
    raw_score: float
    max_score: float
    final_score: float


def grade(readings: list[QuestionReading], key: dict[int, str],
          rules: ScoringRules | None = None) -> GradeReport:
    rules = rules or ScoringRules()
    results: list[QuestionResult] = []
    correct = wrong = blank = 0
    needs_review: list[int] = []

    for r in sorted(readings, key=lambda r: r.question):
        expected = key.get(r.question)
        if expected is None:
            raise KeyError(f"la clave no tiene respuesta para la pregunta {r.question}")
        expected = expected.strip().upper()

        if r.question in rules.annulled:
            results.append(QuestionResult(r.question, expected, r.answer,
                                          "annulled", r.confidence))
            continue

        if r.status in ("review", "double"):
            # Doble marca o baja confianza: el docente decide, no se adivina.
            needs_review.append(r.question)
            results.append(QuestionResult(r.question, expected, r.answer,
                                          "review", r.confidence))
        elif r.status == "blank" or r.answer is None:
            blank += 1
            results.append(QuestionResult(r.question, expected, None,
                                          "blank", r.confidence))
        elif r.answer.strip().upper() == expected:
            correct += 1
            results.append(QuestionResult(r.question, expected, r.answer,
                                          "correct", r.confidence))
        else:
            wrong += 1
            results.append(QuestionResult(r.question, expected, r.answer,
                                          "wrong", r.confidence))

    gradable = len(results) - len(rules.annulled & {r.question for r in results})
    max_score = gradable * rules.points_per_question
    raw = correct * rules.points_per_question - wrong * rules.penalty_per_wrong
    raw = max(0.0, raw)
    final = raw if rules.scale_max is None or max_score == 0 \
        else raw / max_score * rules.scale_max

    return GradeReport(results=results, correct=correct, wrong=wrong, blank=blank,
                       needs_review=needs_review, raw_score=raw,
                       max_score=max_score, final_score=round(final, 2))


def apply_manual_review(report: GradeReport, key: dict[int, str],
                        decisions: dict[int, str | None],
                        rules: ScoringRules | None = None) -> GradeReport:
    """Re-califica tras las decisiones del docente sobre las preguntas dudosas.

    `decisions` mapea pregunta → letra confirmada (o None si quedó en blanco).
    """
    readings = []
    for r in report.results:
        if r.question in decisions:
            ans = decisions[r.question]
            status = "blank" if ans is None else "ok"
            readings.append(QuestionReading(r.question, ans, status, 1.0))
        else:
            status = "blank" if r.status == "blank" else "ok"
            readings.append(QuestionReading(r.question, r.detected, status,
                                            r.confidence))
    return grade(readings, key, rules)
