"""Runs inside the Kaggle kernel (pushed by launch.py): scripts/train/train_act_dino.sh pick (or train_diffusion.sh, CONFIG["script"]).

launch.py puts a CONFIG = {...} line above this docstring's code. The bundle dataset holds the
training scripts, the pick dataset and the DINO weights; the kernel builds a .venv with the same
package versions as the laptop, so the laptop and Kaggle train the same way.
"""

import glob
import hashlib
import os
import shutil
import subprocess
import tarfile
from pathlib import Path

CONFIG = globals().get("CONFIG", {})
ROOT = Path("/tmp/cleany")
OUT = Path("/kaggle/working/train")


def sh(command: str, **kwargs):
    print(f"+ {command}", flush=True)
    return subprocess.run(command, shell=True, check=True, **kwargs)


def main():
    found = glob.glob("/kaggle/input/**/bundle.bin", recursive=True)
    assert found, f"bundle not attached: {glob.glob('/kaggle/input/**', recursive=True)[:30]}"
    digest = hashlib.sha256(Path(found[0]).read_bytes()).hexdigest()
    # A kernel pushed before a new dataset version is processed silently mounts the old one
    assert digest == CONFIG["bundle_sha256"], "the attached bundle is not the uploaded one; launch again later"
    with tarfile.open(found[0]) as tar:
        tar.extractall(ROOT, filter="data")

    sh("nvidia-smi -L; nproc; df -h /kaggle/working | tail -1")
    sh("pip install -q uv")
    python = f"{ROOT}/.venv/bin/python"
    sh(f"uv venv -q --python 3.12 {ROOT}/.venv")
    sh(f"uv pip install -q --python {python} torch==2.11.0 torchvision==0.26.0 "
       "--index-url https://download.pytorch.org/whl/cu128")
    sh(f"uv pip install -q --python {python} {' '.join(CONFIG['packages'])}")
    sh(f"{python} -c 'import torch; assert torch.cuda.is_available(); print(torch.__version__)'")

    args = [f"--output_dir={OUT}/{CONFIG['job']}", *CONFIG["extra_args"]]
    if subprocess.run([python, "-c", "import torchcodec.decoders"], capture_output=True).returncode:
        args.append("--dataset.video_backend=pyav")  # no system FFmpeg for torchcodec

    env = dict(os.environ, CUDA_VISIBLE_DEVICES="0", HF_HOME=f"{ROOT}/hf_cache", HF_HUB_OFFLINE="1",
               HF_DATASETS_CACHE="/tmp/hf_datasets", PYTHONUNBUFFERED="1", TOKENIZERS_PARALLELISM="false",
               JOB_NAME=CONFIG["job"], STEPS=str(CONFIG["steps"]), SAVE_FREQ=str(CONFIG["save_freq"]),
               BATCH_SIZE=str(CONFIG["batch_size"]))
    # Stop before Kaggle's 12 h limit, so the checkpoints saved so far stay in the output
    code = subprocess.run(["timeout", "11h", "bash", f"{ROOT}/scripts/train/{CONFIG.get('script', 'train_act_dino.sh')}", CONFIG.get("dataset", "pick"), *args],
                          env=env, cwd=ROOT).returncode

    # Optimizer states are 0.3 GB each: keep only the newest checkpoint's
    checkpoints = sorted(p for p in (OUT / CONFIG["job"] / "checkpoints").glob("[0-9]*") if p.is_dir())
    for old in checkpoints[:-1]:
        shutil.rmtree(old / "training_state", ignore_errors=True)
    print(f"training exit code {code}; checkpoints: {[p.name for p in checkpoints]}", flush=True)
    assert checkpoints, "no checkpoint was saved"
    assert code in (0, 124), "training failed (124 would be the 11 h time limit)"


main()
