
from pathlib import Path
import sys
import UnityPy
import re

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from project_config import ANDROID_DIR, GAMEPLAY_OBJECTS

OBJECT_DIR = ANDROID_DIR / "object_bundles"

# these 3 were already inside apk: Mr+Autofire_5.1.2_APKPure/games.lightheart.mrautofire/assets/aa/Android
FIRST_THREE = [
    ANDROID_DIR / "world00_assets_all_7b003cc241d45038be1fafbf995930b6.bundle",
    ANDROID_DIR / "world01_assets_all_c320d66dc2f0d9bd9da7b6fe146ff44e.bundle",
    ANDROID_DIR / "world02_assets_all_30170205cc1986eba9de7f7cd714cb4f.bundle",
]

BUNDLES = FIRST_THREE + sorted(OBJECT_DIR.glob("*.bundle"))
BUNDLES = list(dict.fromkeys(BUNDLES))

# Check that every requested bundle exists
missing = [p for p in BUNDLES if not p.is_file()]
if missing:
    raise FileNotFoundError(
        "Missing bundle files:\n" + "\n".join(str(p) for p in missing)
    )

print(f"Loading {len(BUNDLES)} bundles...")

OUTPUT_DIR = GAMEPLAY_OBJECTS
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

env = UnityPy.load(*[str(p) for p in BUNDLES])

KEEP = re.compile(
    r"platform|object|box|wall|brick|chest|pipe|"
    r"ground|cave|barrel|crate|breakable",
    re.IGNORECASE
)

EXCLUDE = re.compile(
    r"decoration|background|bg_|shadow|particle|addonplatform|"
    r"effect|glow|light|foreground|autolevel|tileset|"
    r"Pets_CageLockBox|starbox_star|Flashbox_Star|BonusboxIcons|turret|ground_filler|" # miscellaneous
    r"envArt_W0_", # weird images
    re.IGNORECASE
)

exported = 0
skipped = 0
seen = set()

for obj in env.objects:
    if obj.type.name != "Sprite":
        continue

    try:
        data = obj.read()
        name = data.m_Name

        if not KEEP.search(name):
            skipped += 1
            continue

        if EXCLUDE.search(name):
            skipped += 1
            continue

        image = data.image
        if image is None:
            continue

        safe_name = re.sub(r'[<>:"/\\|?*]', "_", name)
        filename = safe_name + ".png"

        if filename in seen:
            filename = f"{safe_name}_{obj.path_id}.png"

        seen.add(filename)

        image.save(OUTPUT_DIR / filename)
        exported += 1
        print(f"EXPORTED: {filename}")

    except Exception as e:
        print(f"ERROR: {e}")

print("\n========== SUMMARY ==========")
print(f"Bundles scanned: {len(BUNDLES)}")
print(f"Sprites exported: {exported}")
print(f"Sprites skipped: {skipped}")
print(f"Output: {OUTPUT_DIR.resolve()}")
