---
name: modal
description: Run compute on Modal (serverless GPUs, CPU containers and Sandboxes). Use for parallel sweeps and eval fan-outs, scale-to-zero vLLM servers, isolated code execution, moving weights to or from Modal Volumes, Modal cost questions, cold starts, and for deciding between Modal and RunPod. Includes helper scripts, examples and a searchable local copy of the Modal docs. For managing RunPod pods use the runpod skill.
---

# Modal

Checked against client 1.7.1 and the live docs on 2026-12-24. The API changes every few
weeks. Do not write Modal code from memory: use the lookup section below.

Paths here are relative to this skill's directory. The scripts find their own files, so call
them by full path from your project directory.

## Modal or RunPod

| Work | Use |
|---|---|
| Many short independent jobs: evals, sweeps, data generation | Modal, one container per job |
| Isolated execution of untrusted or model-written code | Modal Sandbox (CPU, no network) |
| A model server with gaps between uses | Modal Server, scales to zero |
| Long training, or a GPU that is busy for many hours | RunPod |
| Interactive work: SSH, debugging, one machine that keeps its state | RunPod |
| The Modal credit is used up, or RunPod has no stock | the other one |

Why: Modal bills by the second, starts N containers with one call and stops by itself. But a
steady GPU costs more there. One workload that ran on both (November 2026) was about 19%
cheaper on RunPod, and Modal raised its large-GPU prices after that. Modal can also preempt
GPU Functions, and one attempt runs for at most 24 hours.

## Setup and first run

```bash
uv tool install modal        # needs Python >= 3.11; or `uv add modal` in the project
modal token info             # fails without a login. New machine: `modal token new`
modal run <this skill's directory>/examples/smoke_test.py    # T4, about 1 cent
```

- Without a browser: set `MODAL_TOKEN_ID` and `MODAL_TOKEN_SECRET`. `modal profile current` is
  not a login check: it prints `default` and exits 0 without credentials.
- A workspace can have several environments. If a command asks for one, pass `-e <env>` or
  set `MODAL_ENVIRONMENT`.
- The workspace can be shared. Stop or delete only apps and Volumes that you created.
- API keys for the container: `sync_secret.sh <secret> HF_TOKEN WANDB_API_KEY` copies them
  from `.env`. In code: `secrets=[modal.Secret.from_name("<secret>")]`.

## Launch and watch

`modal run` is only a client. Without `--detach`, the app stops when the client exits. Even
with `--detach`, `.remote()` and `.map()` calls in a local entrypoint are cancelled within two
minutes after the client disappears. `.spawn()` and `.spawn_map()` calls survive, and so does
`modal run --detach app.py::fn`.

| Need | Command |
|---|---|
| One long job in a tmux window, with a log file | `modal_launch.sh <name> app.py::fn [args]` |
| Many jobs, one log each, no tmux | `modal_batch.sh <sweep> <jobs-file>` |
| State of all jobs in a sweep | `modal_status.sh <sweep> [--watch]` |
| Follow logs (plain `modal app logs` exits after 100 lines) | `modal_tail.sh <app-id>` |
| Search old logs | `modal app logs <app-id> --since 2h --search "Error"` |
| What is running, and billed, now | `modal container list`, `modal app list` |
| Stop | `modal app stop <app-id> --yes` |

- Run one debug job first. Start the others when it is past its first steps.
- For a sweep that must survive, copy `examples/sweep.py`: it spawns the arms, saves the
  call ids and collects later. Modal keeps results for 7 days.
- Limit the budget with `max_containers=N`. Set `retries=0` for a job that is not safe to
  repeat. With `.map()`, pass `return_exceptions=True`, or one failed arm stops the rest.
- Choose the GPU at call time with `fn.with_options(gpu="H200").remote(...)`.

## Do not lose data

The container disk is deleted when the container stops. Before each run, answer: where does
the output land, when is it committed, and how do I get it back?

1. Write below a mounted Volume path. A wrong path writes to the container disk without an
   error.
2. Call `vol.commit()` after each checkpoint or arm. Modal also commits every few seconds and
   at shutdown, but only your own commit gives a known good state.
3. Other running containers see new files only after `vol.reload()`. That fails with "volume
   busy" while files on the Volume are open.
4. Never write the same file from two containers. The last commit wins without a warning.
5. Copy results off Modal. Volumes are a cache, not an archive: keep final weights in a
   private Hugging Face repo or on your own disk, then delete them from the Volume.

## Volumes and weights

