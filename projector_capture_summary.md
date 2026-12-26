# Raspberry Pi HQ Camera – Projector Frame Capture

A Python script (`gpio_preview.py`) that captures film frames from a projector with the Raspberry Pi HQ camera. A pulse on GPIO 22 marks each film frame; on each pulse the script grabs a frame while the image is stable, shows it, and saves it to disk.

## Hardware and software

- Raspberry Pi with the HQ camera (IMX477), Raspberry Pi OS Bookworm or later
- Trigger signal on **GPIO 22** (BCM numbering, physical pin 15), **3.3 V logic only** (5 V will damage the Pi). An internal pull-down holds the pin low between pulses.
- Python libraries: `picamera2`, `gpiozero`, `libcamera` (preinstalled), and OpenCV:
  ```
  sudo apt install -y python3-opencv
  ```
  Don't use `pip install opencv-python` on Bookworm. If you use a virtual environment, create it with `--system-site-packages` so it can see OpenCV and Picamera2.

## How it works

1. **Continuous mode (at start):** live fullscreen preview for aiming and focusing.
2. Press **s** to switch to **triggered mode**.
3. **Triggered mode:** the script checks GPIO 22 every 0.2 ms. On each rising edge it:
   - takes the first camera frame whose exposure started *after* the trigger (using the frame's `SensorTimestamp`)
   - shows it in the fullscreen window, which stays open; each new frame replaces the last
   - saves it to `frames/` next to the script as `frame_0001.jpg`, `frame_0002.jpg`, …
   - prints a warning if the frame may have finished exposing after the stable window

The camera runs continuously, because it can't start an exposure the instant a pulse arrives.

## Camera settings

| Setting | Value | Notes |
|---|---|---|
| Output resolution | 1920×1080 | scaled from the 2028×1080 sensor mode |
| Frame rate | 50 fps | maximum for that sensor mode |
| Exposure | 4000 µs, fixed | auto exposure off; can go up to ~19000 µs at 50 fps |
| Analogue gain | 4.0 | lower it if you raise the exposure |
| Flip | horizontal | done in the camera, so display and saved files are both flipped |
| White balance | auto at start | can be tuned by hand (see below) |

## Timing

`STABLE_WINDOW_MS = 1000 / 6 × 0.75 = 125 ms`

- 1/6 s is the projector frame period now that the shutter wheel is removed.
- × 0.75 leaves out the claw pull-down (transition) time.
- Worst case per capture: up to 20 ms until the next frame starts, plus about 20 ms rolling-shutter readout, plus 4 ms exposure, about **44 ms**. That fits well within 125 ms.
- The value is only used for the warning check. It doesn't change which frame is captured.
- To measure the window, put a scope on the trigger line and on a photodiode watching the projected image.

(The first version assumed a 27 ms window, with the shutter wheel fitted.)

## Keyboard controls (click the preview window first)

| Key | Action | Mode |
|---|---|---|
| s | switch to triggered mode | continuous |
| r / f | red gain up / down | both |
| b / v | blue gain up / down | both |
| a | back to auto white balance | both |
| Esc | quit | both |

The first r/f/b/v press freezes the current auto white-balance gains and switches to manual, so tweaks start from the auto result. The step is 0.05 per press, and the current gains print to the terminal. Green isn't adjusted separately, because camera gains are relative to green.

## Saving

| Setting | Default | Purpose |
|---|---|---|
| `SAVE_FORMAT` | `"jpg"` | `"png"` for lossless, but much slower and larger |
| `JPEG_QUALITY` | 95 | near-lossless, about 0.5 MB per frame |
| `SAVE_THREADS` | 3 | parallel writers |
| `MAX_QUEUE` | 40 | frames waiting to be saved, about 250 MB of RAM at most |

Each capture line shows the **save backlog**. Near 0 means saving keeps up. If it keeps rising, the disk is too slow; a USB 3 SSD fixes that.

## Issues fixed along the way

- **10 ms GPIO polling was too slow** for a 27 ms window. Now it's 0.2 ms.
- **The Picamera2 preview can't hold a still image**, so the display moved to an OpenCV fullscreen window.
- **"No module named cv2":** fixed by installing `python3-opencv` with apt.
- **Pi froze after 883 frames:** the save queue had no size limit and PNG writes couldn't keep up with ~6 fps, so frames piled up in RAM and the Pi started swapping. Fixed with JPEG, three writer threads and a bounded queue. Confirmed working.

## Things to remember

- **Numbering restarts at 1 on every launch** and overwrites earlier files. Stopping and restarting the motor is fine, since the script keeps counting, but rename or move `frames/` before relaunching the script.
- A trigger that is already high when you press **s** isn't counted. Capture starts at the next rising edge.
- Possible future change: continue numbering from the highest existing frame.
