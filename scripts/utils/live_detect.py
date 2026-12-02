import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from ultralytics import YOLO

from project_config import BEST_MODEL, VIDEO_SOURCE


# config dataclass
@dataclass(frozen=True)
class Config:
    model_path: Path = Path(str(BEST_MODEL))
    video_source: str = str(VIDEO_SOURCE)
    confidence: float = 0.2
    image_size: int = 640
    window_name: str = "MR Autofire - YOLO Live Detection"
    quit_key: str = "q"
    debug_mode: bool = False


# load model
def load_model(cfg: Config) -> YOLO:
    print(f"Loading YOLO model from {cfg.model_path}...")
    model = YOLO(str(cfg.model_path))
    print("Model loaded!")
    print("Classes:", model.names)
    return model


# video capture
def open_capture(cfg: Config, debug_mode: bool) -> cv2.VideoCapture:
    if not debug_mode:
        cap = cv2.VideoCapture(cfg.video_source, cv2.CAP_V4L2)
    else:
        cap = cv2.VideoCapture(cfg.video_source)
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open Android video stream. Check scrcpy and {cfg.video_source}.")
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    print("Android stream connected!")
    return cap


def read_frame(cap: cv2.VideoCapture) -> Optional[np.ndarray]:
    ret, frame = cap.read()
    return frame if ret else None


def run_inference(model: YOLO, frame: np.ndarray, cfg: Config):
    """Return a single Results object"""
    results = model.predict(
        source=frame,
        conf=cfg.confidence,
        imgsz=cfg.image_size,
        verbose=False,
    )
    return results[0]


def annotate(frame: np.ndarray, result, fps: float) -> np.ndarray:
    annotated = result.plot()
    cv2.putText(
        annotated,
        f"FPS: {fps:.1f}",
        (15, 35),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        (0, 255, 0),
        1,
    )
    return annotated


def log_detections(result, model: YOLO) -> None:
    """May be used for logging or debugging."""
    for box in result.boxes:
        _ = int(box.cls[0])
        _ = float(box.conf[0])


def run(cfg: Config, debug_mode: bool = False) -> None:
    model = load_model(cfg)
    cap = open_capture(cfg, debug_mode)

    print("Press Q to quit.")
    prev_time = time.time()

    try:
        while True:
            frame = read_frame(cap)
            if frame is None:
                print("Waiting for video frame...")
                continue

            result = run_inference(model, frame, cfg)

            current_time = time.time()
            fps = 1.0 / max(current_time - prev_time, 0.0001)
            prev_time = current_time

            annotated = annotate(frame, result, fps)
            log_detections(result, model)

            cv2.imshow(cfg.window_name, annotated)
            if cv2.waitKey(1) & 0xFF == ord(cfg.quit_key):
                break
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    if Config().debug_mode:
        cfg = Config(video_source="dataset/example.mp4") # this is a pre recorder video from game.
        run(cfg, debug_mode=True)
    else:
        run(Config())