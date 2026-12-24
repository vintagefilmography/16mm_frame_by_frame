# FRAME BY FRAME SCAN FOR FOR 16 MM FILM   
## Description  
This is the description of a homemade scanner that produces clean scans without any flicker or ghosting issues.  

 <img width="1536" height="1024" alt="Copilot_20260119_111446" src="https://github.com/user-attachments/assets/57405783-a069-4908-9d17-133564b4e475" />
 
Here is an HD video sample produced by the setup:  
https://youtu.be/DKIKSmaFK8o  

# Overview  
There are several makes of 16mm projectors out there that can be used for real time film scanning.  
Since the 16mm film generally has audio, the projector motor must be synched to produce the 24 fps speed  
required for sound. Generally the motors used are synchronous type locked to the AC frequency,  
either 50 or 60 HZ.  
The easiest method of scanning the film on these projectors is to use a global shutter camera and  
set the frame rate to 24 FPS and the results are pretty good and acceptable for most people.  
But this type of setup has one issue that is hard to resolve and that is ghosting.  
The ghosting effect happens during dynamic scenes with moving objects and appears as a duplicate object  
slightly shifted from the original object. This is caused by misaligned frames between the projector and the camera since there is no  
indication when the frame starts and in some case the camera will grab both frames.  
This is OK for stationary objects but it is an issue for moving scenes.  
There are several solutions out there that do not have this issue.  
Most of these solutions use the frame by frame scanning i.e. scanning each frame  
and then combining the frames into a video. 
Here are a few of them:  
https://github.com/vintagefilmography/trv16_frame_by_frame    
https://www.youtube.com/watch?v=I1iiv6xR5Xc&t=816s  
https://venturaimages.com/products/  
The TRV16 frame by frame is a pretty simple solution but it has alimited resolution around 800x600 pixels maximum.  
The camera frame rate is set at 48 FPS creating two separate 24 FPS videos. One of the videos is then picked as the output and is ghosting free.  
The Moviestuff products are no longer available and although some used units may still available  
they are of questionable quality and there is no support at all.  
The Venturaimages products are very good quality but very expensive. 
So, one possible good solution is to do your own scanner.  You can save quite a bit of money this way  
and the results are excellent and the cost is pretty reasonable.  
## 1. Objective and overall workflow
The goal is to digitize motion-picture film as a high-resolution, frame-by-frame image sequence and combine it with sound recorded during a separate normal-speed projection pass.

- **High-resolution pass:** Run modified CL16 projector slowly (target **6 film frames per second**). Use an optical cam trigger to capture one clean image for each stationary film frame with a Raspberry Pi HQ Camera.
- **Reference pass:** Run TRV16 projector and capture a lower-resolution video **with its already-synchronized soundtrack**. This camera is not frame synchronized to the film mechanism; its reference frames may occasionally include mixed/overlaid film frames with ghosting.
- **Computer reconstruction:** Play the high-resolution JPEG sequence at **24 FPS**, visually align it to the reference recording, and transfer/retime the reference audio as needed.

## 2. Projector motor-speed control

### Original concern

The projector uses a **single-phase synchronous AC motor** with a phase-shifting/run capacitor. Merely reducing AC voltage does not directly set synchronous speed; changing speed requires changing the electrical frequency (assuming the motor stays synchronized).

A frequency-changing controller is not automatically suitable for a capacitor-run motor: the capacitor reactance depends on frequency,

\[
X_C = \frac{1}{2\pi fC}.
\]

A conventional three-phase VFD's single terminal should **not** be assumed to be a suitable single-phase supply. An Amazon controller, product ID **B0GZVRDVL3**, was discussed but its exact suitability was not verified.

### Capacitor ideas (not yet validated)

Two selectable run-capacitor values were proposed for different operating frequencies, or alternatively a dedicated drive for separate motor windings. For constant capacitive reactance only, the rough scaling is

\[
C_2 \approx C_1(f_1/f_2).
\]

For a 60 Hz baseline and 15 Hz target, that suggests 4× the capacitance, **but this is not proof of adequate winding phase shift, torque, startup, or motor safety**. The motor's electrical ratings and wiring must be confirmed before implementation. At a fixed motor-to-projector ratio, nominal 24 FPS at 60 Hz would correspond to nominal 6 FPS at 15 Hz.

### Actual status

The projector has been modified mechanically, but the desired **6 FPS stable capture speed** has **not** yet been demonstrated with the final capture application. A later scan produced ~4,000 frames with stable capture at around **1 FPS**. The software limitation remains to be investigated separately from the motor and optics.

## 3. Shutter and light-source changes

