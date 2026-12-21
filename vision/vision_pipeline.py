#!/usr/bin/env python3
"""
vision_pipeline.py
==================
YOLOv8 pipeline for image, video file, or IP Webcam stream.
Sends detections to FastAPI backend with debounce.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, Iterable, Optional, Tuple

import cv2
import requests
from ultralytics import YOLO

DEFAULT_API_URL = os.environ.get("VISION_API_URL", "http://localhost:8000/vision/scan")
DEFAULT_MODEL = "yolov8n.pt"
DEFAULT_CONF = 0.5
DEFAULT_DEBOUNCE_S = 5.0
API_TIMEOUT_S = 3.0
STREAM_MAX_RETRIES = 5
STREAM_RETRY_DELAY_S = 3.0

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}
VIDEO_EXTS = {".mp4", ".avi", ".mov", ".mkv", ".wmv", ".flv", ".webm", ".m4v"}
URL_PREFIXES = ("http://", "https://", "rtsp://", "rtmp://")

WINDOW_NAME = "YOLOv8 Vision Pipeline  (press 'q' to quit)"
log = logging.getLogger("vision")


def detect_source_type(source: str) -> str:
    if source.lower().startswith(URL_PREFIXES):
        return "stream"
    path = Path(source)
    if not path.is_file():
        raise FileNotFoundError(f"File not found: {source}")
    ext = path.suffix.lower()
    if ext in IMAGE_EXTS:
        return "image"
    if ext in VIDEO_EXTS:
        return "video"
    raise ValueError(f"Unsupported file extension '{ext}'")


class Debouncer:
    def __init__(self, interval: float) -> None:
        self.interval = interval
        self._last_sent: Dict[str, float] = {}

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        last = self._last_sent.get(key)
        if last is not None and (now - last) < self.interval:
            return False
        self._last_sent[key] = now
        return True


class ApiClient:
    def __init__(self, url: str, enabled: bool = True) -> None:
        self.url = url
        self.enabled = enabled
        self._session = requests.Session()
        self._pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="api")

    def send(self, product_name: str, quantity: int, confidence: float) -> None:
        if not self.enabled:
            return
        payload = {
            "product_name": product_name,
            "quantity": int(quantity),
            "confidence": round(float(confidence), 4),
        }
        self._pool.submit(self._post, payload)

    def _post(self, payload: dict) -> None:
        try:
            resp = self._session.post(self.url, json=payload, timeout=API_TIMEOUT_S)
            resp.raise_for_status()
            log.info("SENT   %s -> HTTP %s", payload, resp.status_code)
        except requests.exceptions.ConnectionError:
            log.error("API unreachable at %s", self.url)
        except requests.exceptions.Timeout:
            log.error("API timed out: %s", self.url)
        except requests.exceptions.RequestException as exc:
            log.error("API request failed: %s", exc)

    def close(self) -> None:
        self._pool.shutdown(wait=True)
        self._session.close()


def summarize_detections(result) -> Dict[str, Tuple[int, float]]:
    summary: Dict[str, Tuple[int, float]] = {}
    if result.boxes is None or len(result.boxes) == 0:
        return summary
    names = result.names
    for cls_id, conf in zip(result.boxes.cls.tolist(), result.boxes.conf.tolist()):
        name = names[int(cls_id)]
        count, best = summary.get(name, (0, 0.0))
        summary[name] = (count + 1, max(best, float(conf)))
    return summary


def handle_result(result, debouncer: Debouncer, api: ApiClient) -> None:
    for name, (qty, conf) in summarize_detections(result).items():
        log.info("DETECT %-15s qty=%d conf=%.2f", name, qty, conf)
        if debouncer.allow(name):
            api.send(name, qty, conf)


def show_frame(frame) -> bool:
    cv2.imshow(WINDOW_NAME, frame)
    key = cv2.waitKey(1) & 0xFF
    if key == ord("q"):
        return False
    try:
        if cv2.getWindowProperty(WINDOW_NAME, cv2.WND_PROP_VISIBLE) < 1:
            return False
    except cv2.error:
        pass
    return True


def run_image(model: YOLO, args, debouncer: Debouncer, api: ApiClient) -> None:
    results = model.predict(
        args.source, conf=args.conf, device=args.device, imgsz=args.imgsz, verbose=False
    )
    result = results[0]
    handle_result(result, debouncer, api)
    annotated = result.plot()

    if args.save:
        out = Path(args.output) if args.output else _default_output(args.source, "_annotated")
        cv2.imwrite(str(out), annotated)
        log.info("Saved annotated image to %s", out)

    if not args.no_show:
        cv2.imshow(WINDOW_NAME, annotated)
        log.info("Press any key in the image window to close it.")
        cv2.waitKey(0)
        cv2.destroyAllWindows()


def run_frames(model: YOLO, args, debouncer: Debouncer, api: ApiClient, live: bool) -> None:
    writer: Optional[cv2.VideoWriter] = None
    attempts = 0
    try:
        while True:
            try:
                frames = model.predict(
                    args.source, stream=True, conf=args.conf,
                    device=args.device, imgsz=args.imgsz, verbose=False,
                )
                for result in frames:
                    attempts = 0
                    handle_result(result, debouncer, api)
                    annotated = result.plot()

                    if args.save:
                        writer = writer or _open_writer(args, annotated)
                        writer.write(annotated)

                    if not args.no_show and not show_frame(annotated):
                        log.info("Quit requested by user.")
                        return

                if not live:
                    log.info("Finished processing video.")
                    return
                raise ConnectionError("stream ended unexpectedly")

            except KeyboardInterrupt:
                raise
            except Exception as exc:
                if not live:
                    log.error("Video processing failed: %s", exc)
                    return
                attempts += 1
                if attempts > STREAM_MAX_RETRIES:
                    log.error("Stream lost (%s). Giving up after %d retries.", exc, STREAM_MAX_RETRIES)
                    return
                log.warning("Stream disconnected (%s). Reconnecting in %.0fs (%d/%d)...",
                            exc, STREAM_RETRY_DELAY_S, attempts, STREAM_MAX_RETRIES)
                time.sleep(STREAM_RETRY_DELAY_S)
    finally:
        if writer is not None:
            writer.release()
        if not args.no_show:
            cv2.destroyAllWindows()


def _open_writer(args, first_frame) -> cv2.VideoWriter:
    h, w = first_frame.shape[:2]
    fps = 25.0
    if not args.source.lower().startswith(URL_PREFIXES):
        cap = cv2.VideoCapture(args.source)
        fps = cap.get(cv2.CAP_PROP_FPS) or fps
        cap.release()

    if args.output:
        out = Path(args.output)
    else:
        suffix = Path(args.source).suffix if Path(args.source).suffix else ".mp4"
        out = Path(f"stream_{int(time.time())}{suffix}") if args.source.lower().startswith(URL_PREFIXES) \
            else _default_output(args.source, "_annotated")
        args.output = str(out)

    writer = cv2.VideoWriter(str(out), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    if not writer.isOpened():
        raise RuntimeError(f"Could not open video writer for {out}")
    log.info("Recording annotated output to %s (%.1f fps, %dx%d)", out, fps, w, h)
    return writer


def _default_output(source: str, tag: str) -> Path:
    p = Path(source)
    return p.with_name(f"{p.stem}{tag}{p.suffix}")


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="YOLOv8 pipeline for image, video file or IP Webcam stream.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("--source", required=True, help="Image path, video path, or stream URL")
    p.add_argument("--api-url", default=DEFAULT_API_URL, help="Backend endpoint")
    p.add_argument("--model", default=DEFAULT_MODEL, help="YOLOv8 weights file")
    p.add_argument("--conf", type=float, default=DEFAULT_CONF, help="Confidence threshold")
    p.add_argument("--debounce", type=float, default=DEFAULT_DEBOUNCE_S, help="Debounce seconds")
    p.add_argument("--device", default="cpu", help="Inference device")
    p.add_argument("--imgsz", type=int, default=640, help="Inference image size")
    p.add_argument("--save", action="store_true", help="Save annotated image/video")
    p.add_argument("--output", default=None, help="Output path for --save")
    p.add_argument("--no-show", action="store_true", help="Don't open display windows")
    p.add_argument("--no-api", action="store_true", help="Detect only; don't call the backend")
    p.add_argument("--verbose", action="store_true", help="Show debug logs")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )

    try:
        mode = detect_source_type(args.source)
    except (FileNotFoundError, ValueError) as exc:
        log.error("%s", exc)
        return 1
    log.info("Source: %s  ->  mode: %s", args.source, mode.upper())

    try:
        model = YOLO(args.model)
    except Exception as exc:
        log.error("Could not load model '%s': %s", args.model, exc)
        return 1
    log.info("Model loaded: %s on device=%s, conf>%.2f", args.model, args.device, args.conf)

    debouncer = Debouncer(args.debounce)
    api = ApiClient(args.api_url, enabled=not args.no_api)
    if not args.no_api:
        log.info("Backend: %s (debounce %.1fs)", args.api_url, args.debounce)

    try:
        if mode == "image":
            run_image(model, args, debouncer, api)
        else:
            run_frames(model, args, debouncer, api, live=(mode == "stream"))
    except KeyboardInterrupt:
        log.info("Interrupted by user (Ctrl+C).")
    except Exception as exc:
        log.error("Unexpected failure: %s", exc)
        return 1
    finally:
        api.close()

    log.info("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
