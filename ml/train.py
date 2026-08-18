"""Entrena el clasificador de letras manuscritas A-D (+ clase vacía).

Datos: EMNIST/letters (NIST, dominio público) filtrado a A, B, C, D, más una
clase "blank" sintetizada (casillas vacías con ruido de papel). El modelo es
una CNN pequeña (<1 MB) pensada para ejecutarse on-device vía TFLite.

Uso:
    pip install -r requirements.txt
    python train.py --epochs 12 --out letters_cnn.keras
    python export.py letters_cnn.keras ../app/assets/models/letters_cnn.tflite

Cuando la app acumule correcciones reales de docentes (data/corrections/),
train.py las mezcla automáticamente para hacer fine-tuning con la letra real
de los estudiantes.
"""

import argparse
from pathlib import Path

import numpy as np
import tensorflow as tf
import tensorflow_datasets as tfds

CLASSES = ["A", "B", "C", "D", "blank"]
# En EMNIST/letters las etiquetas 1..26 son a..z (mayúsculas y minúsculas juntas).
EMNIST_LABELS = {1: 0, 2: 1, 3: 2, 4: 3}  # a->A, b->B, c->C, d->D
IMG = 28


def load_emnist(split: str) -> tuple[np.ndarray, np.ndarray]:
    ds = tfds.load("emnist/letters", split=split, as_supervised=True)
    xs, ys = [], []
    for img, label in tfds.as_numpy(ds):
        mapped = EMNIST_LABELS.get(int(label))
        if mapped is None:
            continue
        # EMNIST viene transpuesto respecto a la orientación natural.
        xs.append(np.transpose(img.squeeze()))
        ys.append(mapped)
    x = np.array(xs, dtype=np.float32) / 255.0
    return x[..., None], np.array(ys, dtype=np.int64)


def synth_blanks(n: int, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Casillas vacías: papel con ruido leve y restos de sombra/borde."""
    x = rng.normal(0.02, 0.02, size=(n, IMG, IMG, 1)).clip(0, 0.15)
    edge = rng.integers(0, 4, size=n)
    for i in range(n):  # algunas con un borde residual de la casilla impresa
        if rng.random() < 0.3:
            if edge[i] == 0:
                x[i, 0:2, :, 0] += 0.5
            elif edge[i] == 1:
                x[i, -2:, :, 0] += 0.5
            elif edge[i] == 2:
                x[i, :, 0:2, 0] += 0.5
            else:
                x[i, :, -2:, 0] += 0.5
    y = np.full(n, CLASSES.index("blank"), dtype=np.int64)
    return x.astype(np.float32).clip(0, 1), y


def load_corrections(path: Path) -> tuple[np.ndarray, np.ndarray] | None:
    """Recortes corregidos por docentes: data/corrections/<LETRA>/*.png."""
    if not path.exists():
        return None
    xs, ys = [], []
    for cls_dir in path.iterdir():
        if cls_dir.name not in CLASSES:
            continue
        for f in cls_dir.glob("*.png"):
            img = tf.io.decode_png(tf.io.read_file(str(f)), channels=1)
            img = tf.image.resize(img, (IMG, IMG)).numpy() / 255.0
            xs.append(img)
            ys.append(CLASSES.index(cls_dir.name))
    if not xs:
        return None
    return np.array(xs, dtype=np.float32), np.array(ys, dtype=np.int64)


def build_model() -> tf.keras.Model:
    augment = tf.keras.Sequential([
        tf.keras.layers.RandomRotation(0.06),
        tf.keras.layers.RandomTranslation(0.12, 0.12),
        tf.keras.layers.RandomZoom(0.15),
    ])
    inputs = tf.keras.Input((IMG, IMG, 1))
    x = augment(inputs)
    for filters in (32, 64):
        x = tf.keras.layers.Conv2D(filters, 3, padding="same", activation="relu")(x)
        x = tf.keras.layers.BatchNormalization()(x)
        x = tf.keras.layers.MaxPooling2D()(x)
    x = tf.keras.layers.Conv2D(128, 3, padding="same", activation="relu")(x)
    x = tf.keras.layers.GlobalAveragePooling2D()(x)
    x = tf.keras.layers.Dropout(0.3)(x)
    outputs = tf.keras.layers.Dense(len(CLASSES), activation="softmax")(x)
    model = tf.keras.Model(inputs, outputs)
    model.compile(optimizer=tf.keras.optimizers.Adam(1e-3),
                  loss="sparse_categorical_crossentropy", metrics=["accuracy"])
    return model


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=12)
    parser.add_argument("--out", default="letters_cnn.keras")
    parser.add_argument("--corrections", default="data/corrections")
    args = parser.parse_args()

    rng = np.random.default_rng(7)
    x_train, y_train = load_emnist("train")
    x_test, y_test = load_emnist("test")
    xb, yb = synth_blanks(len(y_train) // 4, rng)
    x_train = np.concatenate([x_train, xb])
    y_train = np.concatenate([y_train, yb])
    xbt, ybt = synth_blanks(len(y_test) // 4, rng)
    x_test = np.concatenate([x_test, xbt])
    y_test = np.concatenate([y_test, ybt])

    extra = load_corrections(Path(args.corrections))
    if extra is not None:
        print(f"fine-tuning con {len(extra[1])} recortes corregidos por docentes")
        # Se sobremuestrean x3: la letra real de los estudiantes pesa más.
        x_train = np.concatenate([x_train] + [extra[0]] * 3)
        y_train = np.concatenate([y_train] + [extra[1]] * 3)

    model = build_model()
    model.fit(x_train, y_train, validation_split=0.1, epochs=args.epochs,
              batch_size=256, shuffle=True,
              callbacks=[tf.keras.callbacks.EarlyStopping(
                  patience=3, restore_best_weights=True)])
    loss, acc = model.evaluate(x_test, y_test, verbose=0)
    print(f"test accuracy: {acc:.4f}")
    model.save(args.out)
    print(f"modelo guardado en {args.out}")


if __name__ == "__main__":
    main()
