"""A/B test: same image + audio, two lip-sync models side-by-side."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))
from dotenv import load_dotenv
from content_factory.providers.elevenlabs_voice import ElevenLabsVoice
from content_factory.providers.hedra_video import HedraVideo

load_dotenv()
OUT = Path("affiliate_smoke_output")

SCRIPT = (
    "You ever walk into an electronics big-box store in 2003 staring at the wall "
    "of fifty-dollar gaming mice? Today you can grab a wireless one that destroys "
    "every flagship from that era. Mid-tier wireless mice outperform the hundred-dollar "
    "setups your dad bought you. I have been using this one three months. Best peripheral "
    "I have owned. Link in bio."
)

HEDRA_PROMPT = (
    "the tech reviewer speaks calmly and confidently to camera with natural "
    "micro-expressions, occasional small head tilts, sharp lip movement"
)

print("Step 1: Re-synth audio with Liam + turbo_v2_5")
voice = ElevenLabsVoice()
audio = voice.synthesize(SCRIPT, "villain", "narration_v2", OUT)

host_img = OUT / "host_portrait.png"
assert host_img.exists(), "Expected host_portrait.png from previous run"

# Variant A: Kling AI Avatar v2 Pro
print("\nVariant A: Kling AI Avatar v2 Pro")
os.environ["HEDRA_MODEL_ID"] = "0451ceea-a7b5-4275-a970-82bf4ef38055"
hedra_a = HedraVideo()
out_a = hedra_a.generate(
    image_path=str(host_img),
    audio_path=audio,
    text_prompt=HEDRA_PROMPT,
    output_path=OUT / "host_kling_avatar.mp4",
)
print(f"  -> {out_a}")

# Variant B: Character-3 (re-run with the new voice for fair comparison)
print("\nVariant B: Hedra Character-3 (new voice)")
os.environ["HEDRA_MODEL_ID"] = "d1dd37a3-e39a-4854-a298-6510289f9cf2"
hedra_b = HedraVideo()
out_b = hedra_b.generate(
    image_path=str(host_img),
    audio_path=audio,
    text_prompt=HEDRA_PROMPT,
    output_path=OUT / "host_character3_v2.mp4",
)
print(f"  -> {out_b}")

print("\nCompare:")
print(f"  Kling Avatar v2 Pro: {out_a}")
print(f"  Character-3:         {out_b}")
