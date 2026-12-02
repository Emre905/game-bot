# scripts/bot.py
import threading
import time
import cv2

from scripts.utils.live_detect import (
    Config as DetectConfig,
    load_model,
    open_capture,
    read_frame,
    run_inference,
    annotate,
)
from scripts.utils import move
from project_config import BEST_MODEL, VIDEO_SOURCE


class BotConfig:
    # detection
    confidence: float = 0.2
    image_size: int = 640

    # action timing
    jump_interval: float = 2.0          # jump every N seconds
    double_jump_on_even: bool = True    # alternate single / double jump
    right_amount: int = 3               # move.right(N) per tick
    right_sleep: float = 0.05           # sleep between right() ticks

    dry_run: bool = False
    debug_mode: bool = True
    window_name: str = "MR Autofire BOT"



class Bot:
    def __init__(self, cfg: BotConfig):
        self.cfg = cfg
        self.running = True

        self.detect_cfg = DetectConfig(
            model_path=BEST_MODEL,
            video_source=VIDEO_SOURCE,
            confidence=cfg.confidence,
            image_size=cfg.image_size,
            window_name=cfg.window_name,
            quit_key="q",
            debug_mode=cfg.debug_mode,
        )

        self.model = load_model(self.detect_cfg)
        self.cap = open_capture(self.detect_cfg, debug_mode=cfg.debug_mode)

        # Action state
        self.last_jump_time = time.time()
        self.jump_count = 0

    def send_jump(self) -> None:
        self.jump_count += 1

        if self.cfg.dry_run:
            return

        if self.cfg.double_jump_on_even and self.jump_count % 2 == 0:
            move.jump(2)
            move.jump(1)
        else:
            move.jump(2)

    def movement_loop(self) -> None:
        while self.running:
            if not self.cfg.dry_run:
                move.right(self.cfg.right_amount)
            time.sleep(self.cfg.right_sleep)

    def run(self) -> None:
        print("Bot started. Press Q to quit.")

        movement_thread = None
        try:
            if not self.cfg.dry_run:
                movement_thread = threading.Thread(
                    target=self.movement_loop, daemon=True
                )
                movement_thread.start()

            prev_time = time.time()

            while True:
                frame = read_frame(self.cap)
                if frame is None:
                    continue

                now = time.time()

                # YOLO inference (kept so detections are available for future logic)
                result = run_inference(self.model, frame, self.detect_cfg)

                # Jump on a fixed timer
                if now - self.last_jump_time >= self.cfg.jump_interval:
                    self.send_jump()
                    self.last_jump_time = now

                if self.cfg.debug_mode:
                    fps = 1.0 / max(now - prev_time, 0.0001)
                    annotated = annotate(frame, result, fps)
                    cv2.imshow(self.cfg.window_name, annotated)

                prev_time = now

                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
        finally:
            self.running = False
            self.cap.release()
            cv2.destroyAllWindows()
            if movement_thread is not None:
                movement_thread.join(timeout=1.0)


if __name__ == "__main__":
    bot = Bot(BotConfig())
    bot.run()