```bash
modal volume create NAME --version 2     # v2 is the advice for new Volumes; the default is v1
modal volume put NAME ./run42 /run42     # directories work; a remote path ending in / appends the name
modal volume get NAME /run42 .           # into an EXISTING directory -> ./run42
python3 sync_store.py --root data --volume NAME push|pull <path>...  # same relative path on both sides
```

- `modal volume get` into a directory that does not exist changed in 1.7.1. The scripts here
  avoid the difference. In Python use `push_lora` and `pull_lora` from `modal_helpers.py`.
- v1 slows down above 50,000 files and stops at 500,000. v2 has no file limit and accepts
  hundreds of writers. There is no upgrade: create a new Volume and copy.
- Download weights once on a CPU container, then commit. Never on a waiting GPU.
- One thread reads a Volume at about 250 MB/s; about 24 threads reached 1.9 GiB/s. For large
  weights, copy to local disk with a thread pool first.

## Images

- Pin `python_version` and package versions. Python 3.10 images no longer work.
- vLLM compiles at run time and needs `nvcc`: start from
  `nvidia/cuda:<version>-devel-ubuntu24.04` with `add_python=` and `.entrypoint([])`.
- Prove a new image on CPU first (import, `nvcc --version`). A broken image on a GPU bills
  for each retry.
- `add_local_dir` fails the build if a file changes during the upload. Mount only the
  folders you need, and use `ignore=`. Put mounts without `copy=True` last.

## GPUs and cost

$/hour on 2026-12-24: B300 8.99, B200 7.49, H200 4.99, H100 4.29, RTX-PRO-6000 3.39,
A100-80GB 2.69, A100-40GB 2.19, L40S 1.99, A10 0.99, L4 0.74, T4 0.54. All rates are in
`references/pricing.json`; the live list is `modal billing rates`.

```python
from modal_helpers import estimate_cost      # add this skill's directory to sys.path
estimate_cost("H100", hours=0.5, count=8)    # GPU only: add about 30% for CPU and memory
```

- CPU and memory are billed on the larger of request and use. Sandbox CPU and memory cost 3x
  the Function rate. Pinning a region costs 1.15x to 1.75x.
- Idle time in `scaledown_window` is billed. `min_containers=1` bills all day.
- `gpu="H100"` can give you an H200 at the H100 price. Use `"H100!"` for benchmarks.
  `gpu=["H100", "A100-80GB"]` is a fallback list. B300 needs CUDA 13.1 or newer.
- The client does not check GPU names. A typo fails only at launch.
- `modal billing report --for today --json` covers the whole workspace, not only you. Filter by
  app, or tag with `modal.App(name, tags={...})` and use `--tag-names`. The last hour is missing.

## Traps

- `timeout` is 300 s by default and 24 h at most. `startup_timeout` is separate: if a cold
  start takes longer, Modal kills the container and starts again, and you pay each time.
- All GPU Functions can be preempted. A long job needs checkpoints, `modal.Retries` and a
  resume path (`references/training.md`).
- Put a watchdog on GPU jobs. A dead vLLM engine or a silent hang keeps billing: stop the
  whole process group when there is no progress.
- `@app.server` answers 503 until a container is ready. Poll `/health` before you send work.
- Web Functions (`web_server`, `asgi_app`, `fastapi_endpoint`) are public by default and cut
  each request at 150 s with a redirect that breaks POST clients. Use `@app.server` for LLMs.
- `spawn_map` returns nothing. Use a `.spawn()` loop when you need results.

## References and lookup

Read the file that matches the task:

- `references/serving.md`: vLLM server, LoRA hot-swap, cold start, GPU choice for serving
- `references/training.md`: long runs, preemption, fit on one card, Blackwell, multi-GPU
- `references/sandboxes.md`: isolated code execution and its limits
- `references/api-changes.md`: old names and breaking changes, by client version
- `examples/`: `smoke_test`, `sweep`, `vllm_server`, `warm_inference`, `fit_probe`, `nccl_smoke`

For an API question, search the local docs. Do not load them whole (60,000 lines):

```bash
grep -in "volume" references/section-map.txt          # prints <line>:<heading>
sed -n '14350,14430p' references/modal-docs-full.txt   # read from that line on
```

Each docs page also exists as Markdown: add `.md` to its URL. For changes after this file,
upgrade the client and run `modal changelog --since 1.7.1`. `refresh.sh` updates the local docs
and prints live prices. `modal skills show` prints the agent guide that ships with the client.
