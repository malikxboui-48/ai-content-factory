"""B-roll v2 pipeline — 4 dynamic shots, per-clip trim, tpad, captions."""

import os
import sys
import subprocess
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from dotenv import load_dotenv
from content_factory.providers.openrouter_image import OpenRouterImage
from content_factory.providers.fal_kling_video import FalKlingVideo
from content_factory.providers.elevenlabs_voice import ElevenLabsVoice

try:
    from faster_whisper import WhisperModel
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "faster-whisper"])
    from faster_whisper import WhisperModel

load_dotenv()

OUT = Path("broll_v2_output")
OUT.mkdir(exist_ok=True)
WORK = OUT / "work"
WORK.mkdir(exist_ok=True)

NARRATION = (
    "Remember walking into Best Buy in 2003. You are staring at a wall of "
    "fifty dollar gaming mice. Today this thirty-five dollar wireless destroys "
    "every flagship from that era. Better tracking. Less latency. Half the price. "
    "Link in bio."
)

BEATS = [
    {
        "id": "beat1_entrance",
        "target_duration": 4.0,
        "kling_model": "fal-ai/kling-video/v1.6/standard/image-to-video",
        "image_prompt": (
            "photorealistic first-person POV shot walking through automatic sliding doors into "
            "a 2003 American electronics big-box store, warm afternoon sunlight streaming from "
            "behind, blue and yellow interior color scheme, checkout counters visible in mid-ground, "
            "yellow sale-price signs hanging from the ceiling, beige carpet, early 2000s retail "
            "nostalgia, slight VHS color grade, wide angle lens, "
            "9:16 vertical, cinematic depth"
        ),
        "motion_prompt": (
            "first-person walk forward through automatic doors as they slide open, "
            "warm sunlight fading behind, ceiling sale signs pass overhead, "
            "steady handheld cinematic bob"
        ),
    },
    {
        "id": "beat2_grab",
        "target_duration": 4.0,
        "kling_model": "fal-ai/kling-video/v1.6/standard/image-to-video",
        "image_prompt": (
            "photorealistic close-up POV of a teenage boy's hand reaching up toward a wall display "
            "of gaming mice in clear clamshell packaging with bright yellow $49.99 price tag stickers, "
            "fluorescent overhead lighting, beige carpet visible at bottom of frame, "
            "teen wearing a graphic t-shirt sleeve visible on the arm, "
            "energetic moment of grabbing a specific mouse pack off the peg hook, "
            "early 2000s color palette, subtle film grain, "
            "9:16 vertical, dynamic hand-forward composition"
        ),
        "motion_prompt": (
            "the hand reaches up and firmly grabs a clamshell package from the peg hook, "
            "the price tag swings as the package is pulled forward toward camera, "
            "quick decisive motion captured mid-action"
        ),
    },
    {
        "id": "beat3_gamer",
        "target_duration": 4.0,
        "kling_model": "fal-ai/kling-video/v1.6/standard/image-to-video",
        "image_prompt": (
            "photorealistic over-the-shoulder view of a young gamer at a modern dark gaming desk "
            "playing a first-person shooter game on a curved monitor, monitor screen glow "
            "illuminating the back of the gamer's head and edges of hair, "
            "hand visible on a sleek black wireless gaming mouse on a large dark mousepad, "
            "RGB mechanical keyboard glowing purple beside the mouse, "
            "moody dark room, warm desk lamp catchlight on the right, shallow depth of field, "
            "cinematic gaming atmosphere, 9:16 vertical"
        ),
        "motion_prompt": (
            "the gamer's hand does quick precise flick motions on the mouse, "
            "monitor gameplay flickers colored light onto the desk surface, "
            "index finger clicks rapidly, RGB keyboard glow subtly pulses, "
            "intense focused gaming moment"
        ),
    },
    {
        "id": "beat4_hero",
        "target_duration": 4.5,
        "kling_model": "fal-ai/kling-video/v2.1/master/image-to-video",
        "image_prompt": (
            "photorealistic wide cinematic hero shot of a modern gaming setup, "
            "sleek black wireless gaming mouse in the foreground center on a dark textured mousepad, "
            "RGB mechanical keyboard behind with subtle purple-cyan glow, "
            "curved gaming monitor in background showing colorful FPS gameplay softly bokeh'd, "
            "warm desk lamp on the right casting soft rim light onto the mouse, "
            "dark wood desk surface, premium moody creator aesthetic, "
            "no person visible, no branding or logos or text, "
            "9:16 vertical, shallow depth of field with mouse in sharp focus"
        ),
        "motion_prompt": (
            "slow cinematic camera push-in toward the wireless mouse, "
            "keyboard RGB glow gently pulses, monitor gameplay softly flickers in background, "
            "desk lamp light subtly shifts, premium gaming setup reveal"
        ),
    },
]

NORM_VF = (
    "scale=1080:1920:force_original_aspect_ratio=decrease,"
    "pad=1080:1920:(ow-iw)/2:(oh-ih)/2,"
    "fps=30,format=yuv420p"
)


def run_ff(cmd, label):
    r = subprocess.run(
        cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE, text=True, timeout=600,
    )
    if r.returncode != 0:
        raise RuntimeError(f"FFmpeg failed at {label}: {r.stderr[-500:]}")


def probe(path):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(r.stdout.strip())


