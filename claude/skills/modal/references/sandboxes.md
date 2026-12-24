# Sandboxes: isolated code execution

Use a Sandbox to run model-written or untrusted code, for example in RL environments, coding
evals and graders. Docs: [guide](https://modal.com/docs/guide/sandboxes),
[networking](https://modal.com/docs/guide/sandbox-networking),
[resources and price](https://modal.com/docs/guide/sandbox-resources).

```python
import modal

app = modal.App.lookup("my-sandboxes", create_if_missing=True)
image = modal.Image.debian_slim(python_version="3.12")

sb = modal.Sandbox.create(
    app=app, image=image,
    block_network=True,             # no network at all
    timeout=30 * 60,                # lifetime: default 300 s, maximum 24 h
    idle_timeout=5 * 60,            # stops a forgotten Sandbox
    cpu=(0.5, 4), memory=(512, 4096),  # (request, hard limit); memory in MiB
)
try:
    sb.filesystem.write_text("print(6 * 7)", "/tmp/job.py")
    p = sb.exec("python", "/tmp/job.py", timeout=60)
    print(p.stdout.read(), p.wait())
finally:
    sb.terminate()
```

- **Price:** CPU and memory cost 3x the Function rate, on the larger of request and use. Keep
  requests small; a Sandbox uses more when the machine has room.
- **Always terminate** in `finally`. A cancelled asyncio task can still create its Sandbox, so
  also set `timeout` and `idle_timeout`. Look for leftovers with `modal container list`.
- **Network:** `block_network=True` blocks everything. To allow some hosts use
  `outbound_policy=modal.OutboundPolicy(...)` instead; the two cannot be combined. The older
  `outbound_*_allowlist` arguments are deprecated.
- **Secrets:** code in the Sandbox can read every environment variable. Give it no keys. An
  outbound policy can add a key to HTTPS requests without showing it to the code.
- **Large output:** `exec` output was slow (about 30 KB/s from one machine, October 2026).
  Write big results to a Volume. Send large input in pieces: one big stdin write fails.
- **Capacity:** `create()` waits until the Sandbox is scheduled and can raise
  `ResourceExhaustedError`. Retry with a delay and limit how many you create at once.
- **Preemption:** Sandboxes are not preempted, except those with a GPU.
- **Permissions:** `/root` is readable by other users, and `/var/tmp` has no sticky bit. If the
  code runs as another user, fix both with `chmod` at the start, and keep graders and answers
  out of the Sandbox.
