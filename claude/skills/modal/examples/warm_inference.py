"""A model class with a fast cold start, for calls from Python (no HTTP server).

    modal run examples/warm_inference.py::prefetch   # once, on CPU: weights to the Volume
    modal deploy examples/warm_inference.py          # snapshots work only for deployed apps
    python examples/warm_inference.py "your prompt"

What makes it fast, in order of effect: weights on a Volume, one load per container in
@modal.enter, a long enough scaledown_window, many inputs per container, and a memory
snapshot that skips the imports. For an OpenAI-compatible API use vllm_server.py.
"""
import sys

import modal

APP_NAME = "warm-inference"
MODEL_ID = "Qwen/Qwen2.5-3B-Instruct"
MODEL_DIR = "/models/" + MODEL_ID

app = modal.App(APP_NAME)
weights = modal.Volume.from_name("model-weights", create_if_missing=True, version=2)
image = (
    modal.Image.debian_slim(python_version="3.12")
    .uv_pip_install("torch", "transformers", "accelerate", "huggingface_hub")
    .env({"HF_XET_HIGH_PERFORMANCE": "1"})
)

with image.imports():
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer


@app.function(image=image, volumes={"/models": weights}, timeout=60 * 60)
def prefetch():
    from huggingface_hub import snapshot_download

    snapshot_download(MODEL_ID, local_dir=MODEL_DIR)
    weights.commit()


@app.cls(
    image=image,
    gpu="A10",
    volumes={"/models": weights},
    min_containers=0,             # 1 = always warm, and the GPU is billed 24 hours a day
    scaledown_window=300,         # idle seconds before the container stops (also billed)
    startup_timeout=10 * 60,
    enable_memory_snapshot=True,
)
@modal.concurrent(max_inputs=8)
class Model:
    @modal.enter(snap=True)
    def load_to_cpu(self):  # before the snapshot: there is no GPU here
        self.tok = AutoTokenizer.from_pretrained(MODEL_DIR)
        self.model = AutoModelForCausalLM.from_pretrained(MODEL_DIR, dtype=torch.bfloat16)

    @modal.enter(snap=False)
    def to_gpu(self):  # after each restore
        self.model.to("cuda")

    @modal.method()
    def generate(self, prompt: str) -> str:
        ids = self.tok.apply_chat_template(
            [{"role": "user", "content": prompt}],
            add_generation_prompt=True, return_tensors="pt", return_dict=True,
        ).to("cuda")
        out = self.model.generate(**ids, max_new_tokens=128)
        return self.tok.decode(out[0, ids["input_ids"].shape[1]:], skip_special_tokens=True)


if __name__ == "__main__":
    print(modal.Cls.from_name(APP_NAME, "Model")().generate.remote(sys.argv[1]))
