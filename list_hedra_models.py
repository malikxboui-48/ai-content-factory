"""List Hedra models so we can pick the best one for the smoke test."""
import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "src"))
from dotenv import load_dotenv
import httpx
load_dotenv()
r = httpx.get(
    "https://api.hedra.com/web-app/public/models",
    headers={"x-api-key": os.environ["HEDRA_API_KEY"]},
    timeout=30,
)
r.raise_for_status()
for m in r.json():
    print(f"{m.get('id'):<40} {m.get('name','?'):<30} {m.get('type','?')}")
