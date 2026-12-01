
from pathlib import Path
import random
import shutil
import sys
import yaml

from ultralytics import YOLO
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from project_config import MODEL_RUNS, TRAINING_EXPORT, MODEL_RUNS

# Config
EXPORT_DIR = TRAINING_EXPORT
OUTPUT_DIR = MODEL_RUNS

TRAIN_RATIO = 0.8
RANDOM_SEED = 42

# Fine-tune existing model
OLD_MODEL = MODEL_RUNS / "mr_autofire_v2/weights/best.pt"
NEW_MODEL_NAME = "mr_autofire_v4"

EPOCHS = 40
IMAGE_SIZE = 640
BATCH_SIZE = 4

if OUTPUT_DIR.exists():
    shutil.rmtree(OUTPUT_DIR)

# Combine export folders
classes = [line.strip() for line in
           open(EXPORT_DIR / "classes.txt") if line.strip()]

pairs = []

for img in (EXPORT_DIR / "images").iterdir():
    if img.suffix.lower() not in [".jpg", ".png"]:
        continue

    label = EXPORT_DIR / "labels" / f"{img.stem}.txt"

    if label.exists():
        pairs.append((img, label))

print(f"Found {len(pairs)} images")

random.seed(RANDOM_SEED)
random.shuffle(pairs)

split = int(len(pairs) * TRAIN_RATIO)
train_pairs = pairs[:split]
val_pairs = pairs[split:]

for name, subset in [("train", train_pairs), ("val", val_pairs)]:
    for img, label in subset:
        (OUTPUT_DIR / "images" / name).mkdir(parents=True, exist_ok=True)
        (OUTPUT_DIR / "labels" / name).mkdir(parents=True, exist_ok=True)

        shutil.copy2(img, OUTPUT_DIR / "images" / name / img.name)
        shutil.copy2(label, OUTPUT_DIR / "labels" / name / f"{img.stem}.txt")

data = {
    "path": str(OUTPUT_DIR.resolve()),
    "train": "images/train",
    "val": "images/val",
    "nc": len(classes),
    "names": classes
}

yaml_path = OUTPUT_DIR / "data.yaml"

with open(yaml_path, "w") as f:
    yaml.safe_dump(data, f, sort_keys=False)

print(f"Train: {len(train_pairs)} | Validation: {len(val_pairs)}")


# Fine-tune existing model

torch.backends.cudnn.enabled = False # Work around the MIOpen BatchNorm failure on gfx1012

model = YOLO(str(OLD_MODEL))

results = model.train(
    data=str(yaml_path),
    epochs=EPOCHS,
    imgsz=IMAGE_SIZE,
    batch=BATCH_SIZE,
    patience=10,

    optimizer="AdamW",
    lr0=0.001,
    lrf=0.01,

    freeze=10,

    mosaic=0.5,
    mixup=0.0,
    close_mosaic=10,

    workers=6,
    project=str(MODEL_RUNS),
    name=NEW_MODEL_NAME,
    exist_ok=False,
    plots=True,
    save=True,
    device=0,
    amp=False
)


print("\nTraining completed!")

# Validate the best model
best_model_path = MODEL_RUNS / NEW_MODEL_NAME / "weights" / "best.pt"

best_model = YOLO(str(best_model_path))

metrics = best_model.val(data=str(yaml_path))

print("\nValidation results:")
print("mAP50:", metrics.box.map50)
print("mAP50-95:", metrics.box.map)

print("\nBest model:", best_model_path)