- Original projector shutter: **three blades and three equal-width openings**, producing a **50% open duty cycle**.
- At 6 film FPS, one film frame lasts **166.7 ms** and an individual shutter opening lasts **166.7/6 ≈ 27.8 ms** (three openings per revolution and equal blade/opening widths).
- Film is stationary during most of each frame interval; actual stationary time is slightly shorter than 166.7 ms because of the fast transport transition.
- The user **removed the mechanical shutter** to eliminate the restricted illuminated window. The projector uses an **LED lamp**, which reduces (but does not entirely eliminate) concern about heating old film.
- The camera lens is **C-mount with an adjustable iris**. User testing found **50 ms exposure** works well; it is the preferred starting exposure.
- With no shutter, a capture is still valid only if the *whole rolling-shutter exposure/readout interval* falls within the film's stationary interval. Software-trigger latency and sensor readout matter even if the optical cam is mechanically aligned.
- The user manually positions/checks the cam trigger relative to the film's stationary period by rotating the shutter/drive mechanism and observing triggers; no separately adjustable programmed delay was requested.

## 4. Raspberry Pi camera, optical input, and wiring

**Hardware:** Raspberry Pi 4; Raspberry Pi HQ Camera using Sony **IMX477**; optical interrupter board associated with the projector cam; microSD local storage; live HDMI/Qt camera preview.

### Trigger wiring (3.3 V only)

| Trigger-board pin | Raspberry Pi | Purpose |
|---|---|---|
| J9 — VCC | Physical pin 1, **3.3 V** | Sensor supply |
| J10 — GND | Physical pin 6, GND | Shared ground |
| J4 — output | Physical pin 15, **BCM GPIO22** | Frame trigger |

The board includes an external **10 kΩ pull-up** on the phototransistor output. The infrared LED network was interpreted as **150 Ω equivalent**: two 100 Ω resistors in parallel (50 Ω), plus a 100 Ω series resistor. At 3.3 V and an illustrative ~1.3 V LED drop, that would supply ~13 mA. It was recommended to check the actual output voltage at J4 for blocked/unblocked beam; the available output LOW margin was not assumed guaranteed by calculation.

GPIO22 is **active low** when the light reaches the phototransistor; blocking it normally produces a HIGH level. The successfully tested GPIO Zero configuration was:

```python
from gpiozero import DigitalInputDevice
sensor = DigitalInputDevice(22, pull_up=None, active_state=False)
sensor.when_activated = callback  # falling edge; callback receives no arguments
```

An earlier version using `pull_up=None` **without** `active_state=False` generated an **invalid GPIO state** error; specifying active state fixed it.

## 5. Camera capture design and controls

The camera is kept running, producing **1920 × 1080 JPEG** images on each accepted GPIO trigger, with filenames such as:

```text
/home/elmo/projector_scans/
    frame000001.jpg
    frame000002.jpg
    ...
    trigger_log.csv
```

The capture software resumes numbering above the highest existing frame number and logs trigger/capture outcomes. The camera image needs a **horizontal (left/right) flip** in both preview and saved JPEG, implemented via `libcamera.Transform(hflip=1)` in the camera configuration.

### Live manual image controls

The user explicitly requires changes **during continuous scanning** because density and color may vary across old film. Controls originated from the related **TRV35** slide-digitizer project (source: `slide_recorder_gpio.py`), with analogue-gain selection added:

| Key | Behavior |
|---|---|
| **S** | Arm/pause GPIO22-triggered capture |
| **Space** | Single manual image capture while paused |
| **E** | Select exposure time |
| **K** | Select analogue gain |
| **C** | Enter/leave color mode |
| **R / G** | Select red / relative green adjustment in color mode |
| **U / D** | Increase/decrease selected parameter by ~10% |
| **M** | Reapply fixed manual exposure and analogue gain |
| **W** | Reapply manual white balance |
| **Q** | Exit after pending capture finishes |

Libcamera exposes **red and blue color gains**, not an independent green gain. The script's “green” adjustment reduces/increases both red and blue relative to green.

Initial settings evolved from 10 ms and 1× gain to the user's preferred **50,000 µs (50 ms)**, 1× analogue gain. The TRV35-derived initial manual white balance used roughly **red 1.5**, **blue 2.8**; both may be adjusted.

### Exposure/preview bug and fix

An earlier version showed a blank/black Qt preview and exposure apparently stuck at **0.06 ms**. Camera output reported:

```text
Selected unicam format: 2028x1080-pBCC
ExposureTime camera-reported limits: (60, 0, None)
AnalogueGain camera-reported limits: (1.0, 22.2608699798584, None)
```

The exposure maximum of **0** was unusable. An updated diagnostic script detects that invalid maximum and uses a conservative fallback **200,000 µs**; requested 10 ms and **E → U/D** then worked according to the user's test. Earlier code also risked blocking a Qt-backed preview by calling synchronous `capture_metadata()` before the GUI event loop started.

