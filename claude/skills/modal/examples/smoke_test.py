"""Smallest GPU job: proves login, image build, GPU scheduling and the call path.

    modal run examples/smoke_test.py

Prints nvidia-smi from the container. Uses one T4 for about a minute (about 1 cent).
"""
import modal

app = modal.App("smoke-test")
image = modal.Image.debian_slim(python_version="3.12")


@app.function(gpu="T4", image=image, timeout=120)
def gpu_check() -> str:
    import subprocess

    return subprocess.run(["nvidia-smi"], capture_output=True, text=True, check=True).stdout


@app.local_entrypoint()
def main():
    print(gpu_check.remote())
