#!/usr/bin/env python3
"""Two-pass film transfer sync: scene-cut anchors -> reviewed CSV -> audio/video.

Install: pip install opencv-python numpy
Requires ffmpeg and ffprobe on PATH.

First:
  python projector_sync.py analyze --frames hires_frames --reference reference.mp4
Review anchors.csv and change use=1/0 (or supply your own reliable matches).
Then:
  python projector_sync.py render --frames hires_frames --reference reference.mp4 --anchors anchors.csv

The high-resolution frame sequence is the master 24 fps timeline. The reference
video's already-synchronized soundtrack is mapped to that timeline. No attempt
is made to reconstruct mixed/blended reference frames.
"""
import argparse
import csv
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

FILM_FPS = 24.0
IMG_EXT = {'.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp'}


def command(args):
    print('>', ' '.join(str(x) for x in args[:8]), '...')
    subprocess.run([str(x) for x in args], check=True)


def probe(path):
    p = subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-show_format',
                        '-of', 'json', str(path)], capture_output=True, text=True, check=True)
    return json.loads(p.stdout)


def frame_number(path):
    """The capture's own frame number, from the filename."""
    m = re.search(r'(\d+)', path.stem)
    if not m:
        raise ValueError('No frame number in filename: ' + path.name)
    return int(m.group(1))


def frame_files(directory):
    """[(path, number)], sorted by number.

    v3: the NUMBER is kept and is what defines a frame's place on the timeline.
    v2 used a frame's position in this list, which silently closed every gap in
    the capture. This sequence is missing 8.7% of its numbers in ~2865 separate
    gaps, so list position and true film time diverged by up to 131 seconds --
    the first anchor was already 0.46 s out. Each JPEG is one film frame
    (see instructions1.txt), so a missing number is a frame that was never
    captured and whose time still elapsed: the gap must be HELD, not closed.
    """
    images = [p for p in Path(directory).iterdir() if p.suffix.lower() in IMG_EXT]
    if not images:
        raise ValueError('No image files in ' + str(directory))
    pairs = sorted(((p, frame_number(p)) for p in images), key=lambda x: x[1])
    first, last = pairs[0][1], pairs[-1][1]
    span = last - first + 1
    if span != len(pairs):
        print(f'  NOTE: {len(pairs)} files numbered {first}..{last} '
              f'({span} slots) -- {span-len(pairs)} frames were never captured.')
        print(f'  Those gaps are held, so the timeline is {span/FILM_FPS:.3f}s, '
              f'not {len(pairs)/FILM_FPS:.3f}s.')
    return pairs


def film_time(number, first_number, fps):
    """Where a frame sits on the master timeline. The ONLY such conversion."""
    return (number - first_number) / fps


