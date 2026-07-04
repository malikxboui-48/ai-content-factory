"""Affiliate smoke test v3 — full cutaway format.

Architecture:
1. Nano Banana Pro generates host portrait (photoreal tech reviewer)
2. Nano Banana Pro generates nostalgic 2003 electronics store interior with the product on shelf
3. ElevenLabs narrates the full ~15s script (George voice)
4. Hedra Character-3 lip-syncs the host to the narration
5. Seedance 2.0 animates the store B-roll image into a 5s motion clip
6. FFmpeg cuts: host(0-5s) -> broll(0-5s) -> host(10s-end), keeping host audio throughout

Run: python affiliate_smoke.py
"""

import os
import sys
import subprocess
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from dotenv import load_dotenv
from content_factory.providers.openrouter_image import OpenRouterImage
from content_factory.providers.openrouter_video import OpenRouterVideo
from content_factory.providers.elevenlabs_voice import ElevenLabsVoice
from content_factory.providers.hedra_video import HedraVideo

load_dotenv()

OUT = Path("affiliate_smoke_output")
OUT.mkdir(exist_ok=True)

PRODUCT = {
    "name": "wireless gaming mouse",
    "category": "PC gaming peripheral",
    "decade_reference": "2003 era electronics store wall display",
}

SCRIPT = (
    "You ever walk into an electronics big-box store in 2003 staring at the wall "
    "of fifty-dollar gaming mice? Today you can grab a wireless one that destroys "
    "every flagship from that era. Mid-tier wireless mice outperform the hundred-dollar "
    "setups your dad bought you. I have been using this one three months. Best peripheral "
    "I have owned. Link in bio."
)

HOST_PROMPT = (
    "photorealistic professional headshot of a late twenties American male tech reviewer, "
    "short brown hair, neatly trimmed light stubble, intelligent brown eyes with catchlight, "
    "subtle visible skin texture, slight friendly smile, "
    "wearing a navy crew-neck t-shirt, "
    "soft warm key light from camera left with cooler fill on right, "
    "shallow depth of field background of a blurred modern home office with warm desk lamp glow, "
    "shot on a 50mm lens at f1.8, professional studio quality, 9:16 vertical portrait, "
    "looking directly at camera, natural confident expression"
)

BROLL_PROMPT = (
    "interior of a 2003 American electronics big-box store, computer peripherals aisle, "
    "fluorescent overhead lighting with warm tungsten bleed, blue and yellow color scheme, "
    "wall display of gaming mice and keyboards in clear plastic clamshell packaging, "
    "labeled price tags, beige carpet floor, dropped ceiling tiles, "
    "wireless gaming mouse prominently displayed on the wall hooks, "
    "early 2000s nostalgia, slight VHS color bleed, soft contrast, mild film grain, "
    "completely empty store no people no customers no employees, "
    "9:16 vertical, eye-level POV, slightly off-kilter framing"
)

HEDRA_PROMPT = (
    "the tech reviewer speaks calmly and confidently to camera with natural micro-expressions, "
    "occasional small head tilts, eye contact maintained, no exaggerated motion"
)

SEEDANCE_PROMPT = (
    "slow handheld walk forward toward the wall display of gaming peripherals, "
    "slight head bob, peripheral blur from fluorescent lighting, "
    "first-person POV inside a deserted 2003 electronics store"
)


def main() -> None:
    print(">>> Step 1: Nano Banana Pro generates host portrait")
    image_gen = OpenRouterImage()
    host_img = image_gen.generate(HOST_PROMPT, "", "host_portrait", OUT)
    print(f"    host image -> {host_img}")

    print(">>> Step 2: Nano Banana Pro generates 2003 nostalgic store B-roll image")
    broll_img = image_gen.generate(BROLL_PROMPT, "", "broll_store", OUT)
    print(f"    broll image -> {broll_img}")

    print(">>> Step 3: ElevenLabs narrates the full script (George voice)")
    voice = ElevenLabsVoice()
    audio_path = voice.synthesize(SCRIPT, "villain", "narration", OUT)
    print(f"    audio -> {audio_path}")

    print(">>> Step 4: Hedra Character-3 lip-syncs the host to the narration")
    hedra = HedraVideo()
    host_video = hedra.generate(
        image_path=host_img,
        audio_path=audio_path,
        text_prompt=HEDRA_PROMPT,
        output_path=OUT / "host_talking.mp4",
    )
    print(f"    host video -> {host_video}")

    print(">>> Step 5: Seedance 2.0 animates the store B-roll image (5s motion)")
    # Use OpenRouter video provider with seedance model
    seedance = OpenRouterVideo()
    broll_video = seedance.generate(
        image_path=broll_img,
        video_prompt=SEEDANCE_PROMPT,
        shot_id="broll_motion",
        output_dir=OUT,
    )
    print(f"    broll video -> {broll_video}")

    print(">>> Step 6: FFmpeg cuts host(0-5s) -> broll(0-5s) -> host(10s-end)")
    final_path = OUT / "final_affiliate.mp4"
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(host_video),
        "-i", str(broll_video),
        "-filter_complex",
        (
            "[0:v]trim=0:5,setpts=PTS-STARTPTS[v0];"
            "[1:v]trim=0:5,setpts=PTS-STARTPTS,scale=720:1280:force_original_aspect_ratio=decrease,"
            "pad=720:1280:(ow-iw)/2:(oh-ih)/2[v1];"
            "[0:v]trim=10,setpts=PTS-STARTPTS[v2];"
            "[v0][v1][v2]concat=n=3:v=1[outv];"
            "[0:a]asetpts=PTS-STARTPTS[outa]"
        ),
        "-map", "[outv]", "-map", "[outa]",
        "-c:v", "libx264", "-crf", "21", "-preset", "medium",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart",
        str(final_path),
    ]
    result = subprocess.run(
        cmd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        timeout=300,
    )
    if result.returncode != 0:
        print(f"FFmpeg error: {result.stderr[-500:]}")
        return
    print(f"\nDone. Open: {final_path}")


if __name__ == "__main__":
    main()
