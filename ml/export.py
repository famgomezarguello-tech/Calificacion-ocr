"""Exporta el modelo Keras entrenado a TFLite para inferencia on-device.

Uso:
    python export.py letters_cnn.keras ../app/assets/models/letters_cnn.tflite
"""

import sys
from pathlib import Path

import tensorflow as tf


def main() -> None:
    src, dst = sys.argv[1], sys.argv[2]
    model = tf.keras.models.load_model(src)

    converter = tf.lite.TFLiteConverter.from_keras_model(model)
    # Cuantización dinámica: ~4x más pequeño sin perder precisión apreciable.
    converter.optimizations = [tf.lite.Optimize.DEFAULT]
    tflite = converter.convert()

    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    Path(dst).write_bytes(tflite)
    print(f"{dst}: {len(tflite) / 1024:.0f} KiB")


if __name__ == "__main__":
    main()
