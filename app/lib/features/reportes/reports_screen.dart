import 'package:flutter/material.dart';

/// Historial y estadísticas.
///
/// TODO(fase 2):
/// - Historial de intentos por curso/examen (SQLite).
/// - Estadísticas por pregunta (¿cuál falló más el grupo?).
/// - Exportar notas a CSV.
class ReportsScreen extends StatelessWidget {
  const ReportsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Reportes')),
      body: const Center(
        child: Text('Aquí aparecerá el historial de calificaciones'),
      ),
    );
  }
}
