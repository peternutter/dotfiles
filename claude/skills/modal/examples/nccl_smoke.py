"""Do NCCL and localhost HTTP work between two processes in ONE container?

Run this before you port a stack where a trainer and an inference server share a box and
sync weights over NCCL. Two processes, one GPU each: all_reduce, a 232 MB broadcast (the
size of a LoRA push) and one HTTP request.

    modal run examples/nccl_smoke.py                # two T4s, about 1-2 cents
    modal run examples/nccl_smoke.py --gpu H100:2   # the hardware you will really use

The T4 run proves the mechanics only. NVLink problems (see NCCL_NVLS_ENABLE in
references/training.md) appear only on the real hardware.
"""
import modal

app = modal.App("nccl-smoke")
image = modal.Image.debian_slim(python_version="3.12").uv_pip_install("torch", "numpy")

WORKER = r"""
import http.server, sys, threading, time, urllib.request
import torch, torch.distributed as dist

rank = int(sys.argv[1])
torch.cuda.set_device(rank)
if rank == 1:
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
        def log_message(self, *a): pass
    server = http.server.HTTPServer(("127.0.0.1", 8012), H)
    threading.Thread(target=server.serve_forever, daemon=True).start()

dist.init_process_group("nccl", init_method="tcp://127.0.0.1:29511", rank=rank, world_size=2)
x = torch.ones(8, device="cuda")
dist.all_reduce(x)
assert x[0].item() == 2.0, "all_reduce gave a wrong sum"

payload = torch.full((232 * 1024 * 1024 // 4,), float(rank == 0), device="cuda")
torch.cuda.synchronize(); start = time.time()
dist.broadcast(payload, src=0)
torch.cuda.synchronize(); seconds = time.time() - start
assert payload.min().item() == 1.0, "broadcast did not arrive"

if rank == 0:
    assert urllib.request.urlopen("http://127.0.0.1:8012", timeout=5).read() == b"ok"
    print(f"OK {torch.cuda.get_device_name(0)} broadcast_232MB={seconds:.3f}s nccl={torch.cuda.nccl.version()}")
dist.barrier()
dist.destroy_process_group()
"""


@app.function(image=image, timeout=600)
def smoke() -> str:
    import os
    import subprocess

    env = {**os.environ, "NCCL_SOCKET_IFNAME": "lo", "NCCL_DEBUG": "WARN"}
    procs = [subprocess.Popen(["python", "-c", WORKER, str(rank)], env=env, text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT) for rank in (0, 1)]
    outs = [p.communicate(timeout=300)[0] for p in procs]
    if any(p.returncode for p in procs):
        raise RuntimeError("\n".join(f"--- rank {i}\n{out}" for i, out in enumerate(outs)))
    return outs[0]


@app.local_entrypoint()
def main(gpu: str = "T4:2"):
    print(smoke.with_options(gpu=gpu).remote())
