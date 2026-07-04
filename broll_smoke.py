"""B-roll storytelling affiliate smoke test — voiceover + cuts, no talking heads.

Architecture:
1. Nano Banana Pro generates 3 narrative beat images
2. ElevenLabs synthesizes voiceover (Liam)
3. Seedance 2.0 animates each image into ~5s motion
4. FFmpeg normalizes each clip, concats, muxes voiceover

Run: python broll_smoke.py
"""

import sys
import subprocess
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from dotenv import load_dotenv
from content_factory.providers.openrouter_image import OpenRouterImage
from content_factory.providers.openrouter_video import OpenRouterVideo
from content_factory.providers.elevenlabs_voice import ElevenLabsVoice

load_dotenv()

OUT = Path("broll_smoke_output")
OUT.mkdir(exist_ok=True)

NARRATION = (
    "Remember walking into Best Buy in 2003. You are staring at a wall of "
    "fifty dollar gaming mice. Today this thirty-five dollar wireless destroys "
    "every flagship from that era. Better tracking. Less latency. Half the price. "
    "Link in bio."
)

BEATS = [
    {
        "id": "beat1_store",
        "image_prompt": (
            "interior of a 2003 American electronics big-box store, computer peripherals aisle, "
            "fluorescent overhead lighting with warm tungsten bleed, blue and yellow color scheme, "
            "wall display of gaming mice and keyboards in clamshell packaging with price tags, "
            "beige carpet floor, dropped ceiling tiles, early 2000s nostalgia, slight VHS color bleed, "
            "completely empty store no people no customers no employees, "
            "9:16 vertical, eye-level POV, slightly off-kilter handheld framing"
        ),
        "motion_prompt": (
            "slow first-person walk forward through the deserted 2003 electronics store, "
            "slight handheld bob, fluorescent lighting flicker, peripheral display walls passing"
        ),
    },
    {
        "id": "beat2_desk",
        "image_prompt": (
            "photorealistic modern minimalist gaming desk, sleek black wireless gaming mouse on a "
            "dark textured mousepad, RGB mechanical keyboard with subtle purple glow in the background, "
            "warm desk lamp casting soft light, shallow depth of field, dark wood desk surface, "
            "no person visible just the desk surface, premium product photography lighting, "
            "9:16 vertical, top-down at 45-degree angle"
        ),
        "motion_prompt": (
            "slow camera push-in toward the wireless mouse on the mousepad, "
            "RGB keyboard subtly glowing behind, warm desk lamp light gently shifts, "
            "premium cinematic close-up reveal"
        ),
    },
    {
        "id": "beat3_hero",
        "image_prompt": (
            "photorealistic product hero shot of a sleek black wireless gaming mouse, "
            "clean white seamless background, soft studio lighting, ultra-sharp focus, "
            "subtle reflection beneath the mouse, premium product photography style, "
            "no text no logos no visible branding, "
            "9:16 vertical, centered framing"
        ),
        "motion_prompt": (
            "the wireless gaming mouse slowly rotates 30 degrees revealing its side profile, "
            "soft studio lighting moves gently, subtle highlight shifts on the glossy black surface, "
            "clean white background stays static"
        ),
    },
]

NORM_VF = (
    "scale=1080:1920:force_original_aspect_ratio=decrease,"
    "pad=1080:1920:(ow-iw)/2:(oh-ih)/2,"
    "fps=30,format=yuv420p"
)


def run_ffmpeg(cmd, label):
    result = subprocess.run(
        cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE, text=True, timeout=300,
    )
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg failed at {label}: {result.stderr[-500:]}")


def main() -> None:
    image_gen = OpenRouterImage()
    video_gen = OpenRouterVideo()
    voice = ElevenLabsVoice()

    images = {}
    videos = {}

    print("=== PHASE 1: IMAGES ===")
    for beat in BEATS:
        print(f">>> {beat['id']}")
        images[beat["id"]] = image_gen.generate(beat["image_prompt"], "", beat["id"], OUT)

    print("\n=== PHASE 2: NARRATION ===")
    audio_path = voice.synthesize(NARRATION, "villain", "narration", OUT)

    print("\n=== PHASE 3: B-ROLL CLIPS (slow - ~5 min each) ===")
    for beat in BEATS:
        print(f">>> {beat['id']}")
        videos[beat["id"]] = video_gen.generate(
            image_path=images[beat["id"]],
            video_prompt=beat["motion_prompt"],
            shot_id=beat["id"] + "_motion",
            output_dir=OUT,
        )

    print("\n=== PHASE 4: EDIT ===")
    WORK = OUT / "work"
    WORK.mkdir(exist_ok=True)

    normalized = []
    for beat in BEATS:
        src = Path(videos[beat["id"]])
        dst = WORK / f"{beat['id']}_norm.mp4"
        print(f">>> normalize {beat['id']}")
        run_ffmpeg([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(src),
            "-vf", NORM_VF,
            "-an", "-c:v", "libx264", "-crf", "21",
            str(dst),
        ], f"normalize {beat['id']}")
        normalized.append(dst)

    print(">>> concat")
    concat_list = WORK / "concat.txt"
    concat_list.write_text(
        "\n".join(f"file '{p.resolve().as_posix()}'" for p in normalized),
        encoding="utf-8",
    )
    video_concat = WORK / "video_concat.mp4"
    run_ffmpeg([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(concat_list),
        "-c", "copy",
        str(video_concat),
    ], "concat")

    print(">>> mux voiceover")
    final = OUT / "final_broll.mp4"
    run_ffmpeg([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(video_concat),
        "-i", str(audio_path),
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "128k",
        "-shortest",
        "-movflags", "+faststart",
        str(final),
    ], "mux audio")

    print(f"\nDone. Open: {final}")


if __name__ == "__main__":
    main()
