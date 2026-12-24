"""OpenAI-compatible vLLM server that scales to zero (needs client >= 1.5.1).

    modal run examples/vllm_server.py::prefetch          # once, CPU: weights to the Volume
    modal run examples/vllm_server.py::check_toolchain   # after each image change, CPU
    modal deploy examples/vllm_server.py                 # prints the URL (*.modal.direct)
    modal app stop vllm-server --yes                     # when the work is done

Requests need a proxy token (`modal workspace proxy-tokens create`). The joined value is a
normal OpenAI key:

    OPENAI_BASE_URL=<url>/v1   OPENAI_API_KEY=wk-<id>.ws-<secret>

A Server has no request queue. With no container ready it answers 503, and that request
starts the container. So clients must poll <url>/health until it returns 200.
See references/serving.md in this skill's directory.
"""
import modal

MODEL_ID = "Qwen/Qwen2.5-7B-Instruct"
MAX_SEQS = 32
MINUTES = 60

app = modal.App("vllm-server")
hf_cache = modal.Volume.from_name("hf-cache", create_if_missing=True, version=2)
compile_cache = modal.Volume.from_name("vllm-compile-cache", create_if_missing=True, version=2)

# The -devel image has nvcc. On debian_slim, flashinfer's runtime compile kills the engine.
image = (
    modal.Image.from_registry("nvidia/cuda:13.0.3-devel-ubuntu24.04", add_python="3.12")
    .entrypoint([])
    .uv_pip_install("vllm==0.35.0")
    .env({
        "HF_HOME": "/cache/hf",
        "HF_XET_HIGH_PERFORMANCE": "1",
        # Compiled files go to a Volume, so only the first boot pays for them.
        "VLLM_CACHE_ROOT": "/cache/compile/vllm",
        "TORCHINDUCTOR_CACHE_DIR": "/cache/compile/inductor",
        "TRITON_CACHE_DIR": "/cache/compile/triton",
        "FLASHINFER_WORKSPACE_BASE": "/cache/compile",
    })
)


@app.function(image=image, volumes={"/cache/hf": hf_cache}, timeout=60 * MINUTES)
def prefetch():
    """Download on a cheap CPU container. A GPU must not wait for a download."""
    from huggingface_hub import snapshot_download

    snapshot_download(MODEL_ID)
    hf_cache.commit()


@app.function(image=image, timeout=10 * MINUTES)
def check_toolchain():
    """Find a broken image on CPU, before a GPU boot pays for it."""
    import subprocess

    subprocess.run(["nvcc", "--version"], check=True)
    subprocess.run(["vllm", "--version"], check=True)


@app.server(
    image=image,
    gpu="A10",
    volumes={"/cache/hf": hf_cache, "/cache/compile": compile_cache},
    port=8000,
    startup_timeout=20 * MINUTES,   # must cover the whole cold start; the default is 30 s
    scaledown_window=10 * MINUTES,  # idle time before scale to zero (billed)
    routing_region="us-east",       # where the proxy runs; the GPU is not pinned
)
class Server:
    @modal.enter()
    def start(self):
        import subprocess

        self.process = subprocess.Popen([
            "vllm", "serve", MODEL_ID,
            "--host", "0.0.0.0", "--port", "8000",
            "--served-model-name", MODEL_ID,           # must equal the client's model name
            "--max-num-seqs", str(MAX_SEQS),
            "--max-model-len", "16384",                # prompt + max_tokens, else HTTP 400
            "--safetensors-load-strategy", "prefetch",  # vLLM does not see the Volume as network
        ])

    @modal.exit()
    def stop(self):
        self.process.terminate()
