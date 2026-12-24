# Serving models on Modal

Start from `examples/vllm_server.py` in this skill's directory. Docs:
[Servers](https://modal.com/docs/guide/servers),
[vLLM example](https://modal.com/docs/examples/llm_inference),
[cold start](https://modal.com/docs/guide/cold-start).

## Which primitive

| Need | Use |
|---|---|
| OpenAI-compatible API, vLLM or SGLang | `@app.server()` (client 1.5.1 or newer) |
| Calls from Python, no HTTP | `@app.cls()` with `@modal.method()`, see `examples/warm_inference.py` |
| Batch job that serves itself | start vLLM as a subprocess inside an `@app.function` |
| A standard open model, no custom code | [Endpoints](https://modal.com/docs/guide/endpoints), or Model APIs (pay per token) |

`@app.server` compared with the older `@app.function` + `@modal.web_server`:

- A proxy token is required by default. Create one with `modal workspace proxy-tokens create`
  and send `Authorization: Bearer wk-<id>.ws-<secret>`. This works as an OpenAI API key.
- There is no request queue. With no ready container the answer is 503, and that request
  starts a container. Poll `/health` until 200, then send work. Modal does not retry requests.
- There is no 150-second limit. Web Functions cut a request at 150 s and answer with a 303
  redirect; many POST clients lose the result.
- `startup_timeout` is 30 s by default. Set it above the whole cold start.
- Leave `target_concurrency` unset for exactly one container. Set it to scale out.
- The class cannot have `@modal.method()` or web decorators.

## Cold start, largest effect first

1. Weights on a Volume, downloaded by a CPU function. Never at GPU boot.
2. vLLM: `--safetensors-load-strategy prefetch`. vLLM does this by itself only on file
   systems that it knows as network storage, and a Volume is not one of them.
3. Very large weights: copy from the Volume to container disk with about 24 threads
   (1.9 GiB/s, against 250 MB/s with one thread). Set `ephemeral_disk` if you need more than
   512 GiB.
4. Compile caches on a Volume (`VLLM_CACHE_ROOT`, `TORCHINDUCTOR_CACHE_DIR`,
   `TRITON_CACHE_DIR`, `FLASHINFER_WORKSPACE_BASE`). Mount it on a new path such as
   `/cache/compile`. A mount on `/root/.cache` fails when the image has files there.
5. `scaledown_window` long enough to cover the gaps between requests.
6. Memory snapshots, for deployed apps only. A CPU snapshot skips imports, and there is no GPU
   in `@modal.enter(snap=True)`. GPU snapshots are alpha
   (`experimental_options={"enable_gpu_snapshot": True}`).

Measured with a 32B model on one H200: first boot 4.5 min, later boots 2.5 to 3 min. Keep CUDA
graphs on. `--enforce-eager` boots faster but generates slower.

A `startup_timeout` that is too short starts a billing loop: Modal marks the container as
failed, starts a new one, and that one fails too. Without prefetch, 20 minutes was too short for
a first boot with 60 GB of weights.

## Image

- `nvidia/cuda:<version>-devel-ubuntu24.04`, `add_python="3.12"`, `.entrypoint([])`.
  `debian_slim` has no `nvcc`, so flashinfer's runtime compile stops the engine with "Could not
  find nvcc".
- Match the CUDA major version of the base image to the torch build that vLLM pins.
- Pin vLLM. Run `check_toolchain` on CPU after each image change.

## GPU choice

Serving is limited by KV cache, not by weights alone. Compute weights + KV cache for
`max-num-seqs` x context length.

- About 32B in bf16: one H200 is the cheapest card that has room.
- 70B in bf16 has about 133 GiB of weights. An H200 has too little room left for the KV cache;
  use a B200.
- B300 memory helps training more than serving.

## LoRA hot-swap

One base model, adapters loaded at run time:

- Set `VLLM_ALLOW_RUNTIME_LORA_UPDATING=1` and `--enable-lora --max-lora-rank <r>`. Then POST
  `{"lora_name": ..., "lora_path": ...}` to `/v1/load_lora_adapter`.
- Use exactly ONE container. A load request reaches one container only; the others answer 404
  for that adapter. For N arms in parallel, deploy N apps with different names.
- An adapter that you upload after the start is invisible until `vol.reload()` runs inside the
  container. Put a small proxy in front of vLLM with a route that calls it, or restart.
- This endpoint loads any path that the caller sends. Keep authentication on.

## Client errors

- 404 for the model: `--served-model-name` must equal the client's model name exactly.
- 400: prompt + `max_tokens` is larger than `--max-model-len`.
- Health check is green but the model is wrong: a reused warm container still runs the old
  server. Check that the port is free before you start a server inside a Function, and check
  the name in `/v1/models`.
- The client retries for hours: the engine died while the HTTP process lived. Stop the job
  after a fixed time without progress. Kill the whole process group, `VLLM::EngineCore`
  included, before you start a second GPU phase in the same container.
