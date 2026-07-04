"""Production pipeline v4 — beats 1 and 3 rewritten with explicit 3-plane depth stack.

Pattern applied to failing beats: named FG/MG/BG subjects, 2+ named light sources
with color temperatures, 1 atmospheric element, explicit focus/DOF direction.
Beats 2 and 4 unchanged (they already work).

Also: reuse existing Kling videos if they exist on disk (saves ~$1.50 per rerun).
"""

import os
import sys
import subprocess
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from dotenv import load_dotenv
from content_factory.providers.openrouter_image import OpenRouterImage
from content_factory.providers.fal_image import FalFluxImage
from content_factory.providers.fal_gpt_image import FalGptImage
from content_factory.providers.fal_kling_video import FalKlingVideo
from content_factory.providers.elevenlabs_voice import ElevenLabsVoice
from content_factory.agents.vision_qa_agent import (
    VisionQaAgent, generate_image_with_qa, QaFailedException,
)

try:
    from faster_whisper import WhisperModel
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "faster-whisper"])
    from faster_whisper import WhisperModel

load_dotenv()

OUT = Path("production_output")
OUT.mkdir(exist_ok=True)
WORK = OUT / "work"
WORK.mkdir(exist_ok=True)

os.environ["ELEVENLABS_MODEL_ID"] = "eleven_multilingual_v2"

NARRATION = (
    "Remember 2003 Best Buy? That wall of fifty dollar gaming mice? "
    "Yeah, this thirty-five dollar wireless absolutely destroys every one of them. "
    "Better tracking. Half the latency. Half the price. Link's in the bio."
)

