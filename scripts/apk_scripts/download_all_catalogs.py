#download world assets from catalog

from pathlib import Path
import sys
from addressablestools import parse_binary
import requests
import time
import re

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from project_config import ANDROID_DIR, APK_ROOT

ROOT = APK_ROOT

catalog = parse_binary((ROOT / "assets/aa/catalog.bin").read_bytes())

OUTPUT = ROOT / "assets/aa/Android/object_bundles"
OUTPUT.mkdir(parents=True, exist_ok=True)

def is_environment_bundle(name):
    if not name.endswith(".bundle"):
        return False

    # Exclude numbered world##_assets_all bundles
    if re.match(r"^world\d+_assets_all_", name):
        return False

    prefixes = (
        "worldweapon",
        "worldarcade",
        "worldarena",
        "worldboss",
        "worldbunny",
        "worldcoin",
        "worlddamage",
        "worldelemental",
        "worldendless",
        "worldevent",
        "worldfire",
        "worldgauntlet",
        "worldgem",
        "worldguild",
        "worldheist",
        "worldhorde",
        "worldice",
        "worldjetpack",
        "worldlightning",
        "worldmetal",
        "worldpet",
        "worldpoison",
        "worldtest",
        "worldtower",
        "worldvoid",
        "tilesets",
        "tilessets",
    )

    return name.startswith(prefixes)

jobs = {}

for key, locations in catalog.resources.items():
    name = str(key)

    if not is_environment_bundle(name):
        continue

    for loc in locations:
        url = str(loc.internal_id)

        if url.startswith("https://"):
            jobs[name] = (
                url,
                getattr(loc.data, "bundle_size", None)
            )
            break

print(f"Found {len(jobs)} additional environment bundles.")

session = requests.Session()
last_request = 0

for i, (name, (url, expected_size)) in enumerate(sorted(jobs.items()), 1):
    destination = OUTPUT / name

    if destination.exists() and (
        expected_size is None or destination.stat().st_size == expected_size
    ):
        print(f"[{i}/{len(jobs)}] SKIP {name}")
        continue

    delay = 1 - (time.monotonic() - last_request)
    if delay > 0:
        time.sleep(delay)

    last_request = time.monotonic()
    temp = destination.with_suffix(".bundle.part")

    try:
        print(f"[{i}/{len(jobs)}] GET {name}")

        with session.get(url, stream=True, timeout=(20, 120)) as response:
            response.raise_for_status()

            size = 0
            with open(temp, "wb") as f:
                for chunk in response.iter_content(1024 * 1024):
                    if chunk:
                        f.write(chunk)
                        size += len(chunk)

        if expected_size is not None and size != expected_size:
            raise ValueError(f"Expected {expected_size}, received {size}")

        temp.replace(destination)
        print(f"    OK ({size:,} bytes)")

    except Exception as e:
        temp.unlink(missing_ok=True)
        print(f"    FAILED: {e}")

print(f"\nAll saved in: {OUTPUT}")
