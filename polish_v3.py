"""Polish v3: smoother voice + SFX + karaoke captions + better ad copy.

Reuses the existing broll_v2 video. Only regenerates audio + captions.
"""

import os
import sys
import subprocess
from pathlib import Path
import httpx

sys.path.insert(0, str(Path(__file__).parent / "src"))

from dotenv import load_dotenv

try:
    from faster_whisper import WhisperModel
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "faster-whisper"])
    from faster_whisper import WhisperModel

load_dotenv()

OUT = Path("broll_v2_output")
WORK = OUT / "work"
V2_VIDEO = OUT / "final_broll_v2.mp4"
assert V2_VIDEO.exists(), f"missing {V2_VIDEO} - run broll_v2.py first"

# ============ PUNCHIER AD COPY ============
NARRATION = (
    "Remember 2003 Best Buy? That wall of fifty dollar gaming mice? "
    "Yeah, this thirty-five dollar wireless absolutely destroys every one of them. "
    "Better tracking. Half the latency. Half the price. "
    "Link's in the bio."
)

API_KEY = os.environ["ELEVENLABS_API_KEY"].strip()
LIAM = "TX3LPaxmHKxFdv7VOQHJ"


def run_ff(cmd, label):
    r = subprocess.run(
        cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE, text=True, timeout=300,
    )
    if r.returncode != 0:
        raise RuntimeError(f"FFmpeg failed at {label}: {r.stderr[-500:]}")


# ============ PHASE 1: RE-SYNTH VOICE (smoother model + settings) ============
print("=== PHASE 1: Voice (eleven_multilingual_v2, stability 0.5, style 0.3) ===")
r = httpx.post(
    f"https://api.elevenlabs.io/v1/text-to-speech/{LIAM}",
    headers={"xi-api-key": API_KEY, "Content-Type": "application/json", "Accept": "audio/mpeg"},
    params={"output_format": "mp3_44100_128"},
    json={
        "text": NARRATION,
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {
            "stability": 0.5,
            "similarity_boost": 0.8,
            "style": 0.3,
            "use_speaker_boost": True,
        },
    },
    timeout=60,
)
r.raise_for_status()
narration_path = OUT / "narration_v3.mp3"
narration_path.write_bytes(r.content)
print(f"    -> {narration_path} ({len(r.content)} bytes)")


# ============ PHASE 2: GENERATE SFX ============
def gen_sfx(prompt, duration, filename):
    print(f"    SFX: {filename} ({duration}s) - {prompt[:50]}...")
    r = httpx.post(
        "https://api.elevenlabs.io/v1/sound-generation",
        headers={"xi-api-key": API_KEY, "Content-Type": "application/json"},
        json={"text": prompt, "duration_seconds": duration, "prompt_influence": 0.4},
        timeout=180,
    )
    r.raise_for_status()
    path = OUT / filename
    path.write_bytes(r.content)
    return path


print("\n=== PHASE 2: Sound Effects (ElevenLabs sound-generation) ===")
sfx_store  = gen_sfx("quiet early 2000s electronics retail store ambient tone, faint fluorescent light hum, distant background crowd murmur", 8.0, "sfx_store_ambient.mp3")
sfx_whoosh1 = gen_sfx("quick sharp whoosh transition sound, air swipe, cinematic edit whoosh", 1.0, "sfx_whoosh1.mp3")
sfx_gaming = gen_sfx("modern gaming room ambient tone, subtle PC fan whir, quiet mechanical keyboard clicks in distance", 8.0, "sfx_gaming_ambient.mp3")
sfx_whoosh2 = gen_sfx("quick sharp whoosh transition sound, air swipe, cinematic edit whoosh", 1.0, "sfx_whoosh2.mp3")


# ============ PHASE 3: MIX AUDIO ============
print("\n=== PHASE 3: Mix narration + SFX ===")
mixed_audio = OUT / "audio_mixed.m4a"
run_ff([
    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
    "-i", str(narration_path),
    "-i", str(sfx_store),
    "-i", str(sfx_whoosh1),
    "-i", str(sfx_gaming),
    "-i", str(sfx_whoosh2),
    "-filter_complex",
    (
        # Narration (main)
        "[0:a]volume=1.15[voice];"
        # Store ambient — 0-8s, low volume
        "[1:a]volume=0.18[amb1];"
        # Whoosh at ~7.8s (transition into gamer scene)
        "[2:a]adelay=7800|7800,volume=0.55[wh1];"
        # Gaming ambient — starts at 8s
        "[3:a]adelay=8000|8000,volume=0.18[amb2];"
        # Whoosh at ~11.8s (transition into hero shot)
        "[4:a]adelay=11800|11800,volume=0.55[wh2];"
        "[voice][amb1][wh1][amb2][wh2]amix=inputs=5:duration=longest:dropout_transition=0,volume=1.1[mix]"
    ),
    "-map", "[mix]",
    "-c:a", "aac", "-b:a", "192k",
    str(mixed_audio),
], "mix audio")
print(f"    -> {mixed_audio}")