BEATS = [
    {
        # BEAT 1 — REWRITTEN with 3-plane depth stack + multi-source lighting
        "id": "beat1_entrance",
        "target_duration": 3.5,
        "kling_model": "fal-ai/kling-video/v1.6/standard/image-to-video",
        "image_prompt": (
            "Cinematic shot from just outside the entrance of a 2003-era American electronics "
            "big-box store, composed in three distinct depth layers.\n\n"
            "FOREGROUND (soft focus, slightly out of focus): a weathered dark rubber floor mat "
            "at the threshold, visible dust motes catching sunlight and drifting in the air, "
            "warm-toned. Slightly soft focus.\n\n"
            "MIDGROUND (tack-sharp focus): the automatic sliding glass doors mid-way open "
            "revealing the empty vestibule beyond, a single empty metal shopping cart parked "
            "and angled toward camera on the left of the vestibule, beige carpet floor with a "
            "warm sunlit shape spilling in from behind camera.\n\n"
            "BACKGROUND (soft focus, atmospheric depth): the store interior stretches back "
            "with retail aisles receding into the distance, rows of dark shelving with product "
            "silhouettes, more fluorescent ceiling panels growing smaller and hazier with "
            "depth, a subtle atmospheric haze softening the deep back aisles.\n\n"
            "LIGHTING: warm 3200K late-afternoon sunlight from behind camera creating a golden "
            "gradient on the floor and long shadows into the vestibule; cool 5000K overhead "
            "fluorescent light from ceiling panels inside creating strong warm-to-cool contrast "
            "between exterior and interior; subtle warm bounce from the beige carpet.\n\n"
            "ATMOSPHERE: dust motes catching sunlight in the doorway, subtle atmospheric haze "
            "softening the deep back aisles.\n\n"
            "STYLE: photorealistic, early-2000s retail nostalgia, slight VHS color grade, "
            "gentle film grain.\n\n"
            "CAMERA: wide-angle 24mm lens, chest-height locked-off shot, 9:16 vertical, deep "
            "depth of field with sliding doors tack-sharp and foreground mat slightly soft. "
            "No people in frame."
        ),
        "motion_prompt": (
            "fast cinematic dolly push forward through the sliding glass doors as they finish opening, camera accelerates into the vestibule with kinetic energy, sunbeams rake diagonally across streaming dust motes flying past camera, warm sunlit shapes glide fast across the beige carpet floor, subtle handheld micro-shake, dynamic parallax between foreground mat and receding aisles growing deeper, energetic hook opening"
        ),
    },
    {
        # BEAT 2 — UNCHANGED (works well, has depth)
        "id": "beat2_grab",
        "target_duration": 3.5,
        "kling_model": "fal-ai/kling-video/v1.6/standard/image-to-video",
        "image_prompt": (
            "A single sleek black gaming mouse being lifted from a polished wooden retail "
            "display shelf, framed as an over-the-shoulder close-up. The mouse is rising toward "
            "camera as if being picked up. Only the mouse and a plain navy blue cotton t-shirt "
            "sleeve are visible in frame. The wrist and hand are cropped just below the frame "
            "line and completely out of view. Photorealistic, subtle film grain, early-2000s "
            "retail color palette. Polished wooden display shelf beneath, more bare mice "
            "arranged in a row along the shelf receding into blurred background bokeh. Warm "
            "fluorescent overhead lighting. Warm overhead fluorescent from above, soft "
            "catchlight on the top curve of the mouse. Tight over-the-shoulder angle, 50mm "
            "lens, extreme shallow depth of field with only the mouse in sharp focus, 9:16 "
            "vertical. Hands not visible in frame."
        ),
        "motion_prompt": (
            "the hand rapidly grabs the mouse from below and swings it up toward camera with quick decisive snap energy, background shelf mice rack focus from blurred bokeh to slightly sharper then back to blur as the mouse arcs upward toward lens, subtle motion blur streaks trail behind the moving mouse, warm fluorescent light flashes across the glossy surface as it moves, cinematic kinetic reveal moment"
        ),
    },
    {
        # BEAT 3 — REWRITTEN with 3-plane depth stack + multi-source lighting
        "id": "beat3_gamer",
        "target_duration": 3.5,
        "kling_model": "fal-ai/kling-video/v1.6/standard/image-to-video",
        "image_prompt": (
            "Cinematic over-the-shoulder shot of a young gamer at a modern dark gaming desk, "
            "composed in three distinct depth layers.\n\n"
            "FOREGROUND (extreme bokeh, unreadable soft shapes): the edge of a dark gaming "
            "chair back visible on camera left going out of focus, a subtle warm RGB "
            "reflection spilling into the bottom-right corner, all abstract soft bokeh with "
            "no recognizable detail.\n\n"
            "MIDGROUND (tack-sharp focus): the back of the gamer's head and shoulders framed "
            "centered, seen from directly behind, wearing a simple dark hoodie. A sleek RGB "
            "mechanical keyboard glowing purple-cyan on a dark wood desk surface with "
            "completely blank smooth keycaps. A slim black wireless gaming mouse on a dark "
            "textured mousepad to the right of the keyboard. A warm desk lamp on the right "
            "side of the desk casting a golden pool of light onto the desk surface.\n\n"
            "BACKGROUND (soft focus with light bloom): a curved gaming monitor showing an "
            "abstract field of colored light streaks with no interface elements, casting a "
            "cool cyan-purple glow onto the back of the gamer's head and hair edges. A faint "
            "cyan LED strip mounted on the wall behind and above the monitor creating a rim "
            "glow around the entire monitor. Dark wall texture receding into black.\n\n"
            "LIGHTING: cool 6500K monitor glow as the key light on the gamer's head from "
            "front; warm 2700K desk lamp as fill from camera right creating warm-cool "
            "chiaroscuro contrast; purple RGB accent from the keyboard glowing upward onto "
            "hands and desk; cyan wall LED as rim light behind the monitor. Four color "
            "temperatures for strong depth separation.\n\n"
            "ATMOSPHERE: subtle monitor light bloom softening the monitor edges, faint colored "
            "haze in the air catching the RGB spill.\n\n"
            "STYLE: photorealistic cinematic gaming atmosphere, moody premium creator "
            "aesthetic.\n\n"
            "CAMERA: 50mm lens, tight over-the-shoulder from directly behind the gamer's "
            "head, 9:16 vertical, shallow depth of field with gamer's head and RGB keyboard "
            "tack-sharp, monitor slightly soft with bloom, foreground extreme bokeh."
        ),
        "motion_prompt": (
            "aggressive slow-push camera in on the back of the gamer's head, gamer's head snaps subtly left-then-right tracking rapid targets on screen, monitor light streaks explode outward in rapid bursts of cyan and purple casting flashing colored light onto hair edges, RGB keyboard pulses intensely in rhythm with the on-screen action, warm desk lamp flickers with warm intensity, cyan wall LED rim glow throbs behind monitor, foreground bokeh shapes shift and drift with kinetic energy, intense focused gaming action"
        ),
    },
    {
        # BEAT 4 — UNCHANGED (already excellent depth)
        "id": "beat4_hero",
        "target_duration": 3.5,
        "kling_model": "fal-ai/kling-video/v2.1/master/image-to-video",
        "image_prompt": (
            "A sleek black wireless gaming mouse centered in the foreground on a dark textured "
            "mousepad, as the sole subject of a premium product hero shot. The mouse sits "
            "alone as the focal object. No hands, no people, no additional objects touching "
            "the mouse. Photorealistic premium product cinematography, moody creator "
            "aesthetic, high-end. RGB mechanical keyboard behind the mouse with subtle "
            "purple-cyan glow and completely blank smooth keycaps, a curved gaming monitor in "
            "far background showing abstract blurred colorful light patterns with no "
            "interface, dark wood desk surface. Warm desk lamp key light from camera right "
            "creating soft rim on the mouse, cool cyan-purple fill from keyboard glow, "
            "chiaroscuro contrast. 85mm lens for compression, shallow depth of field with "
            "mouse in tack-sharp focus and everything behind in bokeh, low camera angle "
            "looking slightly up at the mouse, 9:16 vertical. No people, no hands, no arms in "
            "frame."
        ),
        "motion_prompt": (
            "dramatic fast cinematic dolly-in on the wireless mouse ramping smoothly from fast to slow at the end, rack focus pull from soft keyboard bokeh into tack-sharp mouse focus, RGB keyboard pulses aggressively cycling purple to cyan casting shifting colored highlights across the glossy mouse surface, monitor light streaks flash rhythmically in background casting light bloom across the desk, warm desk lamp warms up like a slow burn, premium product reveal with kinetic anticipation and dramatic energy"
        ),
    },
]

