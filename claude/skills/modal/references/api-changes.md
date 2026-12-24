# Modal API changes

Up to client 1.7.1 (2026-12-16). Full list: `modal changelog`, or
[release notes](https://modal.com/docs/sdk/py/releases).

## Old names. Do not write them

| Old | Current |
|---|---|
| `keep_warm` | `min_containers` |
| `concurrency_limit` | `max_containers` |
| `container_idle_timeout` | `scaledown_window` |
| `allow_concurrent_inputs=N` | `@modal.concurrent(max_inputs=N)` |
| `@modal.web_endpoint` | `@modal.fastapi_endpoint` |
| `Function.lookup()`, `Volume.lookup()` | `.from_name()` |
| `__init__` in an `@app.cls()` class | `modal.parameter()` and `@modal.enter()` |
| `@modal.build` | `Image.run_function`, or download to a Volume |
| `modal.NetworkFileSystem`, `modal nfs` | `modal.Volume` |
| `.update_autoscaler()` | `.autoscaler.update()` |
| `outbound_cidr_allowlist`, `outbound_domain_allowlist` | `outbound_policy=modal.OutboundPolicy(...)` |
| `Sandbox.open / ls / mkdir / rm / watch` | `sandbox.filesystem.*` |
| `Function.remote_gen()` | a Server, or a Queue |
| `gpu="A10G"` | `gpu="A10"` |
| `HF_HUB_ENABLE_HF_TRANSFER=1` | `HF_XET_HIGH_PERFORMANCE=1` |

## What breaks older code

| Client | Change |
|---|---|
| 1.7.1 | `modal volume get` into a path that does not exist creates it and puts the contents there. Before, all files went to one path. |
| 1.7.0 | Python 3.10 images and Image Builder versions up to 2024.10 no longer work. Set a newer builder version in the workspace or environment settings. Network File Systems are gone. The client needs Python 3.11. |
| 1.6.0 | `__init__` in an `@app.cls()` class is an error. `Sandbox.create()` waits for scheduling. Old Sandbox file methods are gone. |
| 1.4.0 | `modal app logs` and `modal container logs` do not follow by default. Use `-f`. |

Network egress is billed since 2026-10-01: $0.04/GiB above the free amount per month (1 TiB on
Starter, 10 TiB on Team). [Volume traffic does not count](https://modal.com/docs/guide/network-egress-billing).

## New and useful

- `@app.server()` (1.5.1): low-latency HTTP servers, with authentication by default.
- `Function.with_options(gpu=..., timeout=...)` (1.4.3): change resources per call. You no
  longer need one function per GPU type.
- `gpu=[...]` fallback lists, now also for Sandboxes (1.7.0).
- Volumes v2: `modal volume create --version 2`, or `from_name(..., version=2)`. Asking for
  version 2 on an existing v1 Volume is an error. In v2, `sync /mount` in a shell commits.
- `vol.with_mount_options(read_only=True, sub_path="/x")`: mount one folder, read-only.
- `modal billing rates`, `modal app stats`, `modal function metrics`, `modal container exec`,
  `modal workspace proxy-tokens`, `modal endpoint`, `modal server deploy --image ...`.
