
import sys
from pathlib import Path
import UnityPy

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from project_config import ANDROID_DIR

BUNDLE = ANDROID_DIR / "characternonskinned_assets_all_cadda56532d2e0387928f1f34907e37c.bundle"

env = UnityPy.load(str(BUNDLE))

gameobjects = {}

for obj in env.objects:
    if obj.type.name == "GameObject":
        data = obj.read()
        gameobjects[obj.path_id] = data

roots = []

for obj in env.objects:
    if obj.type.name != "Transform":
        continue

    transform = obj.read()

    if not transform.m_Father:
        go = transform.m_GameObject.read()
        name = go.m_Name

        if any(word in name.lower() for word in [
            "hero", "enemy", "boss", "grunt",
            "character", "monster", "flyer",
            "piggy", "biggy"
        ]):
            roots.append(name)

for name in sorted(set(roots)):
    print(name)

print("\nTotal:", len(set(roots)))
