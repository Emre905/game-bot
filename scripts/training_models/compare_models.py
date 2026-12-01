"""
Given models and 10 untrained images, detect all objects on them to manually compare quality.
"""

from pathlib import Path
import sys
import cv2
import math
import numpy as np
from ultralytics import YOLO

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from project_config import COMPARISON_IMAGES, MODEL_COMPARISONS, MODEL_RUNS

# =========================
# CONFIG
# =========================

# Put your 10 new images here
IMAGE_DIR = COMPARISON_IMAGES
OUTPUT_DIR = MODEL_COMPARISONS
OUTPUT_DIR.mkdir(exist_ok=True, parents=True)

# Models to compare
MODELS = {
    # Existing fine-tuned model
    "fine_tuned": MODEL_RUNS / "mr_autofire_v2/weights/best.pt",
    "v3": MODEL_RUNS / "mr_autofire_v3/weights/best.pt",
    "v4": MODEL_RUNS / "mr_autofire_v4/weights/best.pt",
}

LR_LIST = ["0.0003", "0.001", "0.003", "0.004", "0.005", "0.006", "0.01", "0.02"]
for lr in LR_LIST:
    MODELS.update({f"lr_{lr}" : MODEL_RUNS / f"scratch_lr_{lr}/weights/best.pt"})

IMAGE_SIZE = 640

# Low threshold to show more detections
CONFIDENCE = 0.05

# Each image cell in the contact sheet
CELL_WIDTH = 640
CELL_HEIGHT = 360
HEADER_HEIGHT = 35

# =========================
# LOAD IMAGES
# =========================

extensions = {".jpg", ".png"}

images = sorted(
    p for p in IMAGE_DIR.iterdir()
    if p.suffix.lower() in extensions
)

if len(images) != 10:
    raise ValueError(
        f"Expected exactly 10 images, found {len(images)}"
    )

print(f"Found {len(images)} test images")

# =========================
# CREATE CONTACT SHEET
# =========================

def make_contact_sheet(model, image_paths, output_path):

    tiles = []

    for image_path in image_paths:

        result = model.predict(
            source=str(image_path),
            conf=CONFIDENCE,
            imgsz=IMAGE_SIZE,
            verbose=False
        )[0]

        # Draw bounding boxes, class names and confidence
        annotated = result.plot(
            labels=True,
            conf=True,
            line_width=2
        )

        # Resize while preserving aspect ratio
        h, w = annotated.shape[:2]

        scale = min(
            CELL_WIDTH / w,
            CELL_HEIGHT / h
        )

        new_w = int(w * scale)
        new_h = int(h * scale)

        resized = cv2.resize(
            annotated,
            (new_w, new_h)
        )

        # Black background for the image cell
        tile = np.zeros((CELL_HEIGHT, CELL_WIDTH, 3), dtype=np.uint8)

        x = (CELL_WIDTH - new_w) // 2
        y = (CELL_HEIGHT - new_h) // 2

        tile[y:y + new_h, x:x + new_w] = resized

        # Filename header
        header = np.zeros((HEADER_HEIGHT, CELL_WIDTH, 3), dtype=np.uint8)

        cv2.putText(
            header,
            image_path.name,
            (10, 24),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (255, 255, 255),
            1
        )

        tiles.append(
            cv2.vconcat([header, tile])
        )

    # 5 columns x 2 rows
    rows = []

    for i in range(0, 10, 5):
        rows.append(cv2.hconcat(tiles[i:i + 5]))

    sheet = cv2.vconcat(rows)

    cv2.imwrite(str(output_path), sheet)

# =========================
# RUN ALL MODELS
# =========================

for model_name, model_path in MODELS.items():

    if not model_path.exists():
        print(f"Skipping {model_name}: model not found")
        continue

    print(f"\nTesting {model_name}...")

    model = YOLO(str(model_path))

    output_path = OUTPUT_DIR / f"{model_name}.jpg"

    make_contact_sheet(
        model,
        images,
        output_path
    )

    print(f"Saved: {output_path}")

print("\nAll comparisons completed!")
