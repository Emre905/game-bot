from pathlib import Path
import tomllib


PROJECT_ROOT = Path(__file__).resolve().parent

with (PROJECT_ROOT / "config.toml").open("rb") as config_file:
    CONFIG = tomllib.load(config_file)


def resolve_path(value: str) -> Path:
    path = Path(value).expanduser()
    if path.is_absolute():
        return path
    return PROJECT_ROOT / path


def project_path(config_key: str) -> Path:
    return resolve_path(CONFIG["paths"][config_key])


APK_ROOT = project_path("apk_root")
ANDROID_DIR = APK_ROOT / "assets" / "aa" / "Android"
MODEL_RUNS = project_path("model_runs")
BEST_MODEL = MODEL_RUNS / CONFIG["paths"]["best_model_name"] / "weights" / "best.pt"
DATASET = PROJECT_ROOT / "dataset"
TRAINING_EXPORT = DATASET / "export_extracted_objects"
COMPARISON_IMAGES = DATASET / "untrained_images"
OUTPUTS = PROJECT_ROOT / "outputs"
MODEL_COMPARISONS = OUTPUTS / "model_comparisons"
LABEL_STUDIO_IMPORT = PROJECT_ROOT / "label_studio_import"
EXPORTED_OBJECTS = PROJECT_ROOT / "exported_objects"
GAMEPLAY_OBJECTS = LABEL_STUDIO_IMPORT / "extracted_gameplay_objects"
ASSEMBLED_HEROES = LABEL_STUDIO_IMPORT / "assembled_heros"
VIDEO_SOURCE = CONFIG["video"]["source"]
