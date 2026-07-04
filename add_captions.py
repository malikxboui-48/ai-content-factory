"""Add TikTok-style burned-in captions to final_broll.mp4.

Uses faster-whisper for word-level timestamps, then writes an ASS subtitle
file and burns it via FFmpeg's ass filter. First run downloads ~140MB model.
"""

import subprocess
import sys
from pathlib import Path

try:
    from faster_whisper import WhisperModel
except ImportError:
    print("Installing faster-whisper (one-time)...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "faster-whisper"])
    from faster_whisper import WhisperModel

OUT = Path("broll_smoke_output")
NARRATION = OUT / "narration.mp3"
VIDEO = OUT / "final_broll.mp4"
assert NARRATION.exists(), f"missing {NARRATION}"
assert VIDEO.exists(), f"missing {VIDEO}"

print(">>> Loading Whisper base.en")
model = WhisperModel("base.en", device="cpu", compute_type="int8")

print(">>> Transcribing narration with word timestamps")
segments, _ = model.transcribe(str(NARRATION), word_timestamps=True)
words = []
for seg in segments:
    for w in seg.words:
        t = w.word.strip()
        if t:
            words.append({"start": w.start, "end": w.end, "text": t})
print(f"    {len(words)} words")


def group_words(words, max_n=3, max_dur=1.4):
    """2-3 words per caption chunk, max 1.4s on screen."""
    out, cur = [], []
    for w in words:
        if not cur:
            cur = [w]
            continue
        if len(cur) >= max_n or (w["end"] - cur[0]["start"]) > max_dur:
            out.append(cur)
            cur = [w]
        else:
            cur.append(w)
    if cur:
        out.append(cur)
    return out


def t_ass(t):
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


groups = group_words(words)
print(f"    {len(groups)} caption chunks")

# ASS style: Arial Black, 100pt, white, thick black outline, center-aligned (alignment 5)
header = (
    "[Script Info]\n"
    "ScriptType: v4.00+\n"
    "PlayResX: 1080\n"
    "PlayResY: 1920\n"
    "\n"
    "[V4+ Styles]\n"
    "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
    "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
    "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
    "Style: Caption,Arial Black,100,&H00FFFFFF,&H00FFFF00,&H00000000,&H80000000,"
    "1,0,0,0,100,100,0,0,1,8,2,5,60,60,0,1\n"
    "\n"
    "[Events]\n"
    "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
)

dialogue = []
for g in groups:
    start = t_ass(g[0]["start"])
    end = t_ass(g[-1]["end"])
    text = " ".join(w["text"] for w in g).upper()
    text = text.replace(",", "").replace(".", "").replace("!", "").replace("?", "")
    dialogue.append(f"Dialogue: 0,{start},{end},Caption,,0,0,0,,{text}\n")

ass_path = OUT / "captions.ass"
ass_path.write_text(header + "".join(dialogue), encoding="utf-8")
print(f">>> Wrote {ass_path}")

print(">>> Burning captions into video (libass)")
result = subprocess.run(
    [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", "final_broll.mp4",
        "-vf", "ass=captions.ass",
        "-c:v", "libx264", "-crf", "21", "-preset", "medium",
        "-c:a", "copy",
        "-movflags", "+faststart",
        "final_broll_captioned.mp4",
    ],
    cwd=str(OUT),
    stdin=subprocess.DEVNULL,
    stdout=subprocess.DEVNULL,
    stderr=subprocess.PIPE,
    text=True,
    timeout=300,
)
if result.returncode != 0:
    print(f"FFmpeg failed:\n{result.stderr}")
else:
    print(f"\nDone. Open: {OUT / 'final_broll_captioned.mp4'}")
