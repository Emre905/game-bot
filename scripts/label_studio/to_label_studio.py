"""
Given exported objects, label them each.
This will generate tasks.json file, which you should import to label studio along with extracted_gameplay_objects
"""

from pathlib import Path
import sys
from PIL import Image
import json
from collections import Counter
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from project_config import GAMEPLAY_OBJECTS, LABEL_STUDIO_IMPORT, PROJECT_ROOT

IMAGE_DIR = GAMEPLAY_OBJECTS
OUTPUT_FILE = LABEL_STUDIO_IMPORT


def get_label(filename):
    """
    For now, I'm only interested in obstacle and line. Can be added more label rules here.
    """
    name = filename.lower()

    if "onewayplatform" in name or "platform_oneway" in name:
        return "line"

    return "obstacle"


def get_bbox(path):
    with Image.open(path) as img:
        image = img.convert("RGBA")
        width, height = image.size
        bbox = image.getchannel("A").getbbox()

    left, top, right, bottom = bbox

    # Label Studio uses percentages
    x = left / width * 100
    y = top / height * 100
    box_width = (right - left) / width * 100
    box_height = (bottom - top) / height * 100

    return x, y, box_width, box_height


def get_json_format(image_url, x, y, w, h, label):
    return {
        "data": {
            "image": image_url
        },
        "predictions": [{
            "model_version": "alpha-bounds-v1",
            "result": [{
                "from_name": "label",
                "to_name": "image",
                "type": "rectanglelabels",
                "value": {
                    "x": x,
                    "y": y,
                    "width": w,
                    "height": h,
                    "rotation": 0,
                    "rectanglelabels": [label]
                }
            }]
        }]
    }

def get_summary():
    counts = Counter(
        t["predictions"][0]["result"][0]["value"]["rectanglelabels"][0]
        for t in tasks
    )

    print("\n========== SUMMARY ==========")
    print(f"Tasks created: {len(tasks)}")
    for label, count in counts.items():
        print(f"{label}: {count}")
    print(f"Skipped: {len(skipped)}")
    print(f"Output: {OUTPUT_FILE.resolve()}")

    if skipped:
        print(f"\nSkipped {len(skipped)} files:")
        for name in skipped[:10]:
            print(" ", name)
        if len(skipped) > 10:
            print("\n...")
    

if __name__ == "__main__":
    tasks = []
    skipped = []

    for image_path in IMAGE_DIR.glob("*.png"):
        try:
            label = get_label(image_path.name)

            # Get dimensions and visible-pixel bounding box
            bbox = get_bbox(image_path)

            # Local-files URL relative to the project root.
            relative_path = image_path.relative_to(PROJECT_ROOT)
            image_url = "/data/local-files/?d=" + quote(relative_path.as_posix())

            tasks.append(get_json_format(image_url, *bbox, label))

        except Exception as e:
            skipped.append(f"{image_path.name} ({e})")


    with OUTPUT_FILE.open("w", encoding="utf-8") as f:
        json.dump(tasks, f, indent=2)

    get_summary()