"""Fan out N configs over N containers, in a way that survives a dead client.

    modal run --detach examples/sweep.py        # start; writes sweep_calls.json
    python examples/sweep.py sweep_calls.json   # collect; run it again until all are done

Why .spawn() and not .map(): .map() and .remote() calls are cancelled within two minutes
after the client disconnects, also with --detach. Spawned calls keep running, and Modal
stores their results for 7 days. For a short sweep that you watch, this is simpler:

    for r in run_arm.starmap(work, order_outputs=False, return_exceptions=True): ...

return_exceptions=True matters there: without it, one failed arm raises in the client and
stops the rest.
"""
import json
import sys
from itertools import product
from pathlib import Path

import modal

app = modal.App("sweep")
image = modal.Image.debian_slim(python_version="3.12").uv_pip_install("torch", "transformers", "peft")
results = modal.Volume.from_name("sweep-results", create_if_missing=True, version=2)

CONFIGS = [{"lr": lr, "rank": rank} for lr, rank in product([1e-4, 3e-4], [8, 16, 32])]


@app.function(
    image=image,
    gpu="A10",
    volumes={"/results": results},
    max_containers=8,  # budget cap: at most 8 GPUs at once
    timeout=60 * 60,   # the default is 300 s
    retries=0,         # raise it only if a rerun of the same arm is safe
)
def run_arm(idx: int, config: dict) -> dict:
    out = {"idx": idx, "config": config, "metric": 0.0}  # replace with the real work
    Path(f"/results/arm{idx}.json").write_text(json.dumps(out))
    results.commit()  # the arm stores its own output; the return value is a convenience
    return out


@app.local_entrypoint()
def main(manifest: str = "sweep_calls.json"):
    calls = [{"config": c, "call_id": run_arm.spawn(i, c).object_id} for i, c in enumerate(CONFIGS)]
    Path(manifest).write_text(json.dumps({"app_id": app.app_id, "calls": calls}, indent=2))
    print(f"{len(calls)} arms started in {app.app_id}; call ids in {manifest}")


def collect(manifest: str) -> None:
    for call in json.loads(Path(manifest).read_text())["calls"]:
        try:
            print("done   ", modal.FunctionCall.from_id(call["call_id"]).get(timeout=0))
        except TimeoutError:
            print("running", call["config"])
        except Exception as e:  # the arm's own exception is raised here
            print("FAILED ", call["config"], repr(e))


if __name__ == "__main__":
    collect(sys.argv[1])
