#!/usr/bin/env python3
"""
Projector capture with the Raspberry Pi HQ camera.

1. Starts in CONTINUOUS mode: live preview so you can aim and focus.
2. Press 's' (with the preview window focused) to switch to TRIGGERED mode.
3. In TRIGGERED mode, each rising edge on GPIO 22 grabs the first frame whose
   exposure starts after the trigger, shows it (window stays open) and saves it
   to ./frames next to this script as frame_0001.png, frame_0002.png, ...

White balance (works in both modes, window must be focused):
    r / f   red gain   up / down
    b / v   blue gain  up / down
    a       back to auto white balance
Auto WB is on at start. The first r/f/b/v press freezes the current auto
gains and switches to manual, so tweaks start from where auto WB was.

Image is flipped horizontally. Esc or Ctrl+C quits.

Requires: picamera2, gpiozero, OpenCV  (sudo apt install python3-opencv)
"""

import queue
import threading
import time
from pathlib import Path

import cv2
from gpiozero import DigitalInputDevice
from libcamera import Transform
from picamera2 import Picamera2

GPIO_PIN = 22            # BCM numbering (physical pin 15)
# Stable time after each trigger: 1/6 s frame period x 0.75 (claw pull-down)
STABLE_WINDOW_MS = 1000 / 6 * 0.75     # = 125 ms
EXPOSURE_US = 4000       # can go up to ~19000 at 50 fps
FRAME_RATE = 50          # max for the HQ camera's 2028x1080 mode
WIDTH, HEIGHT = 1920, 1080
GAIN_STEP = 0.05         # white balance step per key press
WINDOW_NAME = "Projector"

# Saving: PNG at 1920x1080 is too slow on a Pi to keep up with ~6 fps
SAVE_FORMAT = "jpg"      # "jpg" (fast, ~0.5 MB) or "png" (lossless, slow, ~3-4 MB)
JPEG_QUALITY = 95        # 90-98 is visually near-lossless
SAVE_THREADS = 3         # parallel writers (OpenCV releases the GIL while encoding)
MAX_QUEUE = 40           # max frames waiting to be saved (~250 MB of RAM)

FRAMES_DIR = Path(__file__).resolve().parent / "frames"
FRAMES_DIR.mkdir(exist_ok=True)

trigger = DigitalInputDevice(GPIO_PIN, pull_up=False)

picam2 = Picamera2()
config = picam2.create_video_configuration(
    main={"size": (WIDTH, HEIGHT), "format": "RGB888"},   # BGR order for OpenCV
    sensor={"output_size": (2028, 1080)},
    transform=Transform(hflip=True),                       # horizontal flip
    controls={
        "FrameRate": FRAME_RATE,
        "AeEnable": False,          # fixed exposure: auto-exposure would drift
        "ExposureTime": EXPOSURE_US,
        "AnalogueGain": 4.0,        # raise if images are too dark
        "AwbEnable": True,          # auto white balance at start
    },
    buffer_count=4,
)
picam2.configure(config)
picam2.start()

# Rough rolling-shutter readout time for this mode (~1 frame period)
readout_ns = int(1e9 / FRAME_RATE)
window_ns = int(STABLE_WINDOW_MS * 1_000_000)
exposure_ns = EXPOSURE_US * 1000

cv2.namedWindow(WINDOW_NAME, cv2.WND_PROP_FULLSCREEN)
cv2.setWindowProperty(WINDOW_NAME, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)


# ---- White balance --------------------------------------------------------
wb = {"auto": True, "red": 1.0, "blue": 1.0}


def handle_wb_key(key):
    """Adjust white balance for r/f/b/v/a. Returns True if the key was used."""
    if key == ord("a"):
        picam2.set_controls({"AwbEnable": True})
        wb["auto"] = True
        print("White balance: AUTO")
        return True

    steps = {ord("r"): ("red", +1), ord("f"): ("red", -1),
             ord("b"): ("blue", +1), ord("v"): ("blue", -1)}
    if key not in steps:
        return False

    if wb["auto"]:
        # Start manual tweaks from the gains auto WB is using right now
        red, blue = picam2.capture_metadata()["ColourGains"]
        wb.update(auto=False, red=red, blue=blue)

    channel, direction = steps[key]
    wb[channel] = min(max(wb[channel] + direction * GAIN_STEP, 0.1), 8.0)
    # Setting ColourGains turns auto white balance off
    picam2.set_controls({"AwbEnable": False,
                         "ColourGains": (wb["red"], wb["blue"])})
    print(f"White balance: MANUAL  red={wb['red']:.2f}  blue={wb['blue']:.2f}")
    return True