### Required preview behavior

- **Before S:** Free-running live preview for initial setup.
- **After S:** Main displayed image should change **only after a trigger-associated capture**, holding the previous captured frame between triggers.
- While armed: Display measured **projector FPS based on GPIO trigger intervals** (ideally ~6 FPS), plus saved/missed counts, and permit manual image adjustments.

One implementation hid the `QGlPicamera2` live widget when switching to a still-image page; this was suspected of stalling Picamera2's asynchronous request handling. A later correction kept the Qt GL camera widget active and visible in a small area while the main image displays triggered still frames. **That corrected application is not yet proven to sustain 6 FPS in real use.**

## 6. Capture-speed benchmark findings

The user ran `projector_capture_benchmark.py` and provided `benchmark.csv`. In the benchmark, the Picamera2 processing widget remained active.

| Metric | Mode 1: camera metadata | Mode 2: save JPEG | Mode 3: save + display JPEG |
|---|---:|---:|---:|
| Captures recorded | 188 | 294 | 305 |
| Median trigger rate | 5.90 FPS | 6.93 FPS | 6.54 FPS |
| Median completion | 1.36 ms | 61.12 ms | 57.03 ms |
| 95th-percentile completion | 9.18 ms | 73.31 ms | 71.31 ms |
| Maximum completion | 14.86 ms | 108.64 ms | 86.10 ms |
| Median separate display time | — | — | 25.64 ms |
| Failed benchmark operations | 0 | 0 | 0 |

At 6 FPS the frame interval is **166.7 ms**, so camera capture, JPEG compression, and microSD writing appeared **fast enough in the benchmark**. The benchmark did not prove that the fully integrated preview/control application has the same throughput.

**Unresolved:** During actual projector operation, stable acquisition was reported at less than/about 1 FPS. The latest live-preview/trigger-still strategy needs performance testing and possible redesign. Compare GPIO timestamps, Qt scheduling latency, capture completion, JPEG encoding, SD writing, and display work, and verify whether the camera widget remains serviced.

## 7. Reconstructing high-resolution video from frame scans

- Copy JPEGs from `/home/elmo/projector_scans` on the Pi to a Windows computer, for example with **WinSCP/SFTP**. **Copy, do not move**, until processing is validated.
- Keep only the desired film's frames in a directory such as `C:\FilmRestoration\hires_frames` and retain sequential filenames.
- Keep the longer **normal-speed reference video with its soundtrack** on the PC or external drive.
- Use **Python + OpenCV** for visual matching and **FFmpeg** for video assembly/audio extraction/retiming.
- Assemble high-res images at the **film's playback rate, nominally 24 FPS regardless of scanning speed**. For ~4,000 complete frames, duration is ~2:46.67.
- Avoid image enhancement or stabilization during the first sync test; first establish reliable timing and audio.

## 8. Sound synchronization: agreed approach

The **original reference picture and sound are already synchronized** because the sound track on film is physically offset to account for the distance between the projection gate and optical/magnetic pickup. **Do not compensate for sound-head separation a second time.**

The normal-speed camera is not synchronized to the projector. Reference frames may occasionally be blended or doubled, and such artifacts come and go. Therefore **do not use blended frames as reliable alignment anchors**, and do not assume they will appear in the same way in another pass. The user says that there are no dark frames in the reference recording.

Proposed scene-based method:

1. Detect sharp scene changes/distinctive events in the clean, triggered high-resolution sequence.
2. Independently detect scene changes in the 24 FPS reference recording.
3. Find corresponding events, checking images before/after the candidate change and ensuring **time-order consistency**.
4. Use matched events as an editable CSV **anchor map** from high-resolution film time to reference-video time.
5. Verify that the anchors correspond to the **correct portion** of a longer reference recording.
6. Retiming should affect **sound only**, preserving pitch where feasible; use FFmpeg to join corrected audio with the 24 FPS reconstructed images. Avoid jumps or audible seams at anchor boundaries.

If the projector's actual reference-pass speed differs from an exact 24 FPS, audio may need a smooth time correction; a mere initial offset is insufficient if drift accumulates. Very long sections without distinctive visual changes may need interpolation between anchors.

## 9. `projector_sync.py` bug and status of `projector_sync_v2.py`

### Original matching failure

The user supplied `anchors.csv` produced by the original sync analyzer. It proposed **34 matches**, all with `use=0` (rejected). Example values:

| Hi-res time (s) | Proposed reference time (s) |
|---:|---:|
| 4.167 | 1298.792 |
| 10.417 | 833.042 |
| 26.292 | 862.333 |
| 30.875 | 57.458 |
| 32.875 | 52.500 |

