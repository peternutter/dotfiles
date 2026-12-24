"""Does a LoRA run fit on ONE card, and what does a step cost? Go from cheap to expensive.

    M=allenai/Olmo-3.1-32B-Instruct
    modal run examples/fit_probe.py::prefetch --model $M           # CPU: download once
    modal run examples/fit_probe.py --gpu B200 --stage torch       # does torch run on it?
    modal run examples/fit_probe.py --gpu B200 --stage fit --model $M --grad-ckpt
    modal run examples/fit_probe.py --gpu B300 --stage fit --model $M

`fit` prints peak memory and seconds per step on random tokens. Dollars per step =
seconds * hourly price / 3600. The card with the higher hourly price is often cheaper per
step. For a gated model add secrets=[modal.Secret.from_name("...")] with HF_TOKEN.
"""
import modal

app = modal.App("fit-probe")
hf_cache = modal.Volume.from_name("hf-cache", create_if_missing=True, version=2)
image = (
    modal.Image.debian_slim(python_version="3.12")
    .uv_pip_install("torch", "transformers", "peft", "accelerate")
    .env({"HF_HOME": "/cache/hf", "HF_XET_HIGH_PERFORMANCE": "1"})
)
HOUR = 60 * 60


@app.function(image=image, volumes={"/cache/hf": hf_cache}, cpu=4, timeout=2 * HOUR)
def prefetch(model: str):
    from huggingface_hub import snapshot_download

    snapshot_download(model, ignore_patterns=["*.pt", "*.pth", "original/*"])
    hf_cache.commit()


@app.function(image=image, volumes={"/cache/hf": hf_cache}, timeout=HOUR)
def torch_check() -> str:
    """Fails if this torch build has no kernels for the card (new GPU generations)."""
    import torch

    x = torch.randn(4096, 4096, device="cuda", dtype=torch.bfloat16)
    (x @ x).sum().item()
    major, minor = torch.cuda.get_device_capability(0)
    return f"{torch.cuda.get_device_name(0)} sm_{major}{minor} torch={torch.__version__}"


@app.function(image=image, volumes={"/cache/hf": hf_cache}, timeout=HOUR)
def fit(model: str, steps: int, seq_len: int, rank: int, grad_ckpt: bool) -> str:
    import time

    import torch
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModelForCausalLM

    net = AutoModelForCausalLM.from_pretrained(
        model, dtype=torch.bfloat16, device_map={"": 0}, attn_implementation="sdpa")
    if grad_ckpt:
        net.gradient_checkpointing_enable()
        net.enable_input_require_grads()  # with frozen embeddings, no gradient flows without it
        net.config.use_cache = False
    net = get_peft_model(net, LoraConfig(r=rank, lora_alpha=2 * rank, target_modules="all-linear"))
    net.train()
    weights_gb = torch.cuda.memory_allocated() / 1e9

    opt = torch.optim.AdamW((p for p in net.parameters() if p.requires_grad), lr=1e-4)
    times = []
    for _ in range(steps):
        start = time.time()
        ids = torch.randint(0, net.config.vocab_size, (1, seq_len), device="cuda")
        net(input_ids=ids, labels=ids).loss.backward()
        opt.step()
        opt.zero_grad(set_to_none=True)
        torch.cuda.synchronize()
        times.append(time.time() - start)
    warm = sum(times[1:]) / len(times[1:])  # the first step includes allocation
    return (f"weights={weights_gb:.0f}GB peak={torch.cuda.max_memory_allocated() / 1e9:.0f}GB "
            f"step={warm:.2f}s first_step={times[0]:.2f}s "
            f"(seq={seq_len} batch=1 r={rank} grad_ckpt={grad_ckpt})")


@app.local_entrypoint()
def main(gpu: str, stage: str = "torch", model: str = "", steps: int = 5,
         seq_len: int = 4096, rank: int = 64, grad_ckpt: bool = False):
    if stage == "torch":
        print(gpu, torch_check.with_options(gpu=gpu).remote())
    elif stage == "fit" and model and steps >= 2:
        print(gpu, fit.with_options(gpu=gpu).remote(model, steps, seq_len, rank, grad_ckpt))
    else:
        raise SystemExit("--stage torch, or --stage fit with --model and --steps >= 2")
