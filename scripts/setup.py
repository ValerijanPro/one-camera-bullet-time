"""Clone InstantHMR at the commit this project was tested with into third_party/. Model weights (about 100 MB) are downloaded
from Hugging Face on the first run; no account is needed."""
import subprocess
from pathlib import Path

REPO, COMMIT = "https://github.com/Naturalpad-studio/InstantHMR", "6b187eada5cf1deac6a2eaa1a85edcad7bfba660"
dst = Path(__file__).resolve().parent.parent / "third_party" / "InstantHMR"
if not dst.exists():
    dst.parent.mkdir(exist_ok=True)
    subprocess.run(["git", "clone", "--filter=blob:none", REPO, str(dst)], check=True)
subprocess.run(["git", "-C", str(dst), "checkout", "--quiet", COMMIT], check=True)
print("InstantHMR ready in", dst)
