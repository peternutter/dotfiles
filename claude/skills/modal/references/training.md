# Training on Modal

Long training belongs on RunPod (see SKILL.md). Use this file for short training, for many
seeds in parallel, or when RunPod has no stock.

## A run that survives preemption and the 24-hour limit

From the [long-training example](https://modal.com/docs/examples/long-training):

```python
@app.function(
    gpu="H200",
    volumes={"/ckpt": vol},
    timeout=24 * 60 * 60,                                     # maximum per attempt
    retries=modal.Retries(initial_delay=0.0, max_retries=10),  # 10 is the maximum
    single_use_containers=True,                               # each retry gets a clean container
)
def train(run: str):
    # load the newest checkpoint in /ckpt/<run> if there is one, then continue
    ...
```

Start it with `modal run --detach app.py::train --run r1`. The CLI spawns the call, so it
survives the client. In your own code use `.spawn()`; `.remote()` calls expire after 24 hours.

- Retries without a resume path train from zero up to 10 times. Test the resume first: stop
  a debug run and start it again.
- Commit after each checkpoint. Do not commit or reload while another thread reads the Volume.
- `nonpreemptible=True` does not work for GPU Functions.
- Print a heartbeat in silent phases (tokenizing, compiling, saving) and stop the run when it
  is missing. A silent hang bills like real work.

## Does it fit on one card?

One card per seed is the simplest setup: no ZeRO, no NCCL. Measure with
`examples/fit_probe.py`. Result for a 32B model, LoRA r=64 on all layers, sequence 4096, batch 1
(step times measured July 2026, prices of 2026-12-24):

| Card | Gradient checkpointing | Peak memory | Step | $/step |
|---|---|---|---|---|
| B300 (288 GB) | off | 211 GB | 1.32 s | 0.0033 |
| B200 (180 GB) | on, required | 80 GB | 1.97 s | 0.0041 |
| B200 (180 GB) | off | out of memory | | |

So B300 costs more per hour but about 20% less per step. One 80 GB card cannot do it: the
weights alone take 67 GB.

## Blackwell cards (B200 = sm_100, B300 = sm_103)

- Modal asks for CUDA 13.1 or newer on B300. Torch 2.13 with CUDA 13.0 did run there in July
  2026, but check your build first: `fit_probe.py --stage torch`.
- Use SDPA attention. The FlashAttention 2.8.3 wheel that we tested had only sm_90 (Hopper)
  kernels and failed with "no kernel image is available for execution on the device". Check a
  wheel with `cuobjdump --list-elf`. FlashAttention for Blackwell is `flash-attn-4`, still
  beta in December 2026.

## Multi-GPU

- `gpu="H200:8"` gives up to 8 cards in one container (A10: 4). More than 2 often waits longer.
- `examples/nccl_smoke.py` tests NCCL between two processes for a few cents.
- If NCCL init fails on NVLink machines, set `NCCL_NVLS_ENABLE=0`.
- Several machines: [`@modal.clustered`](https://modal.com/docs/guide/multi-node-clusters).

## Image builds

- Compiling CUDA extensions: set `MAX_JOBS=4`. More parallel `nvcc` jobs ran out of memory.
- To copy an environment that works elsewhere, install its full pinned list with
  `.uv_pip_install(requirements=["requirements.txt"], extra_options="--no-deps")`.
