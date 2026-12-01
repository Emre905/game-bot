
import re
import sys
import UnityPy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from project_config import ANDROID_DIR, EXPORTED_OBJECTS

BUNDLE_DIR = ANDROID_DIR

# First three original bundles
FIRST_BUNDLES = [
    "world00_assets_all_7b003cc241d45038be1fafbf995930b6.bundle",
    "world01_assets_all_c320d66dc2f0d9bd9da7b6fe146ff44e.bundle",
    "world02_assets_all_30170205cc1986eba9de7f7cd714cb4f.bundle",
]

# Folder containing the newly downloaded bundles
DOWNLOADED_DIR = BUNDLE_DIR / "downloaded_worlds"

# Combine both sets, preserving the first three and removing duplicates
BUNDLES = list(dict.fromkeys(
    [BUNDLE_DIR / name for name in FIRST_BUNDLES]
    + sorted(DOWNLOADED_DIR.glob("*.bundle"))
))

print(f"Total bundles: {len(BUNDLES)}")

for bundle_name in BUNDLES:
    BUNDLE = bundle_name
    OUT = EXPORTED_OBJECTS / bundle_name.stem
    OUT.mkdir(parents=True, exist_ok=True)

    env = UnityPy.load(str(BUNDLE))

    objects = {}
    gameobjects = {}
    transforms = {}
    renderers = {}

    for obj in env.objects:
        objects[obj.path_id] = obj
        try:
            data = obj.read()
        except Exception:
            continue

        if obj.type.name == "GameObject":
            gameobjects[obj.path_id] = data
        elif obj.type.name == "Transform":
            transforms[obj.path_id] = data
        elif obj.type.name == "SpriteRenderer":
            go_id = data.m_GameObject.path_id
            renderers.setdefault(go_id, []).append(data)

    # Map each GameObject to its Transform.
    go_transforms = {}
    for transform_id, transform in transforms.items():
        go_id = transform.m_GameObject.path_id
        go_transforms[go_id] = (transform_id, transform)

    def components(go):
        result = []
        for ptr in go.m_Component:
            obj = objects.get(ptr.component.path_id)
            if obj:
                result.append(obj.type.name)
        return result

    def clean_name(name):
        name = re.sub(r"\s*\(\d+\)$", "", name)
        return name

    def safe_name(name):
        return re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_")

    def export_sprite(go_id, filename):
        for renderer in renderers.get(go_id, []):
            try:
                sprite = renderer.m_Sprite.read()
                image = sprite.image.convert("RGBA")
                image.save(OUT / (filename + ".png"))
                print("Exported:", filename, image.size)
                return True
            except Exception as e:
                print("Sprite export failed:", filename, e)
        return False

    # Export unique GameObjects that have both a sprite and a 2D collider.
    seen = set()

    for go_id, go in gameobjects.items():
        name = clean_name(go.m_Name)
        comps = components(go)

        has_collider = any("Collider2D" in c for c in comps)
        has_sprite = bool(renderers.get(go_id))

        if not has_collider or not has_sprite:
            continue

        # Only export the gameplay object families identified in the scan.
        if not (
            name.startswith("World1_")
            or name.startswith("World2_")
            or name == "ForceFieldPlatform"
        ):
            continue

        if any(word in name.lower() for word in (
            "decoration", "foreground", "background", "tutorial"
        )):
            continue

        if name in seen:
            continue

        seen.add(name)
        export_sprite(go_id, safe_name(name))

    # Export the door as its individual visual layers for now.
    # These can be composited into one image after checking their appearance.
    for go_id, go in gameobjects.items():
        if go.m_Name != "Door":
            continue

        transform_entry = go_transforms.get(go_id)
        if not transform_entry:
            continue

        _, transform = transform_entry

        for child in transform.m_Children:
            child_transform = transforms.get(child.path_id)
            if not child_transform:
                continue

            child_go_id = child_transform.m_GameObject.path_id
            child_go = gameobjects.get(child_go_id)
            if not child_go:
                continue

            export_sprite(
                child_go_id,
                "Door_" + safe_name(child_go.m_Name)
            )

    print(f"\nFinished. Exported PNGs to: {OUT}")
