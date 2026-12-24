"""Small Modal helpers that do not need a `modal.App`: Volume transfer and cost.

Usage from any directory:
    import sys; sys.path.insert(0, "<this skill's directory>")
    from modal_helpers import push_lora, pull_lora, estimate_cost

They wrap the `modal` CLI, so they work on every machine that has the client and
credentials (~/.modal.toml, or MODAL_TOKEN_ID + MODAL_TOKEN_SECRET). A failed command
raises RuntimeError. Transfers overwrite existing files; pass force=False to get an error.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path, PurePosixPath

_PRICING_PATH = Path(__file__).resolve().parent / "references" / "pricing.json"

LORA_VOLUME = "lora-weights"  # default Volume: one subdirectory per adapter


def _run(cmd: list[str], capture: bool = False) -> str:
    r = subprocess.run(cmd, text=True, capture_output=capture)
    if r.returncode != 0:
        err = (r.stderr or r.stdout or "").strip() if capture else ""
        raise RuntimeError(f"`{' '.join(cmd)}` failed (exit {r.returncode})\n{err}")
    return r.stdout if capture else ""


def check_auth() -> str:
    """Return workspace and user of the active token. Raises without a valid login.

    `modal profile current` is not a check: it prints a name even without credentials.
    """
    return _run(["modal", "token", "info"], capture=True).strip()


# --- Volume <-> local ----------------------------------------------------------

def ensure_volume(volume: str, version: int | None = 2) -> None:
    """Create the Volume if it does not exist. Version 2 is Modal's advice for new ones."""
    cmd = ["modal", "volume", "create", volume]
    if version is not None:
        cmd += ["--version", str(version)]
    try:
        _run(cmd, capture=True)
    except RuntimeError as e:
        if "already exists" not in str(e).lower():
            raise


def put(volume: str, local: str | Path, remote: str, force: bool = True) -> None:
    """Upload a file or a directory so that it lands exactly AT `remote`."""
    if remote != "/" and remote.endswith("/"):
        raise ValueError("a trailing '/' makes the CLI append the local name; give the full remote path")
    _run(["modal", "volume", "put", volume, str(local), remote] + (["--force"] if force else []))


def get(volume: str, remote: str, local: str | Path, force: bool = True) -> None:
    """Download a file or a directory so that it lands exactly AT `local`.

    The CLI puts the remote item INSIDE an existing destination directory. When the
    destination does not exist, clients before 1.7.1 wrote every file to one path. So
    pass the existing parent, which behaves the same in all versions. This needs equal
    names on both sides.
    """
    local = Path(local).resolve()
    name = PurePosixPath(remote).name
    if name and name != local.name:
        raise ValueError(f"remote name {name!r} and local name {local.name!r} must be equal")
    dest = local.parent if name else local  # "/" has no name: its contents land in `local`
    dest.mkdir(parents=True, exist_ok=True)
    _run(["modal", "volume", "get", volume, remote, str(dest)] + (["--force"] if force else []))


def ls(volume: str, path: str = "/") -> str:
    return _run(["modal", "volume", "ls", volume, path], capture=True)


def push_lora(adapter_dir: str | Path, name: str | None = None,
              volume: str = LORA_VOLUME, force: bool = True) -> str:
    """Upload an adapter directory to `/<name>` on the Volume. Returns the remote path."""
    remote = f"/{name or Path(adapter_dir).resolve().name}"
    ensure_volume(volume)
    put(volume, adapter_dir, remote, force=force)
    return remote


def pull_lora(name: str, dest_dir: str | Path, volume: str = LORA_VOLUME, force: bool = True) -> Path:
    """Download the adapter `/<name>` to `<dest_dir>/<name>`. Returns the local path."""
    dest = Path(dest_dir) / name
    get(volume, f"/{name}", dest, force=force)
    return dest


# --- cost ------------------------------------------------------------------------

def load_pricing() -> dict:
    return json.loads(_PRICING_PATH.read_text())


def estimate_cost(gpu: str | None, hours: float, count: int = 1, n_cpu: float = 0.0,
                  mem_gb: float = 0.0, sandbox: bool = False) -> float:
    """Estimate dollars for `count` containers that run `hours` each.

    `gpu` is the Modal string ("H100", "A100-80GB:2") or None. `n_cpu` is physical cores.
    CPU and memory are billed too: without real numbers, add about 30% to the GPU cost.
    """
    p = load_pricing()
    total = 0.0
    if gpu:
        name, _, n = gpu.partition(":")
        name = name.rstrip("!+")
        if name not in p["gpu_per_hour"]:
            raise KeyError(f"unknown gpu {name!r}; known: {sorted(p['gpu_per_hour'])}")
        total += p["gpu_per_hour"][name] * int(n or 1)
    rates = p["sandbox"] if sandbox else p
    total += rates["cpu_per_core_hour"] * n_cpu + rates["memory_per_gib_hour"] * mem_gb
    return total * hours * count


def workspace_spend(period: str = "today") -> str:
    """Billing rows as JSON for the WHOLE workspace, other members included.

    Filter on app, environment or tag before you call it your own spend. The newest hour
    can be missing.
    """
    return _run(["modal", "billing", "report", "--for", period, "--json"], capture=True)


def running() -> str:
    """Containers that are live, and billed, right now."""
    return _run(["modal", "container", "list"], capture=True)
