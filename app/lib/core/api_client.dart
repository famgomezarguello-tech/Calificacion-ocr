import 'dart:convert';
import 'dart:typed_data';

import 'package:http/http.dart' as http;

import 'models.dart';

/// Cliente del backend FastAPI (opcional: la app funciona offline sin él).
class ApiClient {
  ApiClient({this.baseUrl = 'http://localhost:8000'});

  final String baseUrl;

  Future<String> createExam(Exam exam) async {
    final resp = await http.post(
      Uri.parse('$baseUrl/exams'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({
        'title': exam.title,
        'mode': exam.mode.name,
        'key': exam.answerKey.map((q, a) => MapEntry('$q', a)),
        'points_per_question': exam.pointsPerQuestion,
        'penalty_per_wrong': exam.penaltyPerWrong,
        'annulled': exam.annulled.toList(),
        'scale_max': exam.scaleMax,
      }),
    );
    if (resp.statusCode != 201) {
      throw ApiException('No se pudo crear el examen', resp);
    }
    return (jsonDecode(resp.body) as Map<String, dynamic>)['exam_id'] as String;
  }

  Future<Uint8List> downloadTemplate(String examId) async {
    final resp = await http.get(Uri.parse('$baseUrl/exams/$examId/template'));
    if (resp.statusCode != 200) {
      throw ApiException('No se pudo descargar la plantilla', resp);
    }
    return resp.bodyBytes;
  }

  Future<GradeReport> gradePhoto(String examId, Uint8List imageBytes) async {
    final request = http.MultipartRequest(
        'POST', Uri.parse('$baseUrl/exams/$examId/grade'))
      ..files.add(http.MultipartFile.fromBytes('image', imageBytes,
          filename: 'foto.jpg'));
    final streamed = await request.send();
    final resp = await http.Response.fromStream(streamed);
    if (resp.statusCode != 200) {
      throw ApiException('No se pudo calificar la foto', resp);
    }
    return GradeReport.fromJson(jsonDecode(resp.body) as Map<String, dynamic>);
  }

  Future<GradeReport> submitReview(
      String examId, String attemptId, Map<int, String?> decisions) async {
    final resp = await http.post(
      Uri.parse('$baseUrl/exams/$examId/review'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({
        'attempt_id': attemptId,
        'decisions': decisions.map((q, a) => MapEntry('$q', a)),
      }),
    );
    if (resp.statusCode != 200) {
      throw ApiException('No se pudo aplicar la revisión', resp);
    }
    return GradeReport.fromJson(jsonDecode(resp.body) as Map<String, dynamic>);
  }
}

class ApiException implements Exception {
  ApiException(this.message, this.response);

  final String message;
  final http.Response response;

  @override
  String toString() => '$message (HTTP ${response.statusCode})';
}
