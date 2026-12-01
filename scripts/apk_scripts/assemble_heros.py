from pathlib import Path
from typing import Dict, List
import sys
import re
import UnityPy
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from project_config import ANDROID_DIR, ASSEMBLED_HEROES

# --- Configuration ---
BUNDLE_PATH = ANDROID_DIR / "characternonskinned_assets_all_cadda56532d2e0387928f1f34907e37c.bundle"
ASSEMBLED_DIR = ASSEMBLED_HEROES

PIXELS_PER_UNIT = 100
PADDING = 30

def load_bundle(bundle_path: str):
    """Loads the Unity bundle and indexes GameObjects, Transforms, and Renderers."""
    env = UnityPy.load(bundle_path)
    gameobjects = {}
    transforms = {}
    renderers = {}

    for obj in env.objects:
        if obj.type.name == "GameObject":
            gameobjects[obj.path_id] = obj.read()
        elif obj.type.name == "Transform":
            transforms[obj.path_id] = obj
        elif obj.type.name == "SpriteRenderer":
            renderer = obj.read()
            renderers[renderer.m_GameObject.path_id] = renderer

    return gameobjects, transforms, renderers


def find_transform_for_gameobject(target_name: str, gameobjects: Dict, transforms: Dict):
    """Finds the Transform component attached to a specific GameObject name."""
    target_id = None
    for go_id, go in gameobjects.items():
        if go.m_Name == target_name:
            target_id = go_id
            break

    if target_id is None:
        raise RuntimeError(f"GameObject '{target_name}' not found")

    for transform in transforms.values():
        t = transform.read()
        if t.m_GameObject.path_id == target_id:
            return t

    raise RuntimeError(f"Transform for '{target_name}' not found")

def find_character_roots(gameobjects: dict, transforms: dict) -> list[str]:
    """Finds all parentless transforms whose names contain character-related keywords."""
    keywords = ["hero"]
    
    roots = []
    
    for transform_obj in transforms.values():
        transform = transform_obj.read()
        
        # Check if it has no parent (it's a root)
        if not transform.m_Father:
            go = gameobjects[transform.m_GameObject.path_id]
            name = go.m_Name
            
            if any(word in name.lower() for word in keywords):
                roots.append(name)
                
    return sorted(set(roots))


def find_root(transform, gameobjects: Dict, transforms: Dict):
    """Recursively searches for a child GameObject named 'Root'."""
    go = gameobjects[transform.m_GameObject.path_id]

    if go.m_Name == "Root":
        return transform

    for child in transform.m_Children:
        child_obj = transforms.get(child.path_id)
        if child_obj:
            result = find_root(child_obj.read(), gameobjects, transforms)
            if result:
                return result

    return None


def extract_sprites(root_transform, gameobjects: Dict, transforms: Dict, renderers: Dict) -> List[Dict]:
    """Extracts, scales, and positions all valid sprites under the Root transform."""
    layers = []

    for index, child_ptr in enumerate(root_transform.m_Children):
        child_obj = transforms.get(child_ptr.path_id)
        if child_obj is None:
            continue

        transform = child_obj.read()
        go_id = transform.m_GameObject.path_id
        go = gameobjects[go_id]
        renderer = renderers.get(go_id)

        if renderer is None or not renderer.m_Sprite:
            continue

        sprite = renderer.m_Sprite.read()

        try:
            image = sprite.image.convert("RGBA")
        except Exception as e:
            print(f"Skipping {go.m_Name}: {e}")
            continue

        ppu = float(sprite.m_PixelsToUnits)
        if ppu <= 0:
            continue

        # Calculate position and scale
        x = float(transform.m_LocalPosition.x) * PIXELS_PER_UNIT
        y = -float(transform.m_LocalPosition.y) * PIXELS_PER_UNIT
        sx = abs(float(transform.m_LocalScale.x))
        sy = abs(float(transform.m_LocalScale.y))

        width = max(1, round(image.width * PIXELS_PER_UNIT / ppu * sx))
        height = max(1, round(image.height * PIXELS_PER_UNIT / ppu * sy))
        image = image.resize((width, height), Image.Resampling.LANCZOS)

        # Calculate pivot offset
        pivot_x = float(sprite.m_Pivot.x)
        pivot_y = float(sprite.m_Pivot.y)
        left = x - pivot_x * width
        top = y - (1 - pivot_y) * height

        # Apply flips
        if renderer.m_FlipX:
            image = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        if renderer.m_FlipY:
            image = image.transpose(Image.Transpose.FLIP_TOP_BOTTOM)

        layers.append({
            "name": go.m_Name,
            "image": image,
            "left": left,
            "top": top,
            "order": int(renderer.m_SortingOrder),
            "index": index,
        })

    return layers


def assemble_image(layers: List[Dict], output_path: Path):
    """Calculates boundaries and composites the layered sprites into a single image."""
    if not layers:
        raise RuntimeError("No sprites found to assemble")

    # Calculate canvas bounds
    min_x = min(layer["left"] for layer in layers)
    min_y = min(layer["top"] for layer in layers)
    max_x = max(layer["left"] + layer["image"].width for layer in layers)
    max_y = max(layer["top"] + layer["image"].height for layer in layers)

    canvas_width = round(max_x - min_x) + PADDING * 2
    canvas_height = round(max_y - min_y) + PADDING * 2

    # Create transparent canvas
    canvas = Image.new("RGBA", (canvas_width, canvas_height), (0, 0, 0, 0))

    # Sort back-to-front using Unity sorting order
    layers.sort(key=lambda layer: (layer["order"], layer["index"]))

    # Draw layers
    for layer in layers:
        x = round(layer["left"] - min_x + PADDING)
        y = round(layer["top"] - min_y + PADDING)
        canvas.alpha_composite(layer["image"], (x, y))

    # Ensure parent directory exists and save
    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output_path)
    
    return

def main():
    print(f"Loading bundle: {BUNDLE_PATH}")
    gameobjects, transforms, renderers = load_bundle(str(BUNDLE_PATH))

    # Get all possible character names
    all_character_roots = find_character_roots(gameobjects, transforms)
    
    # all names are duplicated, like "Hero_name_Ui" and "Hero_name_Core", we can only assemble first (they give same image)
    target_regex = re.compile(r"^Hero_[A-Za-z]+_Ui$", re.IGNORECASE)
    character_roots = [name for name in all_character_roots if target_regex.match(name)]
    print(f"Found {len(character_roots)} possible characters to process.\n")

    # Loop them
    success_count = 0
    
    for target_name in character_roots:
        try:
            # Find the main transform for this character
            hero_transform = find_transform_for_gameobject(target_name, gameobjects, transforms)
            
            # Some characters might not have a "Root" child, so we check
            root_transform = find_root(hero_transform, gameobjects, transforms)
            if root_transform is None:
                print(f"Skipping {target_name}: No 'Root' transform found.")
                continue

            # Extract the sprites
            layers = extract_sprites(root_transform, gameobjects, transforms, renderers)
            
            if not layers:
                print(f"Skipping {target_name}: No sprites found under Root.")
                continue

            # Assemble and save
            output_path = ASSEMBLED_DIR / f"{target_name}.png"
            
            assemble_image(layers, output_path)

            success_count += 1

        except Exception as e:
            # If a character fails for any reason, print the error and move to the next one
            print(f"  Error processing {target_name}: {e}")

    print(f"\nFinished! Successfully assembled {success_count} out of {len(character_roots)} characters.")


if __name__ == "__main__":
    main()
