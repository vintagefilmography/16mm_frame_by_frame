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
slightly shifted from the original object. This is caused by misaligned frames between the projector and the camera since there is no indication when the frame starts and in some case the camera will grab both frames.  
This is OK for stationary objects but it is an issue for moving scenes.  
There are several scanners that resolved this issue by using camera triggering.  
Either mechanical or optical trigger is used at the start of the frame and tells the  
camera when to take the picture. This way, the camera never grabs two frames at once.  
These scanners generally set the camera in video mode and do not take individual 
frame pictures, but instead they grab the frames from the video stream which results in  
some MPRG compression is the resulting video. Once the images are combined into a video  
another layer of video compression is added on top of the MPEG compression which degrades the  
overall quality of the resulting video.  
The method proposed here sets the rolling shutter camera into picture mode so that   
the compression will be either high quality JPEG or even RAW resulting is better video quality.  
Here are a existing solutions:  
https://github.com/vintagefilmography/trv16_frame_by_frame    
https://www.youtube.com/watch?v=I1iiv6xR5Xc&t=816s  
https://venturaimages.com/products/  
The TRV16 frame by frame is a pretty simple solution but it has a limited resolution at around 800x600 pixels maximum.  
The camera frame rate is set at 48 FPS creating two separate 24 FPS videos. One of the videos is then picked as the output and is ghosting free.  
The Moviestuff products are no longer available and although some used units may still be available  
they are of questionable quality and there is no support at all.  
The Venturaimages products are very good quality but very expensive. 
So, one possible good solution is to do your own high quality scanner.  You can save quite a bit of money this way  
and the results are excellent and the cost is pretty reasonable.  
## 1. Objective and overall workflow
The goal is to digitize motion-picture film as a high-resolution, frame-by-frame image sequence and combine it with sound recorded during a separate normal-speed projection pass.

- **High-resolution pass:** Run modified CL16 projector slowly (target **6 film frames per second**). Use an optical cam trigger to capture one clean image for each stationary film frame with a Raspberry Pi HQ Camera.
- **Reference pass:** Run TRV16 projector and capture a lower-resolution video **with its already-synchronized soundtrack**. This camera is not frame synchronized to the film mechanism; its reference frames may occasionally include mixed/overlaid film frames with ghosting.
- **Computer reconstruction:** Combine the two videos and create a high resolution video without ghosting with the audio from the lo rez video.

## 2. Scanners used
Two projectors are needed. For the first low resolution pass with audio an Elmo TRV16 can be used or any other 16mm   
scanner with audio capability.  
For the high resolution frame-by-frame pass this project uses an Elmo CL16 scanner with teh following modifications:   

- Removed 3 blade shutter wheel.
- Use the following LED light https://www.amazon.com/dp/B07YSF3X8K
- Custom mounting for teh=he light
- HQ RPI camera https://www.amazon.com/dp/B0D3WYQF2Q rolling shutter camera used in picture mode
- RPI 4
- SD card https://www.amazon.com/dp/B09X7DMBVF
- Custom trigger board that gets wired into the RPI
- Custom motor and controller
<img width="688" height="437" alt="motor_wiring" src="https://github.com/user-attachments/assets/1b8d701e-2c1a-417c-9dfd-1db6f46d10b6" />
- Custom motor mount


## 4. Raspberry Pi camera, optical input, and wiring

**Hardware:** Raspberry Pi 4; Raspberry Pi HQ Camera using Sony **IMX477**; optical interrupter board associated with the projector cam; microSD local storage; live HDMI/Qt camera preview.

### Trigger wiring (3.3 V only)

| Trigger-board pin | Raspberry Pi | Purpose |
|---|---|---|
| J9 — VCC | Physical pin 1, **3.3 V** | Sensor supply |
| J10 — GND | Physical pin 6, GND | Shared ground |
| J4 — output | Physical pin 15, **BCM GPIO22** | Frame trigger |

GPIO22 used for trigger input.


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

