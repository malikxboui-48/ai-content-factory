"""Polish v4: event-driven SFX aligned to visible cuts and actions."""

import os
import sys
import subprocess
from pathlib import Path
import httpx

sys.path.insert(0, str(Path(__file__).parent / "src"))
from dotenv import load_dotenv
load_dotenv()

OUT = Path("broll_v2_output")
WORK = OUT / "work"

NARRATION = OUT / "narration_v3.mp3"
V3_VIDEO = OUT / "final_broll_v3.mp4"
ASS = OUT / "captions_karaoke.ass"
assert NARRATION.exists(), f"missing {NARRATION}"
assert V3_VIDEO.exists(), f"missing {V3_VIDEO}"
assert ASS.exists(), f"missing {ASS}"

API_KEY = os.environ["ELEVENLABS_API_KEY"].strip()

# Exact cut times from broll_v2 target_durations: 4, 4, 4, 4.5
CUT2 = 8.0    # grab -> modern gamer
CUT3 = 12.0   # gamer -> hero

# Event anchor points
DOOR_OPEN     = 0.3    # beat 1: sliding doors open
GRAB_HIT      = 5.5    # beat 2: hand pulls clamshell (1.5s into beat 2)
WHOOSH_PEAK   = CUT2 - 0.3   # 7.7s: peak just before cut to gamer
CLICKS_START  = CUT2 + 0.5   # 8.5s: gamer starts flicking
SWELL_PEAK    = CUT3 - 0.3   # 11.7s: peak just before cut to hero


def gen_sfx(prompt, duration, filename):
    print(f"    SFX: {filename} ({duration}s)")
    r = httpx.post(
        "https://api.elevenlabs.io/v1/sound-generation",
        headers={"xi-api-key": API_KEY, "Content-Type": "application/json"},
        json={"text": prompt, "duration_seconds": duration, "prompt_influence": 0.5},
        timeout=180,
    )
    r.raise_for_status()
    path = OUT / filename
    path.write_bytes(r.content)
    return path


def run_ff(cmd, label):
    r = subprocess.run(
        cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE, text=True, timeout=300,
    )
    if r.returncode != 0:
        raise RuntimeError(f"FFmpeg failed at {label}: {r.stderr[-500:]}")


def ms(s):
    return int(s * 1000)


print("=== Generating event-driven SFX ===")
sfx_door   = gen_sfx("automatic sliding glass doors opening whoosh, retail entrance, quick clean swipe", 2.0, "sfx_v4_door.mp3")
sfx_grab   = gen_sfx("plastic clamshell package pulled off a metal peg hook, quick plastic crinkle with a soft metal ping", 1.5, "sfx_v4_grab.mp3")
sfx_whoosh = gen_sfx("sharp cinematic transition whoosh with light electronic zap, fast air swipe", 1.2, "sfx_v4_whoosh.mp3")
sfx_clicks = gen_sfx("rapid gaming mouse left clicks, fast series of six sharp mechanical clicks", 2.0, "sfx_v4_clicks.mp3")
sfx_swell  = gen_sfx("cinematic bass swell with soft impact hit, premium product reveal sound", 2.0, "sfx_v4_swell.mp3")


print("\n=== Mixing narration + event SFX (normalize=0 for real levels) ===")
mixed = OUT / "audio_mixed_v4.m4a"
run_ff([
    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
    "-i", str(NARRATION),
    "-i", str(sfx_door),
    "-i", str(sfx_grab),
    "-i", str(sfx_whoosh),
    "-i", str(sfx_clicks),
    "-i", str(sfx_swell),
    "-filter_complex",
    (
        f"[0:a]volume=1.0[voice];"
        f"[1:a]adelay={ms(DOOR_OPEN)}|{ms(DOOR_OPEN)},volume=0.65[door];"
        f"[2:a]adelay={ms(GRAB_HIT)}|{ms(GRAB_HIT)},volume=0.80[grab];"
        f"[3:a]adelay={ms(WHOOSH_PEAK)}|{ms(WHOOSH_PEAK)},volume=0.85[wh];"
        f"[4:a]adelay={ms(CLICKS_START)}|{ms(CLICKS_START)},volume=0.55[clk];"
        f"[5:a]adelay={ms(SWELL_PEAK)}|{ms(SWELL_PEAK)},volume=0.75[sw];"
        f"[voice][door][grab][wh][clk][sw]amix=inputs=6:duration=longest:normalize=0[mix]"
    ),
    "-map", "[mix]",
    "-c:a", "aac", "-b:a", "192k",
    str(mixed),
], "mix v4")


print("\n=== Strip old audio + re-mux with v4 track ===")
video_only = WORK / "video_only.mp4"
if not video_only.exists():
    run_ff([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(V3_VIDEO),
        "-c:v", "copy", "-an",
        str(video_only),
    ], "strip audio")

new_muxed = OUT / "final_broll_v4.mp4"
run_ff([
    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
    "-i", str(video_only),
    "-i", str(mixed),
    "-c:v", "copy", "-c:a", "copy",
    "-map", "0:v:0", "-map", "1:a:0",
    "-movflags", "+faststart",
    str(new_muxed),
], "mux v4")


print("\n=== Burn karaoke captions ===")
r = subprocess.run(
    ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
     "-i", "final_broll_v4.mp4",
     "-vf", "ass=captions_karaoke.ass",
     "-c:v", "libx264", "-crf", "21", "-preset", "medium",
     "-c:a", "copy",
     "-movflags", "+faststart",
     "final_broll_v4_captioned.mp4"],
    cwd=str(OUT),
    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
    stderr=subprocess.PIPE, text=True, timeout=300,
)
if r.returncode != 0:
    print(f"caption burn failed: {r.stderr[-500:]}")
else:
    print(f"\nDone. Open: {OUT / 'final_broll_v4_captioned.mp4'}")
