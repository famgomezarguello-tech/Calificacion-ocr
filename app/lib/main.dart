import 'package:flutter/material.dart';

import 'features/calificacion/grade_screen.dart';
import 'features/captura/capture_screen.dart';
import 'features/clave/key_editor_screen.dart';
import 'features/reportes/reports_screen.dart';

void main() => runApp(const CalificacionOcrApp());

class CalificacionOcrApp extends StatelessWidget {
  const CalificacionOcrApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Calificación OCR',
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF1565C0)),
        useMaterial3: true,
      ),
      home: const HomeScreen(),
    );
  }
}

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  int _index = 0;

  static const _screens = [
    KeyEditorScreen(),
    CaptureScreen(),
    GradeScreen(),
    ReportsScreen(),
  ];

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: _screens[_index],
      bottomNavigationBar: NavigationBar(
        selectedIndex: _index,
        onDestinationSelected: (i) => setState(() => _index = i),
        destinations: const [
          NavigationDestination(icon: Icon(Icons.key), label: 'Clave'),
          NavigationDestination(icon: Icon(Icons.camera_alt), label: 'Capturar'),
          NavigationDestination(icon: Icon(Icons.grading), label: 'Calificar'),
          NavigationDestination(icon: Icon(Icons.bar_chart), label: 'Reportes'),
        ],
      ),
    );
  }
}