def normalized_gray(image):
    gray = cv2.cvtColor(cv2.resize(image, (256, 144), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    return cv2.GaussianBlur(gray, (5, 5), 0)


def cut_score(prev, cur):
    # Average absolute image change after reducing resolution. Camera motion can
    # also score highly; all proposed cuts are verified/reviewed subsequently.
    return float(np.mean(cv2.absdiff(prev, cur)))


def select_cuts(scores, fps, absolute=13.0, ratio=2.1, min_gap=.7):
    if not scores:
        return []
    s = np.asarray(scores)
    result = []
    spacing = max(1, round(min_gap * fps))
    local_window = max(10, int(round(fps * 2)))
    for i in range(len(s)):
        if s[i] < absolute:
            continue
        lo, hi = max(0, i-local_window), min(len(s), i+local_window+1)
        local_baseline = float(np.median(s[lo:hi]))
        if s[i] < max(absolute, local_baseline * ratio):
            continue
        l, r = max(0, i-spacing//2), min(len(s), i+spacing//2+1)
        if s[i] < np.max(s[l:r]):
            continue
        frame_index = i + 1 # score[i] compares frame i to i+1
        if result and frame_index - result[-1][0] < spacing:
            if s[i] > result[-1][1]:
                result[-1] = (frame_index, float(s[i]))
        else:
            result.append((frame_index, float(s[i])))
    return result


def load_image(path):
    image = cv2.imread(str(path))
    if image is None:
        raise ValueError('Cannot read image: ' + str(path))
    return image


def read_reference(path):
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError('Cannot read reference video')
    fps = cap.get(cv2.CAP_PROP_FPS)
    count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if not fps or fps <= 0 or count <= 0:
        raise ValueError('Reference video has invalid FPS or frame count')
    return cap, fps, count


def image_descriptor(img):
    # Low-frequency luminance perceptual hash + grayscale histogram.
    gray = cv2.cvtColor(cv2.resize(img, (64, 64)), cv2.COLOR_BGR2GRAY)
    dct = cv2.dct(np.float32(gray))[:8, :8]
    bits = (dct > np.median(dct[1:, :])).flatten()
    hist = cv2.calcHist([gray], [0], None, [32], [0, 256]).flatten()
    hist = hist / max(1.0, hist.sum())
    return bits, hist


def feature_distance(a, b):
    # zero is best, one roughly poor; compare both sides of scene transition
    hash_dist = np.mean(a[0] != b[0])
    hist_dist = .5 * np.sum(np.abs(a[1] - b[1]))
    return float(.7 * hash_dist + .3 * hist_dist)


def analyze(args):
    files = frame_files(args.frames)
    first_num = files[0][1]
    print(f'Analyzing {len(files)} triggered frames at {args.fps:g} fps...')
    scores = []
    last = None
    for n, (path, _num) in enumerate(files):
        small = normalized_gray(load_image(path))
        if last is not None:
            scores.append(cut_score(last, small))
        last = small
        if n and n % 1000 == 0:
            print(f'  scanned {n}/{len(files)} high-resolution images')
    hc = select_cuts(scores, args.fps, args.min_change, args.adaptive_factor)
    print(f'High-resolution candidate scene cuts: {len(hc)}')

    cap, rfps, total = read_reference(args.reference)
    print(f'Reference: {rfps:.6f} reported fps, {total} video frames')
    rscore = []
    last = None
    idx = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        small = normalized_gray(frame)
        if last is not None:
            rscore.append(cut_score(last, small))
        last = small
        idx += 1
        if idx % 3000 == 0:
            print(f'  scanned {idx}/{total} reference frames')
    cap.release()
    rc = select_cuts(rscore, rfps, args.min_change, args.adaptive_factor)
    print(f'Reference candidate scene cuts: {len(rc)}')
    if not hc or not rc:
        raise ValueError('No usable scene cuts found; try lower --min-change or add manual anchors.')

    def hd_sides(k):
        n = len(files)
        return (image_descriptor(load_image(files[max(0, k-4)][0])),
                image_descriptor(load_image(files[min(n-1, k+4)][0])))

    cap, _, _ = read_reference(args.reference)
    def ref_sides(k):
        # Sample well before and after cut; do not rely on the blended cut frame.
        offset = max(2, round(.22 * rfps))
        out = []
        for frame_num in [max(0, k-offset), min(total-1, k+offset)]:
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_num)
            ok, frame = cap.read()
            if not ok:
                return None
            out.append(image_descriptor(frame))
        return tuple(out)

    hfeat = [hd_sides(k) for k, _ in hc]
    rfeat = [ref_sides(k) for k, _ in rc]
    cap.release()
    # Match scene changes by a SINGLE coherent timeline, not independent
    # nearest-looking scenes from arbitrary places in the reference movie.
    # ref_time ~= start_offset + rate * hi_time, where rate is close to 1.
    hd_times = np.array([film_time(files[min(k+1, len(files)-1)][1], first_num, args.fps)
                         for k, strength in hc], dtype=float)
    ref_times = np.array([k / rfps for k, strength in rc], dtype=float)
    hd_strengths = np.array([v for k, v in hc], dtype=float)
    ref_strengths = np.array([v for k, v in rc], dtype=float)

    def pair_events(offset, rate):
        possible = []
        for i, t in enumerate(hd_times):
            expected = offset + rate * t
            low = int(np.searchsorted(ref_times, expected - args.time_tolerance))
            high = int(np.searchsorted(ref_times, expected + args.time_tolerance, side='right'))
            for j in range(low, high):
                deviation = abs(ref_times[j] - expected)
                # descriptor is only a secondary tie-breaker; never match
                # solely because two unrelated scenes look alike.
                hb, ha = hfeat[i]
                rb, ra = rfeat[j] if rfeat[j] is not None else (None, None)
                if rb is None:
                    continue
                distance = (feature_distance(hb, rb) + feature_distance(ha, ra)) / 2
                possible.append((deviation / args.time_tolerance + 0.30 * distance, i, j, distance, deviation))
        # Build one-to-one matches in chronological order.
        possible.sort()
        claimed_i, claimed_j = set(), set()
        pairs = []
        for _, i, j, distance, deviation in possible:
            if i not in claimed_i and j not in claimed_j:
                claimed_i.add(i)
                claimed_j.add(j)
                pairs.append((i, j, distance, deviation))
        pairs.sort(key=lambda x: x[0])
        # Retain only increasing reference indices: never allow timeline reversal.
        increasing = []
        last_ref_index = -1
        for item in pairs:
            if item[1] > last_ref_index:
                increasing.append(item)
                last_ref_index = item[1]
        return increasing

    def score_offset(offset, rate):
        # Efficient, shape-only score for candidate generation.
        predicted = offset + rate * hd_times
        j = np.searchsorted(ref_times, predicted)
        left = np.clip(j - 1, 0, len(ref_times) - 1)
        right = np.clip(j, 0, len(ref_times) - 1)
        deviation = np.minimum(abs(ref_times[left] - predicted), abs(ref_times[right] - predicted))
        matched = deviation < args.time_tolerance
        return float(np.sum(np.maximum(0, 1 - deviation[matched] / args.time_tolerance)))

    if args.ref_start is not None:
        offset, rate = args.ref_start, 1.0
        print(f'Using approximate manual reference start: {offset:.3f} s')
        # Automatically compensate for modest relative speed differences.
        best = (-1., offset, rate)
        for r in np.linspace(0.985, 1.015, 31):
            for shift in np.linspace(-args.search_window, args.search_window, 81):
                candidate = offset + shift
                merit = score_offset(candidate, r)
                if merit > best[0]:
                    best = (merit, candidate, r)
        _, offset, rate = best
    else:
        # Each pair of cuts votes for a possible reference starting offset.
        # Favor offsets that explain many sequential changes, not a single cut.
        best = (-1., 0., 1.)
        for r in np.linspace(0.985, 1.015, 16):
            guesses = (ref_times[:, None] - r * hd_times[None, :]).ravel()
            guesses = guesses[(guesses >= -args.time_tolerance) &
                              (guesses <= total / rfps)]
            if not len(guesses):
                continue
            # Quantize hypotheses to limit redundant evaluation.
            candidate_offsets = np.unique(np.round(guesses * 4) / 4)
            for candidate in candidate_offsets:
                merit = score_offset(candidate, r)
                if merit > best[0]:
                    best = (merit, float(candidate), float(r))
        _, offset, rate = best

    pairs = pair_events(offset, rate)
    # Fit a coherent linear map to matched cut times; reject outliers and
    # rematch within the resulting time map (only when enough evidence exists).
    if len(pairs) >= 3:
        x = np.array([hd_times[i] for i, j, d, e in pairs]); y = np.array([ref_times[j] for i, j, d, e in pairs])
        fit_rate, fit_offset = np.polyfit(x, y, 1)
        if 0.97 <= fit_rate <= 1.03 and abs(fit_offset - offset) < args.time_tolerance * 2:
            offset, rate = float(fit_offset), float(fit_rate)
            pairs = pair_events(offset, rate)

    print(f'Estimated reference start: {offset:.3f} s, relative rate: {rate:.6f}')
    print(f'Temporally consistent candidate cuts: {len(pairs)}')

    # Do NOT automatically approve uncertain matches. Distances in the user's
    # previous CSV were all 0.33-0.42, well above the original 0.23 threshold.
    # A good timeline fit can still be spurious when scenes recur.
    pair_by_i = {i: (j, distance, deviation) for i, j, distance, deviation in pairs}
    output = []
    for i, (hk, _) in enumerate(hc):
        if i in pair_by_i:
            j, dist, deviation = pair_by_i[i]
            rk, _ = rc[j]
            reference_time = rk / rfps
            note = f'time residual {deviation:.3f}s; CHECK VISUALLY'
        else:
            dist = None
            reference_time = offset + rate * film_time(
                files[min(hk+1, len(files)-1)][1], first_num, args.fps)
            note = 'estimated position only; NO verified matching cut'
        hi_num = files[min(hk+1, len(files)-1)][1]
        output.append({'use': 0,
                       'hi_file': hi_num,
                       'hi_frame': hk + 1,
                       'hi_time': f'{film_time(hi_num, first_num, args.fps):.6f}',
                       'ref_time': f'{reference_time:.6f}',
                       'distance': '' if dist is None else f'{dist:.4f}',
                       'note': note})
    if len(pairs) < 3:
        print('WARNING: fewer than 3 matching cuts. Locate the start manually and')
        print('rerun with --ref-start SECONDS; do not approve these guesses.')
    print('All rows use=0 intentionally. Inspect matching scenes and set use=1')
    print('only for at least two reliable anchors before rendering.')
    with open(args.anchors, 'w', newline='', encoding='utf-8') as fh:
        writer = csv.DictWriter(fh, fieldnames=['use','hi_file','hi_frame','hi_time',
                                               'ref_time','distance','note'])
        writer.writeheader()
        writer.writerows(output)
    accepted = sum(x['use'] for x in output)
    print(f'Wrote {args.anchors}: {accepted} tentative matches out of {len(output)} proposals.')
    print('IMPORTANT: visually inspect/correct anchors.csv before rendering.')
    print('You may add your own rows with use=1, hi_time, ref_time.')


def approved_anchors(path):
    rows = []
    with open(path, newline='', encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            if row.get('use', '0').strip().lower() not in ('1','yes','true'):
                continue
            rows.append((float(row['hi_time']), float(row['ref_time'])))
    rows.sort()
    if len(rows) < 2:
        raise ValueError('Need at least two approved anchor rows in CSV (use=1).')
    if any(b[0] <= a[0] or b[1] <= a[1] for a, b in zip(rows, rows[1:])):
        raise ValueError('Approved anchor times must strictly increase in both recordings.')
    return rows


def map_ref(t, anchors):
    # Piecewise-linear interpolation/extrapolation of REF time for high-res t.
    if t <= anchors[0][0]:
        a, b = anchors[0], anchors[1]
    elif t >= anchors[-1][0]:
        a, b = anchors[-2], anchors[-1]
    else:
        i = np.searchsorted([x[0] for x in anchors], t)
        a, b = anchors[i-1], anchors[i]
    return a[1] + (t-a[0])*(b[1]-a[1])/(b[0]-a[0])


def ffconcat_quote(s):
    return "'" + str(s).replace("'", "'\\''") + "'"


def make_video(files, output, fps, crf):
    """files is [(path, number)]. A frame is HELD until the next present one.

    v2 gave every file exactly 1/fps and so deleted the duration of every
    uncaptured frame, shortening this transfer by 131 s and -- far worse --
    doing it unevenly, which no offset or global rate can correct afterwards.
    Here a frame missing k successors is held for (k+1)/fps, which both keeps
    the timeline uniform and shows the dropout as a brief freeze.
    """
    listfile = output.parent / 'frames_ffconcat.txt'
    first_num, last_num = files[0][1], files[-1][1]
    total_slots = last_num - first_num + 1
    with open(listfile, 'w', encoding='utf-8') as f:
        f.write('ffconcat version 1.0\n')
        for idx, (p, num) in enumerate(files):
            nxt = files[idx+1][1] if idx+1 < len(files) else num + 1
            held = max(1, nxt - num)
            f.write('file ' + ffconcat_quote(p.resolve().as_posix()) + '\n')
            f.write(f'duration {held/fps:.12f}\n')
        f.write('file ' + ffconcat_quote(files[-1][0].resolve().as_posix()) + '\n')
    command(['ffmpeg','-hide_banner','-y','-safe','0','-f','concat','-i',listfile,
             '-vsync','cfr','-vf',f'fps={fps},format=yuv420p',
             '-frames:v',str(total_slots),'-c:v','libx264','-crf',str(crf),
             '-preset','medium','-an',output])


def render(args):
    files = frame_files(args.frames)
    anchors = approved_anchors(args.anchors)
    first_num, last_num = files[0][1], files[-1][1]
    total_slots = last_num - first_num + 1
    duration = total_slots/args.fps
    if len(anchors) < 3:
        print('Warning: only 2 anchors; correction is globally linear.')
    print(f'Film timeline: frames {first_num}..{last_num} = {total_slots} slots '
          f'/ {args.fps} = {duration:.3f} sec  ({len(files)} captured, '
          f'{total_slots-len(files)} held)')
    knots = sorted(set([0.0, duration] + [x[0] for x in anchors if 0 < x[0] < duration]))
    ref = probe(args.reference)
    if not any(s['codec_type']=='audio' for s in ref['streams']):
        raise ValueError('Reference recording has no audio stream')
    ref_duration = float(ref['format']['duration'])
    output = Path(args.output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.parent / ('_sync_' + output.stem)
    temp.mkdir(exist_ok=True)

    # Audio is retimed in segments. Segment n is taken from matching reference
    # times and stretched/compressed to exactly the master segment's duration.
    # Out-of-range portions at the beginning/end are padded with silence.
    segments = []
    for j,(a,b) in enumerate(zip(knots,knots[1:])):
        ra,rb = map_ref(a,anchors), map_ref(b,anchors)
        if rb <= ra:
            raise ValueError('Time map must be strictly increasing')
        seglen = b-a
        factor = (rb-ra)/seglen
        if not .5 <= factor <= 2:
            raise ValueError(f'Unreasonable audio tempo {factor:.3f} in segment {j}; check anchors')
        # Clip reference boundaries. Silence covers portions outside its range.
        lo, hi = max(0.0,ra), min(ref_duration,rb)
        leading = max(0.0, (min(0.0,rb)-ra)/factor) if ra < 0 else 0
        trailing = max(0.0, (rb-max(ref_duration,ra))/factor) if rb > ref_duration else 0
        segment = temp / f'audio_{j:04d}.wav'
        if hi <= lo:
            command(['ffmpeg','-hide_banner','-y','-f','lavfi','-i',
                     'anullsrc=channel_layout=stereo:sample_rate=48000',
                     '-t',f'{seglen:.8f}','-c:a','pcm_s16le',segment])
        else:
            # Fixed-size output via apad + atrim prevents accumulated sample drift.
            filt = (f'atrim=start={lo:.8f}:end={hi:.8f},asetpts=PTS-STARTPTS,'
                    f'atempo={factor:.9f},aresample=48000')
            if leading > 1e-5:
                filt += f',adelay={round(leading*48000)}S:all=1'
            filt += f',apad,atrim=duration={seglen:.8f},asetpts=PTS-STARTPTS'
            command(['ffmpeg','-hide_banner','-y','-i',args.reference,
                     '-vn','-af',filt,'-ar','48000','-ac','2','-c:a','pcm_s16le',segment])
        segments.append(segment)
    wav_list = temp / 'audio_parts.txt'
    with open(wav_list,'w',encoding='utf-8') as f:
        for p in segments:
            f.write('file '+ffconcat_quote(p.resolve().as_posix())+'\n')
    wav = temp / 'retimed_audio.wav'
    command(['ffmpeg','-hide_banner','-y','-safe','0','-f','concat','-i',wav_list,
             '-c:a','pcm_s16le',wav])
    video = temp / 'hires_video.mp4'
    make_video(files, video, args.fps, args.crf)
    command(['ffmpeg','-hide_banner','-y','-i',video,'-i',wav,
             '-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','192k',
             '-t',f'{duration:.8f}','-movflags','+faststart',output])
    print('Finished:', output)
    print('Review synchronization around EVERY scene anchor, particularly near audio segment joins.')


def main():
    parser = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='mode',required=True)
    for mode in ('analyze','render'):
        p = sub.add_parser(mode)
        p.add_argument('--frames',default='hires_frames',help='Directory of numbered triggered images')
        p.add_argument('--reference',default='reference.mp4',help='Normal-speed video with synced audio')
        p.add_argument('--anchors',default='anchors.csv',help='Editable scene anchors CSV')
        p.add_argument('--fps',type=float,default=24.0,help='Original film frame rate (default 24)')
        if mode=='analyze':
            p.add_argument('--ref-start',type=float,default=None,help='Approximate reference video time (seconds) of first HD image')
            p.add_argument('--search-window',type=float,default=8.0,help='If --ref-start is given, search this many seconds around it')
            p.add_argument('--time-tolerance',type=float,default=0.45,help='Max difference between corresponding cut times (seconds)')
            p.add_argument('--min-change',type=float,default=13.0,help='Cut detector threshold; lower for more candidates')
            p.add_argument('--adaptive-factor',type=float,default=2.1,help='Local contrast threshold')
            p.add_argument('--max-distance',type=float,default=.23,help='Feature distance below which to propose use=1')
        else:
            p.add_argument('--output',default='restored.mp4')
            p.add_argument('--crf',type=int,default=18,help='H264 quality (lower=better; default 18)')
    args = parser.parse_args()
    if args.fps <= 0:
        parser.error('--fps must be positive')
    try:
        if args.mode=='analyze': analyze(args)
        else: render(args)
    except (ValueError,subprocess.CalledProcessError,FileNotFoundError) as exc:
        print('ERROR:',exc,file=sys.stderr)
        sys.exit(1)

if __name__=='__main__': main()
