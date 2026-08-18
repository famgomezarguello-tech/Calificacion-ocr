import 'package:flutter/material.dart';

import '../../core/models.dart';

/// Resultado de la calificación: nota, resumen y detalle por pregunta.
/// Las preguntas dudosas se confirman aquí con un toque (human-in-the-loop).
class GradeScreen extends StatelessWidget {
  const GradeScreen({super.key, this.report});

  final GradeReport? report;

  @override
  Widget build(BuildContext context) {
    final r = report;
    return Scaffold(
      appBar: AppBar(title: const Text('Calificación')),
      body: r == null
          ? const Center(
              child: Text('Capture un examen para ver su calificación'))
          : Column(
              children: [
                Card(
                  margin: const EdgeInsets.all(16),
                  child: Padding(
                    padding: const EdgeInsets.all(16),
                    child: Row(
                      mainAxisAlignment: MainAxisAlignment.spaceAround,
                      children: [
                        _Stat('Nota', r.finalScore.toStringAsFixed(1)),
                        _Stat('Correctas', '${r.correct}', Colors.green),
                        _Stat('Incorrectas', '${r.wrong}', Colors.red),
                        _Stat('En blanco', '${r.blank}'),
                      ],
                    ),
                  ),
                ),
                if (r.needsReview.isNotEmpty)
                  MaterialBanner(
                    leading: const Icon(Icons.rate_review),
                    content: Text('${r.needsReview.length} pregunta(s) '
                        'necesitan su confirmación'),
                    actions: [
                      TextButton(
                        onPressed: () {}, // TODO(fase 1): cola de revisión
                        child: const Text('Revisar'),
                      ),
                    ],
                  ),
                Expanded(
                  child: ListView(
                    children: [
                      for (final q in r.results)
                        ListTile(
                          leading: _statusIcon(q.status),
                          title: Text('Pregunta ${q.question}'),
                          subtitle: Text(
                              'Detectada: ${q.detected ?? "—"} · '
                              'Correcta: ${q.expected ?? "—"}'),
                          trailing: q.status == QuestionStatus.review
                              ? const Chip(label: Text('revisar'))
                              : null,
                        ),
                    ],
                  ),
                ),
              ],
            ),
    );
  }

  static Widget _statusIcon(QuestionStatus status) => switch (status) {
        QuestionStatus.correct =>
          const Icon(Icons.check_circle, color: Colors.green),
        QuestionStatus.wrong => const Icon(Icons.cancel, color: Colors.red),
        QuestionStatus.blank => const Icon(Icons.radio_button_unchecked),
        QuestionStatus.review => const Icon(Icons.help, color: Colors.orange),
        QuestionStatus.annulled => const Icon(Icons.block),
      };
}

class _Stat extends StatelessWidget {
  const _Stat(this.label, this.value, [this.color]);

  final String label;
  final String value;
  final Color? color;

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        Text(value,
            style: Theme.of(context)
                .textTheme
                .headlineMedium
                ?.copyWith(color: color)),
        Text(label, style: Theme.of(context).textTheme.bodySmall),
      ],
    );
  }
}