def main() -> None:
    image_gen = OpenRouterImage()
    voice = ElevenLabsVoice()

    print("=== PHASE 1: IMAGES (Nano Banana Pro) ===")
    images = {}
    for beat in BEATS:
        print(f">>> {beat['id']}")
        images[beat["id"]] = image_gen.generate(beat["image_prompt"], "", beat["id"], OUT)

    print("\n=== PHASE 2: NARRATION (Liam) ===")
    audio_path = voice.synthesize(NARRATION, "villain", "narration", OUT)

    print("\n=== PHASE 3: KLING VIDEO CLIPS ===")
    videos = {}
    for beat in BEATS:
        print(f">>> {beat['id']} using {beat['kling_model']}")
        os.environ["FAL_VIDEO_MODEL"] = beat["kling_model"]
        video_gen = FalKlingVideo()
        videos[beat["id"]] = video_gen.generate(
            image_path=images[beat["id"]],
            video_prompt=beat["motion_prompt"],
            shot_id=beat["id"] + "_motion",
            output_dir=OUT,
        )

    print("\n=== PHASE 4: NORMALIZE + TRIM per target duration ===")
    normalized = []
    for beat in BEATS:
        src = Path(videos[beat["id"]])
        dst = WORK / f"{beat['id']}_norm.mp4"
        print(f">>> {beat['id']} -> {beat['target_duration']:.1f}s")
        run_ff([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(src),
            "-t", str(beat["target_duration"]),
            "-vf", NORM_VF,
            "-an", "-c:v", "libx264", "-crf", "21",
            str(dst),
        ], f"norm {beat['id']}")
        normalized.append(dst)

    print("\n=== PHASE 5: CONCAT ===")
    concat_list = WORK / "concat.txt"
    concat_list.write_text(
        "\n".join(f"file '{p.resolve().as_posix()}'" for p in normalized),
        encoding="utf-8",
    )
    video_concat = WORK / "video_concat.mp4"
    run_ff([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(concat_list),
        "-c", "copy",
        str(video_concat),
    ], "concat")

    print("\n=== PHASE 6: PAD VIDEO TO AUDIO + 1.5s ===")
    audio_dur = probe(audio_path)
    video_dur = probe(video_concat)
    print(f"    audio={audio_dur:.2f}s video={video_dur:.2f}s")
    pad = max(0.0, (audio_dur + 1.5) - video_dur)
    if pad > 0.1:
        padded = WORK / "video_padded.mp4"
        run_ff([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(video_concat),
            "-vf", f"tpad=stop_mode=clone:stop_duration={pad:.2f}",
            "-c:v", "libx264", "-crf", "21",
            "-an", str(padded),
        ], "tpad")
        video_for_mux = padded
    else:
        video_for_mux = video_concat

    print("\n=== PHASE 7: MUX AUDIO (no -shortest) ===")
    muxed = OUT / "final_broll_v2.mp4"
    run_ff([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(video_for_mux),
        "-i", str(audio_path),
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "128k",
        "-map", "0:v:0", "-map", "1:a:0",
        "-movflags", "+faststart",
        str(muxed),
    ], "mux")

    print("\n=== PHASE 8: WHISPER TIMESTAMPS ===")
    model = WhisperModel("base.en", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(str(audio_path), word_timestamps=True)
    words = []
    for seg in segments:
        for w in seg.words:
            t = w.word.strip()
            if t:
                words.append({"start": w.start, "end": w.end, "text": t})

    print("\n=== PHASE 9: WRITE ASS + BURN CAPTIONS ===")
    groups, cur = [], []
    for w in words:
        if not cur:
            cur = [w]
            continue
        if len(cur) >= 3 or (w["end"] - cur[0]["start"]) > 1.4:
            groups.append(cur); cur = [w]
        else:
            cur.append(w)
    if cur:
        groups.append(cur)

    def t_ass(t):
        h = int(t // 3600); m = int((t % 3600) // 60); s = t % 60
        return f"{h}:{m:02d}:{s:05.2f}"

    header = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        "Style: Caption,Arial Black,100,&H00FFFFFF,&H00FFFF00,&H00000000,&H80000000,"
        "1,0,0,0,100,100,0,0,1,8,2,5,60,60,0,1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    dialogue = []
    for g in groups:
        start = t_ass(g[0]["start"]); end = t_ass(g[-1]["end"])
        text = " ".join(w["text"] for w in g).upper()
        text = text.replace(",", "").replace(".", "").replace("!", "").replace("?", "")
        dialogue.append(f"Dialogue: 0,{start},{end},Caption,,0,0,0,,{text}\n")

    ass_path = OUT / "captions.ass"
    ass_path.write_text(header + "".join(dialogue), encoding="utf-8")

    final = OUT / "final_broll_v2_captioned.mp4"
    run_ff([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", "final_broll_v2.mp4",
        "-vf", "ass=captions.ass",
        "-c:v", "libx264", "-crf", "21", "-preset", "medium",
        "-c:a", "copy",
        "-movflags", "+faststart",
        "final_broll_v2_captioned.mp4",
    ], "burn captions")

    # cwd fix for the burn step
    run_ff_cwd = subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
         "-i", "final_broll_v2.mp4",
         "-vf", "ass=captions.ass",
         "-c:v", "libx264", "-crf", "21", "-preset", "medium",
         "-c:a", "copy",
         "-movflags", "+faststart",
         "final_broll_v2_captioned.mp4"],
        cwd=str(OUT),
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE, text=True, timeout=300,
    )
    if run_ff_cwd.returncode != 0:
        print(f"caption burn failed: {run_ff_cwd.stderr[-500:]}")
        return

    print(f"\nDone. Open: {final}")


if __name__ == "__main__":
    main()