NORM_VF = (
    "scale=1080:1920:force_original_aspect_ratio=decrease,"
    "pad=1080:1920:(ow-iw)/2:(oh-ih)/2,fps=30,format=yuv420p"
)


def run_ff(cmd, label):
    r = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.PIPE, text=True, timeout=600)
    if r.returncode != 0:
        raise RuntimeError(f"FFmpeg failed at {label}: {r.stderr[-500:]}")


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def main():
    image_gen = FalGptImage()
    os.environ["FAL_IMAGE_MODEL"] = "fal-ai/flux-pro/v1.1-ultra"
    fallback_gen = FalFluxImage()
    qa_agent = VisionQaAgent()
    voice = ElevenLabsVoice()

    print("=== PHASE 1: IMAGES with Vision QA + fallback ===")
    images = {}
    for beat in BEATS:
        print(f"\n>>> {beat['id']}")
        try:
            images[beat["id"]] = generate_image_with_qa(
                image_gen=image_gen, qa_agent=qa_agent,
                prompt=beat["image_prompt"], negative="",
                shot_id=beat["id"], output_dir=OUT, max_retries=2,
                fallback_image_gen=fallback_gen,
            )
            print(f"    [PASS] {images[beat['id']]}")
        except QaFailedException as e:
            print(f"\n[HALTED] {e}")
            return

    print("\n=== PHASE 2: NARRATION ===")
    audio_path = voice.synthesize(NARRATION, "villain", "narration", OUT)

    print("\n=== PHASE 3: KLING VIDEOS (reuse existing when possible) ===")
    videos = {}
    for beat in BEATS:
        motion_file = OUT / f"{beat['id']}_motion.mp4"
        # If beat used a manually-accepted image, always regen the video
        # so the video reflects the accepted still. Otherwise, if a motion
        # file already exists for this beat, reuse it.
        image_was_accepted = str(images[beat["id"]]).endswith("_accepted.png")
        if motion_file.exists() and not image_was_accepted:
            print(f">>> {beat['id']} reusing existing video ({motion_file.name})")
            videos[beat["id"]] = str(motion_file)
            continue
        print(f">>> {beat['id']} generating via {beat['kling_model']}")
        os.environ["FAL_VIDEO_MODEL"] = beat["kling_model"]
        video_gen = FalKlingVideo()
        videos[beat["id"]] = video_gen.generate(
            image_path=images[beat["id"]], video_prompt=beat["motion_prompt"],
            shot_id=beat["id"] + "_motion", output_dir=OUT,
        )

    print("\n=== PHASE 4: TRIM + NORMALIZE ===")
    normalized = []
    for beat in BEATS:
        src = Path(videos[beat["id"]])
        dst = WORK / f"{beat['id']}_norm.mp4"
        run_ff([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(src), "-t", str(beat["target_duration"]),
            "-vf", f"setpts=PTS/1.25,{NORM_VF}", "-an", "-c:v", "libx264", "-crf", "21", str(dst),
        ], f"norm {beat['id']}")
        normalized.append(dst)

    print("\n=== PHASE 5: XFADE CONCAT (slideleft whip transitions) ===")
    XFADE_DUR = 0.2
    XFADE_TYPE = "slideleft"
    inputs = []
    for path in normalized:
        inputs.extend(["-i", str(path)])
    filter_parts = []
    cumulative = BEATS[0]["target_duration"]
    prev_label = "0:v"
    for i in range(1, len(BEATS)):
        offset = cumulative - XFADE_DUR
        new_label = f"v{i}"
        filter_parts.append(
            f"[{prev_label}][{i}:v]xfade=transition={XFADE_TYPE}:duration={XFADE_DUR}:offset={offset:.3f}[{new_label}]"
        )
        prev_label = new_label
        cumulative = cumulative + BEATS[i]["target_duration"] - XFADE_DUR
    filter_complex = ";".join(filter_parts)
    video_concat = WORK / "video_concat.mp4"
    run_ff([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        *inputs,
        "-filter_complex", filter_complex,
        "-map", f"[{prev_label}]",
        "-c:v", "libx264", "-crf", "21", "-preset", "medium",
        "-an", str(video_concat),
    ], "xfade concat")

    print("\n=== PHASE 6: PAD ===")
    audio_dur = probe(audio_path); video_dur = probe(video_concat)
    pad = max(0.0, (audio_dur + 1.5) - video_dur)
    if pad > 0.1:
        padded = WORK / "video_padded.mp4"
        run_ff([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(video_concat),
            "-vf", f"tpad=stop_mode=clone:stop_duration={pad:.2f}",
            "-c:v", "libx264", "-crf", "21", "-an", str(padded),
        ], "tpad")
        video_for_mux = padded
    else:
        video_for_mux = video_concat

    print("\n=== PHASE 7: MUX ===")
    muxed = OUT / "final.mp4"
    run_ff([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(video_for_mux), "-i", str(audio_path),
        "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
        "-map", "0:v:0", "-map", "1:a:0",
        "-movflags", "+faststart", str(muxed),
    ], "mux")

    print("\n=== PHASE 8: WHISPER + KARAOKE CAPTIONS ===")
    model = WhisperModel("base.en", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(str(audio_path), word_timestamps=True)
    words = []
    for seg in segments:
        for w in seg.words:
            t = w.word.strip()
            if t:
                words.append({"start": w.start, "end": w.end, "text": t})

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
        start = t_ass(g[0]["start"]); end = t_ass(g[-1]["end"])
        parts = []
        for w in g:
            dur_cs = max(5, int(round((w["end"] - w["start"]) * 100)))
            parts.append(f"{{\\k{dur_cs}}}{clean(w['text'])}")
        dialogue.append(f"Dialogue: 0,{start},{end},Karaoke,,0,0,0,,{' '.join(parts)}\n")

    (OUT / "captions.ass").write_text(header + "".join(dialogue), encoding="utf-8")

    r = subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
         "-i", "final.mp4", "-vf", "ass=captions.ass",
         "-c:v", "libx264", "-crf", "21", "-preset", "medium",
         "-c:a", "copy", "-movflags", "+faststart",
         "final_captioned.mp4"],
        cwd=str(OUT),
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE, text=True, timeout=300,
    )
    if r.returncode != 0:
        print(f"caption burn failed: {r.stderr[-500:]}")
    else:
        print(f"\nDone. Open: {OUT / 'final_captioned.mp4'}")


if __name__ == "__main__":
    main()
