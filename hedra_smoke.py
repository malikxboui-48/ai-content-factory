"""Hedra smoke test v2: Flux 1.1 Pro Ultra for the host portrait.

Same flow as v1 but the starting image now comes from Flux Pro Ultra
(photoreal flagship) instead of Schnell. Hedra Character-3 inherits
the realism of whatever we feed it, so this is the cheapest single
upgrade for output quality.

Run: python hedra_smoke.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from dotenv import load_dotenv
from content_factory.providers.fal_image import FalFluxImage
from content_factory.providers.elevenlabs_voice import ElevenLabsVoice
from content_factory.providers.hedra_video import HedraVideo

load_dotenv()

OUT = Path("hedra_smoke_output")
OUT.mkdir(exist_ok=True)

SCRIPT = (
    "Listen, if you spent more than fifty bucks on a gaming mouse this year, "
    "you got robbed. The mid-tier wireless ones outperform the flagships on "
    "everything that actually matters. I have been using this one for three "
    "months. It is genuinely better than my previous hundred and fifty dollar setup."
)

HOST_PROMPT = (
    "photorealistic professional headshot of a late twenties American male tech reviewer, "
    "short brown hair, neatly trimmed light stubble, intelligent brown eyes with catchlight, "
    "subtle skin texture with visible pores, slight asymmetric smile, "
    "wearing a navy crew-neck t-shirt, soft warm key light from camera left with cooler fill on right, "
    "shallow depth of field background of a blurred home office with warm desk lamp glow and out-of-focus monitor, "
    "shot on a 50mm lens at f1.8, professional studio quality, 9:16 vertical portrait, looking directly at camera, "
    "natural confident expression"
)

HEDRA_PROMPT = (
    "the tech reviewer speaks calmly and confidently to the camera with natural micro-expressions, "
    "occasional small head tilts, eye contact maintained, no exaggerated motion"
)


def main() -> None:
    import os

    print(">>> Step 1: Fal Flux 1.1 Pro Ultra generates host portrait (photoreal flagship)")
    os.environ["FAL_IMAGE_MODEL"] = "fal-ai/flux-pro/v1.1-ultra"
    os.environ.pop("FAL_IMAGE_STEPS", None)  # Pro Ultra ignores steps
    os.environ["FAL_IMAGE_SIZE"] = "portrait_16_9"
    flux = FalFluxImage()
    image_path = flux.generate(HOST_PROMPT, "", "host", OUT)
    print(f"    image -> {image_path}")

    print(">>> Step 2: ElevenLabs narrates script (George voice)")
    voice = ElevenLabsVoice()
    audio_path = voice.synthesize(SCRIPT, "villain", "narration", OUT)
    print(f"    audio -> {audio_path}")

    print(">>> Step 3: Hedra Character-3 lip-syncs into talking head")
    hedra = HedraVideo()
    video_path = hedra.generate(
        image_path=image_path,
        audio_path=audio_path,
        text_prompt=HEDRA_PROMPT,
        output_path=OUT / "talking_head.mp4",
    )
    print(f"    video -> {video_path}")
    print(f"\nDone. Open: {video_path}")


if __name__ == "__main__":
    main()
