import 'package:flutter/material.dart';

/// Captura del examen: cámara con guía de encuadre o importar de galería.
///
/// TODO(fase 1):
/// - Vista previa de cámara (paquete `camera`) con un marco-guía A4 y las 4
///   esquinas resaltadas: la foto solo se acepta si las fiduciales son visibles.
/// - Importación desde galería (`image_picker`) para escaneos.
/// - Rectificación y lectura on-device (FFI a OpenCV + TFLite); la foto solo
///   se envía al backend en modo "segunda opinión".
class CaptureScreen extends StatelessWidget {
  const CaptureScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Capturar examen')),
      body: Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(Icons.document_scanner, size: 96),
            const SizedBox(height: 16),
            const Padding(
              padding: EdgeInsets.symmetric(horizontal: 32),
              child: Text(
                'Encuadre la hoja de modo que las 4 marcas negras de las '
                'esquinas queden dentro de la guía.',
                textAlign: TextAlign.center,
              ),
            ),
            const SizedBox(height: 24),
            FilledButton.icon(
              icon: const Icon(Icons.camera_alt),
              label: const Text('Tomar foto'),
              onPressed: () {}, // TODO(fase 1): abrir cámara
            ),
            TextButton.icon(
              icon: const Icon(Icons.photo_library),
              label: const Text('Importar de galería'),
              onPressed: () {}, // TODO(fase 1): image_picker
            ),
          ],
        ),
      ),
    );
  }
}