# ---- Background saver so writing files never delays GPIO polling ----------
save_queue = queue.Queue(maxsize=MAX_QUEUE)   # bounded: can never eat all RAM

if SAVE_FORMAT == "png":
    SAVE_PARAMS = [cv2.IMWRITE_PNG_COMPRESSION, 1]
else:
    SAVE_PARAMS = [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY]


def saver():
    while True:
        item = save_queue.get()
        if item is None:
            break
        path, img = item
        if not cv2.imwrite(str(path), img, SAVE_PARAMS):
            print(f"ERROR: could not write {path} (disk full?)")


saver_threads = [threading.Thread(target=saver, daemon=True)
                 for _ in range(SAVE_THREADS)]
for t in saver_threads:
    t.start()


def grab_frame_after(t_trigger_ns):
    """Return the first frame that started exposing at or after the trigger."""
    while True:
        request = picam2.capture_request()
        try:
            ts = request.get_metadata()["SensorTimestamp"]  # ns, CLOCK_MONOTONIC
            if ts >= t_trigger_ns:
                return request.make_array("main"), ts
        finally:
            request.release()


try:
    # ---- CONTINUOUS mode ---------------------------------------------------
    print("Continuous preview. 's' = triggered mode, r/f b/v = WB, "
          "a = auto WB, Esc = quit.")
    quit_now = False
    while True:
        cv2.imshow(WINDOW_NAME, picam2.capture_array("main"))
        key = cv2.waitKey(1) & 0xFF
        if key == ord("s"):
            break
        if key == 27:
            quit_now = True
            break
        handle_wb_key(key)

    # ---- TRIGGERED mode ----------------------------------------------------
    if not quit_now:
        print(f"Triggered mode: waiting for pulses on GPIO {GPIO_PIN}. "
              f"Saving to {FRAMES_DIR}")
        frame_no = 0
        last_state = trigger.value == 1   # don't fire if the pin is already high
        last_gui = time.monotonic()

        while True:
            state = trigger.value == 1

            if state and not last_state:            # rising edge
                t_trigger = time.monotonic_ns()
                frame, ts = grab_frame_after(t_trigger)

                frame_end = ts + readout_ns + exposure_ns - t_trigger
                if frame_end > window_ns:
                    print(f"Warning: frame finished {frame_end/1e6:.1f} ms after "
                          f"trigger (window is {STABLE_WINDOW_MS:.1f} ms)")

                frame_no += 1
                backlog = save_queue.qsize()
                if backlog >= MAX_QUEUE:
                    print("WARNING: saving can't keep up - waiting for disk, "
                          "the next trigger may be missed")
                # Blocks only if the queue is full, instead of filling RAM
                save_queue.put(
                    (FRAMES_DIR / f"frame_{frame_no:04d}.{SAVE_FORMAT}", frame))

                cv2.imshow(WINDOW_NAME, frame)      # replace the displayed image
                print(f"Frame {frame_no} captured  (save backlog: {backlog})")

            last_state = state

            # Keep the window responsive and read keys without slowing polling
            now = time.monotonic()
            if now - last_gui > 0.05:
                key = cv2.waitKey(1) & 0xFF
                if key == 27:                       # Esc quits
                    break
                handle_wb_key(key)
                last_gui = now

            time.sleep(0.0002)                      # 0.2 ms poll

except KeyboardInterrupt:
    pass
finally:
    print("Finishing saves...")
    for _ in saver_threads:
        save_queue.put(None)
    for t in saver_threads:
        t.join()
    picam2.stop()
    picam2.close()
    trigger.close()
    cv2.destroyAllWindows()