These reference times move backward and forward while film time increases. **They cannot be correct chronological film alignment.** The original script matched each candidate scene independently across the whole reference recording without adequately preserving temporal order. Do **not** set rejected matches to `use=1` or render based on that CSV.

### Version 2 approach

`projector_sync_v2.py` attempts to locate the approximate starting position of the scanned segment in the longer reference, fit a time-consistent sequence of scene changes, and support an optional manually estimated reference start time.

Example test command (Windows PowerShell):

```powershell
py projector_sync_v2.py analyze `
  --frames "hires_frames" `
  --reference "E:\Videos\reference.mp4" `
  --anchors "anchors_v2.csv" `
  --ref-start 300
```

`--ref-start` is the approximate reference-video time in **seconds** where the scanned segment begins; omit it if unknown. The default search window around a supplied start is ±8 seconds. By default 24 FPS is assumed; `--fps` can override that if the film's intended playback rate is different.

**Status:** The user later tested a **larger video** and reported that the output audio was **far out of synchronization**. Thus **v2 is not yet validated**, and a monotonic list of scene matches by itself is not enough: it might select the wrong portion of the reference video or an incorrect rate/mapping, or there may be an error in audio retiming. No final diagnosis has been made because the larger video's anchor CSV and corresponding reference/restored samples have not yet been supplied.

### Suggested debug handoff

Upload or share:

1. The **`anchors_v2.csv` from the problematic larger test**.
2. A short (20–60 second) sample of the **restored high-resolution video with audio** where sync is wrong.
3. The **corresponding scene** in the original low-resolution reference video with its already-synced audio (these segments may need different start timestamps).
4. If available, the `trigger_log.csv` to check missed/duplicated scans, plus how the 4,000 frames relate to the reference's starting scene.

First check chronological/visual anchor validity, alignment offset, relative time scaling, and audio segment joining. Do not trust automated matches or discard original recordings until validated.

## 10. Main code artifacts discussed

| Script | Purpose / status |
|---|---|
| `slide_recorder_gpio.py` (TRV35 project) | Earlier slide-digitizer controls; source for manual exposure/color keyboard behavior. |
| `projector_gpio_capture.py` | Early GPIO22-triggered JPEG recorder. |
| `projector_gpio_capture_manual.py` / `_manual_live.py` | Live manual exposure/gain/color controls; initial versions had preview/startup issues. |
| `projector_gpio_capture_exposure_diagnostic.py` | Corrected invalid camera exposure maximum; user confirmed controls worked. |
| `projector_gpio_capture_exposure_diagnostic_hflip.py` | Adds left/right flip. |
| `projector_gpio_capture_trigger_preview_fps.py` | Free-running preview before S, trigger-updated still display and GPIO FPS afterward; suspected UI-performance problem. |
| `projector_capture_benchmark.py` | Separate performance tests for metadata, JPEG save, and JPEG plus display. |
| `projector_gpio_capture_trigger_preview_fps_corrected.py` | Attempts to preserve continuous camera-processing widget while main preview updates on trigger; 50 ms default, manual controls. **Not yet confirmed to operate at 6 FPS in the integrated setup.** |
| `projector_sync.py` | First scene-sync analyzer/render script; generated nonchronological matches. |
| `projector_sync_v2.py` | More time-consistent analyzer and renderer; still not proven on larger real recording, with reported major sound misalignment. |

These filenames refer to scripts created or discussed in the chat; this Markdown file is a summary, not a bundle of source files. Retain copies of the actual scripts, CSVs, reference video, and JPEG scans alongside the project.

## 11. Outstanding priorities

**Priority 1 — Fix audio alignment for the existing ~4,000-frame scan.** Analyze the problematic `anchors_v2.csv` and corresponding short reference/restored samples; verify actual matching scenes before retiming or rendering. Fix the mapping and/or audio-generation logic.

**Priority 2 — Recover reliable 6 FPS capture.** The benchmark shows enough throughput, but the integrated application has not reliably achieved it. Instrument the actual GPIO-to-display path and avoid blocking or hiding the Qt camera-processing widget.

**Priority 3 — Validate capture completeness and film safety.** Check trigger logs and sequential image numbering for missing captures. Verify a 50 ms exposure plus rolling-sensor readout fits within the stationary film interval after shutter removal; confirm acceptable LED illumination/film heating and stable mechanics.

**Priority 4 — Final video quality.** Once timing is correct, optionally perform alignment, cropping, color/density correction, cleanup and encoding, while preserving the original scans as archival masters.

---

*This document records decisions, measurements, observations, scripts, unresolved issues and proposed remedies discussed to date. Where a method has only been suggested or syntax-checked, it is not presented as hardware-tested or proven.*


Here is what I put together.  

