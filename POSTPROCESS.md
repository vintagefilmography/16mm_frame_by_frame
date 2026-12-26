# 16 mm telecine post-processing

How to turn a folder of high-resolution frame scans plus a separate low-resolution
sound scan into one high-resolution video with synchronized audio.

Working directory: `/home/stan/telecine/cl16_fbf/`

---

## 1. What the process actually does

You have two independent scans of the same film:

| | What it is | What it is good for |
|---|---|---|
| `frames/` | One JPEG per film frame, 1920x1080, captured one at a time on the RPi | The picture. This is the **master timeline**. |
| `reference.mp4` | A normal-speed scan of the same film, lower quality, **with sound** | The soundtrack only. Its picture is discarded. |

The script builds a video from `frames/` at 24 fps, works out the mathematical
relationship between the two scans' clocks, pulls the audio out of
`reference.mp4`, stretches it onto the frame timeline, and muxes the two together.

**Use `projector_sync_v3.py`.** Versions 1 and 2 are kept only for history; see
[section 7](#7-why-v3-and-not-v2) for what they get wrong. They are not
interchangeable — anchors written for one are wrong in the other.

---

## 2. Prerequisites

```bash
ffmpeg -version      # must be on PATH
ffprobe -version     # must be on PATH
python3 -c "import cv2, numpy; print(cv2.__version__, numpy.__version__)"
```

Expected on this machine: `4.8.0 1.26.4`.

> Run plain `python3`, **not** `python3 -I`. Isolated mode skips the user
> site-packages and falls back to the system NumPy 2.x, which this build of
> `cv2` will not load.

`analyze` needs `cv2`. `render` only needs ffmpeg, NumPy and the CSV.

Also check free disk before rendering — the intermediates are large:

```bash
df -h /home/stan
```

A 36,000-frame job writes roughly **4 GB** of output plus **4.3 GB** of
intermediates in `_sync_<output-name>/`.

---

## 3. The short version

If you already know two frame correspondences between the two scans:

```bash
cd /home/stan/telecine/cl16_fbf

# 1. Write the anchors by hand (see section 4)
# 2. Render
python3 projector_sync_v3.py render \
    --frames frames \
    --reference reference.mp4 \
    --anchors anchors_v3.csv \
    --output restored_v3.mp4
```

Takes about an hour for a 25-minute film. Most of that is the H.264 encode.

Always pass `--frames` and `--anchors` explicitly. Their defaults are
`hires_frames` and `anchors.csv`, which are **not** the names used here.

---

## 4. Anchors: the only part that needs a human

An anchor is one sentence: *"this picture frame is the same moment of film as
that reference frame."* Two anchors are enough, because a projector and a
scanner both run at a constant rate — the relationship is a straight line.

### Finding them

Pick a moment you can identify unambiguously in both scans. The first frame of
real picture after the leader is ideal; a hard cut to a distinctive shot works too.

```bash
# Look at a candidate picture frame
xdg-open frames/frame_0066.jpg

# Pull the matching reference frame out as a still (frame N is at N/24 seconds)
ffmpeg -ss $(python3 -c "print(221/24)") -i reference.mp4 -frames:v 1 /tmp/ref221.png
xdg-open /tmp/ref221.png
```

Do this at the **start** and again near the **end**. The further apart the two
anchors are, the more accurately they pin down the rate.

### Writing them

Two conversions, and that is the whole format:

```
hi_time  = (frame_number - first_frame_number) / 24
ref_time = reference_frame_number / 24
```

`first_frame_number` is the lowest number in `frames/`. For this film it is 1,
so `hi_time = (N - 1) / 24`.

A minimal valid file is three columns:

```csv
use,hi_time,ref_time
1,2.708333,9.208333
1,1460.416667,1467.416667
```

`render` reads **only** those three. The `hi_file`, `hi_frame`, `distance` and
`note` columns that `analyze` writes are there so a human can tell which file a
row refers to; the renderer ignores them entirely. Keep the `note` column anyway
— six months from now you will want to know where a number came from.

Requirements enforced by `approved_anchors()`:

- at least **two** rows with `use=1` (`yes` and `true` also count)
- times must **strictly increase** in both columns
- implied tempo per segment must stay within **0.5x to 2.0x**, or the render
  aborts with `Unreasonable audio tempo`

### Do you need the `analyze` step?

**No, not if you have the anchors.** `render` never calls `analyze`; it reads
only the CSV. `analyze` exists to *propose* anchors by matching scene cuts when
you have no idea where the two scans line up, and it is experimental — it writes
`use=0` on every row it emits, with a note like `CHECK VISUALLY` or
`NO verified matching cut`. **Nothing is approved until you set `use=1` yourself.**

Two hand-verified anchors beat two hundred machine-guessed ones. Run `analyze`
only if you are lost, and then treat its output as a list of places to look, not
as answers.

```bash
# only if you need candidates
python3 projector_sync_v3.py analyze \
    --frames frames --reference reference.mp4 \
    --anchors candidates.csv --ref-start 10
```

If you open the CSV in LibreOffice, **save it back as CSV**, and check the `use`
column afterwards. A spreadsheet round-trip on the earlier `anchors.csv` is how
all 452 rows ended up approved when the script had written `use=0` on every one
of them.

---

## 5. Verifying the result

```bash
ffprobe -v error -show_entries stream=codec_type,duration,nb_frames \
    -of default=noprint_wrappers=1 restored_v3.mp4
```

Then check these, in order:

1. **Frame count** equals `last_frame_number - first_frame_number + 1`, not the
   number of files on disk. Gaps are held, not dropped.
2. **Audio duration matches video duration.** If audio is shorter, a segment
   silently failed.
3. **Watch at each anchor.** Sync should be perfect there by construction — if it
   is not, an anchor is simply wrong.
4. **Watch halfway between the anchors.** This is the real test. The anchors
   force agreement at the ends; only the middle shows whether the rate is right.
5. **Listen at the segment joins** (every anchor time) for a click or a pitch step.

Do **not** compare the two files' total durations as a sanity check. They are
separate scans of different lengths — `reference.mp4` here is 1485.1 s while the
frame timeline is 1515.0 s. That difference is expected and tells you nothing.

---

## 6. This film, as a worked example

| Quantity | Value |
|---|---|
| Files in `frames/` | 33,213 |
| Numbered | 1 to 36,359 |
| Never captured | 3,146 frames (8.7%) in 2,865 gaps, longest 4 frames |
| Frame timeline | 36,359 slots / 24 = **1514.958 s** |
| `reference.mp4` | 1920x1080, 24 fps, 35,643 frames, 1485.125 s |
| Anchor A | `frame_0066.jpg` = reference frame 221 (first real picture) |
| Anchor B | `frame_35051.jpg` = reference frame 35218 |
| Derived rate | **1.000343** (+0.034% over 24.3 minutes) |
| Derived offset | **6.499 s** (156 frames) |

Over 34,985 frames the two scans disagree by 12 frames total. That is a very
good transfer; the rate correction is almost nothing.

The finished `restored_v3.mp4` is 1514.958 s / 36,359 frames with matching audio.

**Known cosmetic issue:** the last **36.8 s** (from film time 1478.1 s) are
silent, because the frame scan runs past the end of the reference scan and there
is no audio to map. Not a bug — there is simply no sound there to use. Fix it by
rescanning with more tail, or trim the frames.

---

## 7. Why v3 and not v2

Three faults stacked on top of each other, which is why the audio in
`restored_test.mp4` was "completely off":

**1. Frame times came from list position, not frame number.** v2 gave every file
exactly 1/24 s, so each of the 3,146 uncaptured frames deleted 1/24 s from the
timeline — 131 s lost, and lost *unevenly*, because the gaps are scattered. No
offset and no global rate can correct that afterwards. v3 holds a frame until
the next captured one, so a dropout becomes a brief freeze and the clock stays
true. This alone put `frame_35051.jpg` at 1334 s in v2 instead of 1460 s — a
126-second error.

**2. The automatic anchor search locked onto the wrong line.** Because the
timeline was already non-uniform, `analyze`'s global offset/rate search settled
on rate 0.991 and placed the start of the film at reference time ~92 s, when the
picture actually starts at ~9.2 s. That is 83 s out. It then manufactured 325
interpolated rows sitting exactly on that wrong line, residual 0.000 — which
looks like a flawless fit and is entirely fictitious.

**3. Every row was approved.** All 452 rows had `use=1` despite the script
writing `use=0`, giving per-segment tempo factors from 0.500 to 1.525.

The underlying lesson: **a tight fit to interpolated data proves nothing.** The
0.000 residual was the most convincing number in the whole file and it was
meaningless. Two frames checked by eye settled it.

For the record, the retiming engine itself was never at fault — measured at eight
points across the render, audio error was +0.001 s mean, 0.013 s spread. It
faithfully executed a bad map.

---

## 8. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `Need at least two approved anchor rows` | No row has `use=1` | Set `use=1` on your verified rows |
| `Approved anchor times must strictly increase` | Rows out of order, or a duplicate time | Sort by `hi_time`; remove duplicates |
| `Unreasonable audio tempo N in segment j` | Two anchors imply >2x or <0.5x stretch | One of them is wrong — recheck both frames by eye |
| `Reference recording has no audio stream` | Wrong file passed to `--reference` | Point it at the scan that has sound |
| `No frame number in filename` | A file in `frames/` has no digits in its name | Remove non-frame files from the directory |
| Audio starts right at 00:00 and is wrong throughout | Using v2, or v2-era anchors in v3 | Use `projector_sync_v3.py` with `anchors_v3.csv` |
| Sync good at both ends, drifts in the middle | Relationship is not linear there | Add a third hand-verified anchor at the worst point |
| `numpy.core.multiarray failed to import` | Ran under `python3 -I` | Drop `-I` |
| Output shorter than expected | v2 frame handling, or ffmpeg errored mid-run | Check the `>` command echoes in the console output |

The `_sync_<output-name>/` directory keeps every intermediate — per-segment WAVs,
the concat list, the silent video. **Keep it until you have checked the result.**
`audio_0000.wav` being the right length is a quick confirmation that segment 0
mapped correctly.

---

## 9. Still open

- Capture rate is ~1 fps because the shutter was removed; the JPEG writer
  benchmarked above 6 fps, so the bottleneck is software, not optics.
- 8.7% of frames were never captured. Worth chasing before the next reel.
- The frame scan extends ~37 s past the end of the sound scan.
- `analyze`'s cut matcher remains experimental and should not be trusted
  unreviewed.
