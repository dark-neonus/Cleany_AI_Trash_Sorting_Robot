"""Runs inside the Kaggle kernel (pushed by launch_compare.py): scripts/compare/run.py.

launch_compare.py puts a CONFIG = {...} line above this code. The bundle holds our frames, the held-out test pictures
and the DINOv3 weights; the Kaggle "Garbage Classification" photos are attached as a second input dataset.
Everything is written to /kaggle/working/compare (results.json is the file that matters).
"""

import glob
import hashlib
import os
import subprocess
import tarfile
from pathlib import Path

CONFIG = globals().get("CONFIG", {})
ROOT = Path("/tmp/cleany")
OUT = Path("/kaggle/working/compare")


def sh(command: str, **kwargs):
    print(f"+ {command}", flush=True)
    return subprocess.run(command, shell=True, check=True, **kwargs)


def main():
    found = glob.glob("/kaggle/input/**/bundle.bin", recursive=True)
    assert found, f"bundle not attached: {glob.glob('/kaggle/input/**', recursive=True)[:30]}"
    digest = hashlib.sha256(Path(found[0]).read_bytes()).hexdigest()
    assert digest == CONFIG["bundle_sha256"], "the attached bundle is not the uploaded one; launch again later"
    with tarfile.open(found[0]) as tar:
        tar.extractall(ROOT, filter="data")

    sh("nvidia-smi -L; nproc")
    sh("pip install -q 'ultralytics>=8.4' transformers accelerate scikit-learn opencv-python-headless pyyaml")
    sh("python -c 'import torch; assert torch.cuda.is_available(); print(torch.__version__)'")
    env = dict(os.environ, HF_HOME=f"{ROOT}/hf_cache", HF_HUB_OFFLINE="1", YOLO_AUTOINSTALL="false",
               PYTHONUNBUFFERED="1", CLEANY_ROOT=str(ROOT))
    # DINOv3 (gated) and the ViT-B are in the bundle: no Hub access is needed; Ultralytics fetches its own weights
    code = subprocess.run(["python", f"{ROOT}/scripts/compare/run.py", f"--out={OUT}", *CONFIG["args"]],
                          env=env, cwd=ROOT).returncode
    print(f"run.py exit code {code}", flush=True)
    assert (OUT / "results.json").exists(), "no results"
    assert code == 0, "run.py failed; the partial results.json is in the output"


main()
