import 'package:flutter/material.dart';

import '../../core/models.dart';

/// Editor de la clave de respuestas: una fila por pregunta, chips A-D.
class KeyEditorScreen extends StatefulWidget {
  const KeyEditorScreen({super.key});

  @override
  State<KeyEditorScreen> createState() => _KeyEditorScreenState();
}

class _KeyEditorScreenState extends State<KeyEditorScreen> {
  int _numQuestions = 10;
  final Map<int, String> _key = {};

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Clave de respuestas')),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.all(16),
            child: Row(
              children: [
                const Text('Preguntas:'),
                Expanded(
                  child: Slider(
                    value: _numQuestions.toDouble(),
                    min: 1,
                    max: 60,
                    divisions: 59,
                    label: '$_numQuestions',
                    onChanged: (v) =>
                        setState(() => _numQuestions = v.round()),
                  ),
                ),
                Text('$_numQuestions'),
              ],
            ),
          ),
          Expanded(
            child: ListView.builder(
              itemCount: _numQuestions,
              itemBuilder: (context, i) {
                final q = i + 1;
                return ListTile(
                  leading: CircleAvatar(child: Text('$q')),
                  title: SegmentedButton<String>(
                    segments: [
                      for (final c in choices)
                        ButtonSegment(value: c, label: Text(c)),
                    ],
                    selected: {if (_key[q] != null) _key[q]!},
                    emptySelectionAllowed: true,
                    onSelectionChanged: (sel) => setState(
                        () => sel.isEmpty ? _key.remove(q) : _key[q] = sel.first),
                  ),
                );
              },
            ),
          ),
        ],
      ),
      floatingActionButton: FloatingActionButton.extended(
        icon: const Icon(Icons.save),
        label: Text('Guardar (${_key.length}/$_numQuestions)'),
        onPressed: _key.length == _numQuestions
            ? () {
                // TODO(fase 1): persistir en SQLite y generar plantilla PDF.
                ScaffoldMessenger.of(context).showSnackBar(
                    const SnackBar(content: Text('Clave guardada')));
              }
            : null,
      ),
    );
  }
}