# ============ PHASE 4: RE-MUX VIDEO WITH NEW AUDIO ============
print("\n=== PHASE 4: Strip old audio, mux new mixed audio ===")
video_only = WORK / "video_only.mp4"
run_ff([
    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
    "-i", str(V2_VIDEO),
    "-c:v", "copy", "-an",
    str(video_only),
], "strip audio")

new_muxed = OUT / "final_broll_v3.mp4"
run_ff([
    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
    "-i", str(video_only),
    "-i", str(mixed_audio),
    "-c:v", "copy", "-c:a", "copy",
    "-map", "0:v:0", "-map", "1:a:0",
    "-movflags", "+faststart",
    str(new_muxed),
], "mux new audio")
print(f"    -> {new_muxed}")


# ============ PHASE 5: WHISPER WORD TIMESTAMPS ============
print("\n=== PHASE 5: Whisper word timestamps ===")
model = WhisperModel("base.en", device="cpu", compute_type="int8")
segments, _ = model.transcribe(str(narration_path), word_timestamps=True)
words = []
for seg in segments:
    for w in seg.words:
        t = w.word.strip()
        if t:
            words.append({"start": w.start, "end": w.end, "text": t})
print(f"    {len(words)} words")


# ============ PHASE 6: KARAOKE ASS CAPTIONS ============
print("\n=== PHASE 6: Karaoke ASS captions (yellow-fill active word) ===")
# Group into 2-3 word chunks
groups, cur = [], []
for w in words:
    if not cur:
        cur = [w]; continue
    if len(cur) >= 3 or (w["end"] - cur[0]["start"]) > 1.4:
        groups.append(cur); cur = [w]
    else:
        cur.append(w)
if cur:
    groups.append(cur)


def t_ass(t):
    h = int(t // 3600); m = int((t % 3600) // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def clean(text):
    return text.upper().replace(",", "").replace(".", "").replace("!", "").replace("?", "").replace("'", "").strip()


# ASS colors are BGR + alpha: &H<AA><BB><GG><RR>
# Primary = color AFTER \k fires (yellow highlight)
# Secondary = color BEFORE \k fires (white waiting-state)
header = (
    "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n"
    "[V4+ Styles]\n"
    "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
    "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
    "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
    "Style: Karaoke,Arial Black,100,&H0000FFFF,&H00FFFFFF,&H00000000,&H80000000,"
    "1,0,0,0,100,100,0,0,1,8,3,5,60,60,0,1\n\n"
    "[Events]\n"
    "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
)

dialogue = []
for g in groups:
    start = t_ass(g[0]["start"])
    end = t_ass(g[-1]["end"])
    parts = []
    for w in g:
        dur_cs = max(5, int(round((w["end"] - w["start"]) * 100)))
        parts.append(f"{{\\k{dur_cs}}}{clean(w['text'])}")
    text = " ".join(parts)
    dialogue.append(f"Dialogue: 0,{start},{end},Karaoke,,0,0,0,,{text}\n")

ass_path = OUT / "captions_karaoke.ass"
ass_path.write_text(header + "".join(dialogue), encoding="utf-8")
print(f"    -> {ass_path}")


# ============ PHASE 7: BURN CAPTIONS ============
print("\n=== PHASE 7: Burn karaoke captions ===")
final = OUT / "final_broll_v3_captioned.mp4"
r = subprocess.run(
    ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
     "-i", "final_broll_v3.mp4",
     "-vf", "ass=captions_karaoke.ass",
     "-c:v", "libx264", "-crf", "21", "-preset", "medium",
     "-c:a", "copy",
     "-movflags", "+faststart",
     "final_broll_v3_captioned.mp4"],
    cwd=str(OUT),
    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
    stderr=subprocess.PIPE, text=True, timeout=300,
)
if r.returncode != 0:
    print(f"    caption burn failed: {r.stderr[-500:]}")
else:
    print(f"\nDone. Open: {final}")
