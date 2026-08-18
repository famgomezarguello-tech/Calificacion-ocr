/// Modelos compartidos. Espejo de los esquemas del backend (backend/app/main.py).
library;

const choices = ['A', 'B', 'C', 'D'];

enum AnswerMode { bubbles, letters }

enum QuestionStatus { correct, wrong, blank, review, annulled }

class Exam {
  final String id;
  final String title;
  final AnswerMode mode;
  final Map<int, String> answerKey; // pregunta -> letra correcta
  final double pointsPerQuestion;
  final double penaltyPerWrong;
  final Set<int> annulled;
  final double? scaleMax;

  const Exam({
    required this.id,
    required this.title,
    required this.mode,
    required this.answerKey,
    this.pointsPerQuestion = 1.0,
    this.penaltyPerWrong = 0.0,
    this.annulled = const {},
    this.scaleMax = 5.0,
  });

  int get numQuestions => answerKey.length;
}

class QuestionResult {
  final int question;
  final String? expected;
  final String? detected;
  final QuestionStatus status;
  final double confidence;

  const QuestionResult({
    required this.question,
    required this.expected,
    required this.detected,
    required this.status,
    required this.confidence,
  });

  factory QuestionResult.fromJson(Map<String, dynamic> json) => QuestionResult(
        question: json['question'] as int,
        expected: json['expected'] as String?,
        detected: json['detected'] as String?,
        status: QuestionStatus.values.byName(json['status'] as String),
        confidence: (json['confidence'] as num).toDouble(),
      );
}

class GradeReport {
  final String attemptId;
  final List<QuestionResult> results;
  final int correct;
  final int wrong;
  final int blank;
  final List<int> needsReview;
  final double finalScore;
  final double maxScore;

  const GradeReport({
    required this.attemptId,
    required this.results,
    required this.correct,
    required this.wrong,
    required this.blank,
    required this.needsReview,
    required this.finalScore,
    required this.maxScore,
  });

  factory GradeReport.fromJson(Map<String, dynamic> json) => GradeReport(
        attemptId: json['attempt_id'] as String,
        results: (json['results'] as List)
            .map((r) => QuestionResult.fromJson(r as Map<String, dynamic>))
            .toList(),
        correct: json['correct'] as int,
        wrong: json['wrong'] as int,
        blank: json['blank'] as int,
        needsReview: (json['needs_review'] as List).cast<int>(),
        finalScore: (json['final_score'] as num).toDouble(),
        maxScore: (json['max_score'] as num).toDouble(),
      );
}
