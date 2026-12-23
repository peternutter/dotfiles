#!/usr/bin/env python3
"""Small Runpod REST API v2 helper. Standard library only, Python 3.9+.

Commands are read-only unless they require --yes.
The API key comes from RUNPOD_API_KEY, or from an env file. It is never printed.
"""

from __future__ import annotations

import argparse
import json
import os
import shlex
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


API_BASE = "https://api.runpod.io/v2"
SECRET_MARKERS = ("API_KEY", "APIKEY", "TOKEN", "SECRET", "PASSWORD", "AUTH")


class NetworkError(Exception):
    pass


def load_api_key(env_file: str | None) -> None:
    """Read only RUNPOD_API_KEY, so other secrets in the file stay out of this process."""
    if os.environ.get("RUNPOD_API_KEY"):
        return
    for path in [env_file] if env_file else [".env", "~/.env"]:
        env_path = Path(path).expanduser()
        if not env_path.is_file():
            continue
        for raw in env_path.read_text().splitlines():
            line = raw.strip()
            if line.startswith("export "):
                line = line[len("export "):].lstrip()
            name, _, value = line.partition("=")
            if name.strip() == "RUNPOD_API_KEY" and value.strip():
                os.environ["RUNPOD_API_KEY"] = value.strip().strip("\"'")
                return


def api_key() -> str:
    key = os.environ.get("RUNPOD_API_KEY")
    if not key:
        raise SystemExit("RUNPOD_API_KEY is not set. Export it, or pass --env-file PATH.")
    return key


def redact(value: Any) -> Any:
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if key == "env" and isinstance(item, dict):
                out[key] = {name: "<redacted>" for name in item}
            elif any(marker in str(key).upper() for marker in SECRET_MARKERS):
                out[key] = "<redacted>"
            else:
                out[key] = redact(item)
        return out
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


def print_json(value: Any) -> None:
    print(json.dumps(redact(value), indent=2, sort_keys=True))


def ok(status: int) -> bool:
    return 200 <= status < 300


def build_request(method: str, path: str, body: Any | None = None) -> urllib.request.Request:
    return urllib.request.Request(
        API_BASE + path,
        data=None if body is None else json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key()}",
            "Content-Type": "application/json",
            "User-Agent": "runpod-skill/2.0",
        },
        method=method,
    )


def parse_body(raw: bytes) -> Any:
    text = raw.decode("utf-8", errors="replace")
    try:
        return json.loads(text) if text else None
    except json.JSONDecodeError:
        return text


def request_json(method: str, path: str, body: Any | None = None) -> tuple[int, Any]:
    try:
        with urllib.request.urlopen(build_request(method, path, body), timeout=60) as resp:
            return resp.status, parse_body(resp.read())
    except urllib.error.HTTPError as exc:
        return exc.code, parse_body(exc.read())
    except OSError as exc:  # DNS, TLS, refused connection, timeout
        raise NetworkError(f"{method} {API_BASE}{path} failed: {exc}") from exc


def get_all(path: str, key: str) -> tuple[int, Any]:
    """GET a list endpoint and follow the pagination cursor."""
    items: list[Any] = []
    cursor = ""
    while True:
        status, payload = request_json("GET", path + cursor)
        if not ok(status):
            return status, payload
        items += payload.get(key) or []
        page = payload.get("pagination") or {}
        if not page.get("hasNextPage"):
            return status, items
        cursor = "?cursor=" + urllib.parse.quote(page["nextCursor"], safe="")


def finish(status: int, payload: Any) -> int:
    print_json({"status": status, "payload": payload})
    return 0 if ok(status) else 2


# --- read-only commands ---------------------------------------------------------------


def cmd_smoke(_args: argparse.Namespace) -> int:
    """Print counts only: the output is safe to paste."""
    checks = []
    for path, key in [
        ("/pods", "pods"),
        ("/network-volumes", "networkVolumes"),
        ("/templates", "templates"),
        ("/serverless", "endpoints"),
        ("/catalog/gpus", "gpus"),
        ("/catalog/datacenters", "dataCenters"),
    ]:
        status, payload = get_all(path, key)
        checks.append({"path": path, "status": status, "count": len(payload) if ok(status) else None})
    good = all(ok(check["status"]) for check in checks)
    print_json({"ok": good, "checks": checks})
    return 0 if good else 2


def cmd_list(args: argparse.Namespace) -> int:
    status, payload = get_all(args.path, args.key)
    if not ok(status):
        return finish(status, payload)
    print_json({"status": status, "count": len(payload), args.key: payload})
    return 0


def cmd_get(args: argparse.Namespace) -> int:
    return finish(*request_json("GET", args.path.format(id=getattr(args, "pod_id", ""))))


def cmd_openapi(args: argparse.Namespace) -> int:
    status, payload = request_json("GET", "/openapi.json")
    if not ok(status):
        return finish(status, payload)
    text = json.dumps(payload, indent=2, sort_keys=True)
    if args.output:
        Path(args.output).write_text(text)
        print(args.output)
    else:
        print(text)
    return 0


def cmd_cheap_gpus(args: argparse.Namespace) -> int:
    rows = []
    for cloud in ("SECURE", "COMMUNITY") if args.cloud == "any" else (args.cloud.upper(),):
        query = {"include": "AVAILABILITY", "product": "POD", "cloud": cloud, "count": args.count}
        if args.min_cuda:
            query["minCudaVersion"] = args.min_cuda
        status, payload = request_json("GET", "/catalog/gpus?" + urllib.parse.urlencode(query))
        if not ok(status):
            return finish(status, payload)
        tier = cloud.lower()
        for gpu in payload["gpus"]:
            stock = gpu.get("availability") or "NONE"
            # The catalog has placeholder prices for tiers that do not offer the GPU.
            if not gpu[tier] or gpu["maxCount"][tier] < args.count or gpu["memory"] < args.min_vram:
                continue
            if args.in_stock and stock == "NONE":
                continue
            rows.append({
                "gpu_id": gpu["id"],
                "vram_gb": gpu["memory"],
                "cloud": cloud,
                "usd_per_gpu_hour": gpu["price"][tier],
                "stock": stock,
                "data_centers": [dc["id"] for dc in gpu.get("dataCenters") or []],
            })
    rows.sort(key=lambda row: (row["usd_per_gpu_hour"], row["vram_gb"], row["gpu_id"]))
    print_json({
        "note": "List prices. Stock is a snapshot, not a reservation: a create can still fail.",
        "count": len(rows),
        "items": rows[:args.limit],
    })
    return 0


def cmd_datacenter_availability(args: argparse.Namespace) -> int:
    status, payload = request_json(
        "GET", "/catalog/datacenters?include=GPU_AVAILABILITY,CPU_AVAILABILITY")
    if not ok(status):
        return finish(status, payload)
    wanted = {item.upper() for item in args.datacenter or []}
    terms = [item.lower() for item in args.gpu or []]
    rows = []
    for dc in payload["dataCenters"]:
        if wanted and dc["id"].upper() not in wanted:
            continue
        gpus = dc.get("gpuAvailability") or []
        cpus = dc.get("cpuAvailability") or []
        if terms:
            gpus = [g for g in gpus if any(t in f"{g['name']} {g['id']}".lower() for t in terms)]
            cpus = []
            if not gpus:
                continue
        rows.append({**dc, "gpuAvailability": gpus, "cpuAvailability": cpus})
    if args.json:
        print_json(rows)
        return 0
    if not rows:
        print("No data center matches.")
    for dc in rows:
        print(f"{dc['id']} ({dc['region']}) network volumes: {', '.join(dc['networkVolumeTypes']) or 'none'}")
        for item in dc["gpuAvailability"] + dc["cpuAvailability"]:
            print(f"  {item['availability']:6} {item['name']} [{item['id']}]")
    return 0


def cmd_logs(args: argparse.Namespace) -> int:
    """The endpoint is an endless event stream. Without --follow, stop when it goes quiet."""
    query = {"tail": args.tail}
    if args.source:
        query["source"] = args.source
    req = build_request("GET", f"/pods/{args.pod_id}/logs?" + urllib.parse.urlencode(query))
    try:
        with urllib.request.urlopen(req, timeout=None if args.follow else args.max_wait) as resp:
            last_line = time.monotonic()
            for raw in resp:
                if raw.startswith(b"data:"):
                    event = parse_body(raw[len(b"data:"):].strip())
                    print(f"{event.get('ts', '')} [{event.get('source')}] {event.get('line')}"
                          if isinstance(event, dict) else event, flush=True)
                    last_line = time.monotonic()
                elif not args.follow and time.monotonic() - last_line > args.max_wait:
                    break
    except urllib.error.HTTPError as exc:
        return finish(exc.code, parse_body(exc.read()))
    except socket.timeout:
        pass  # quiet for --max-wait seconds: the replay is complete
    except urllib.error.URLError as exc:
        raise NetworkError(f"log stream failed: {exc}") from exc
    return 0


def ssh_answers(host: str, port: int) -> bool:
    """A port mapping can exist before sshd listens, so check for the SSH banner."""
    try:
        with socket.create_connection((host, port), timeout=5) as conn:
            return conn.recv(4) == b"SSH-"
    except OSError:
        return False


def cmd_wait_pod(args: argparse.Namespace) -> int:
    deadline = time.monotonic() + args.timeout
    while True:
        try:
            status, pod = request_json("GET", f"/pods/{args.pod_id}")
        except NetworkError as exc:
            status, pod = 0, {"error": str(exc)}
        if 400 <= status < 500 and status != 429:
            return finish(status, pod)
        if ok(status):
            direct = pod["ssh"]["direct"] or {}
            result = {"id": pod["id"], "status": pod["status"], "ssh": pod["ssh"]}
            if pod["status"] == "RUNNING" and direct and ssh_answers(direct["host"], direct["port"]):
                print_json({"ready": True, **result})
                return 0
            if pod["status"] in ("EXITED", "ERROR", "TERMINATED"):
                print_json({"ready": False, **result})
                return 2
        else:
            result = {"http_status": status, "payload": pod}
        if time.monotonic() >= deadline:
            print_json({"ready": False, "hint": "read the pod's system logs: logs POD_ID --source system", **result})
            return 2
        time.sleep(args.interval)


# --- commands that change resources ---------------------------------------------------


def require_yes(args: argparse.Namespace) -> None:
    if not args.yes:
        raise SystemExit("Refusing to change anything without --yes. Confirm the target and the cost first.")


def create_pod(args: argparse.Namespace, payload: dict[str, Any]) -> int:
    if not payload.get("stopAt") and not payload.get("queue"):
        print("note: no stopAt in the body, so this pod bills until it is stopped", file=sys.stderr)
    if args.dry_run:
        print_json({"path": "/pods", "payload": payload})
        return 0
    require_yes(args)
    return finish(*request_json("POST", "/pods", payload))


def cmd_create_pod(args: argparse.Namespace) -> int:
    return create_pod(args, json.loads(Path(args.payload_json).read_text()))


def bootstrap_cmd(repo: str, script_path: str) -> list[str]:
    """Run a script from GitHub in the background, then the normal start of an official image.

    /start.sh starts sshd and keeps the container alive, so SSH works even if the script fails.
    """
    url = f"https://api.github.com/repos/{urllib.parse.quote(repo)}/contents/{urllib.parse.quote(script_path)}"
    return ["bash", "-c", f"""(
  auth=()
  if [ -n "$GITHUB_TOKEN" ]; then auth=(-H "Authorization: Bearer $GITHUB_TOKEN"); fi
  curl -fsSL "${{auth[@]}}" -H "Accept: application/vnd.github.raw+json" {shlex.quote(url)} -o /root/bootstrap.sh \\
    && bash /root/bootstrap.sh && echo "bootstrap: done" || echo "bootstrap: FAILED"
) &
exec /start.sh"""]


def cmd_create_cpu_pod(args: argparse.Namespace) -> int:
    env = {}
    for pair in args.env or []:
        name, sep, value = pair.partition("=")
        if not sep:
            raise SystemExit(f"--env needs NAME=VALUE, got {name!r}")
        env[name] = value
    if args.github_token_from_gh:
        env["GITHUB_TOKEN"] = subprocess.check_output(["gh", "auth", "token"], text=True, timeout=15).strip()

    payload: dict[str, Any] = {
        "name": args.name,
        "image": args.image,
        "cloud": "SECURE",
        "cpu": {"id": args.cpu_flavor, "vcpuCount": args.vcpu_count},
        "disk": args.container_disk_gb,
        "ports": args.port or ["22/tcp"],
        "startSsh": True,
        "env": env,
    }
    if args.datacenter:
        payload["dataCenterIds"] = args.datacenter
    if args.network_volume_id:
        if not args.datacenter:
            raise SystemExit("--network-volume-id needs --datacenter: the pod must be in the volume's data center")
        payload["mounts"] = {"network": [{"volumeId": args.network_volume_id, "path": args.volume_mount_path}]}
    else:
        print("note: no network volume, so nothing on this pod survives a stop", file=sys.stderr)
    if args.repo:
        payload["cmd"] = bootstrap_cmd(args.repo, args.script_path)
    if args.stop_at:
        payload["stopAt"] = args.stop_at
    return create_pod(args, payload)


def cmd_pod_action(args: argparse.Namespace) -> int:
    require_yes(args)
    body = {"action": args.action}
    if getattr(args, "stop_at", None):
        body["stopAt"] = args.stop_at
    return finish(*request_json("POST", f"/pods/{args.pod_id}/action", body))


def cmd_delete_pod(args: argparse.Namespace) -> int:
    require_yes(args)
    status, payload = request_json("DELETE", f"/pods/{args.pod_id}")
    if not ok(status):
        return finish(status, payload)
    check, pod = request_json("GET", f"/pods/{args.pod_id}")
    print_json({
        "status": status,
        "confirmed_gone": check == 404,
        "pod_status_after": pod.get("status") if ok(check) else None,
    })
    return 0


def cmd_create_volume(args: argparse.Namespace) -> int:
    require_yes(args)
    return finish(*request_json("POST", "/network-volumes", json.loads(Path(args.payload_json).read_text())))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Runpod REST API v2 helper")
    parser.add_argument("--env-file", help="File with RUNPOD_API_KEY (default: .env, then ~/.env)")
    sub = parser.add_subparsers(dest="command", required=True)

    def add(name: str, func: Any, help_text: str, **defaults: Any) -> argparse.ArgumentParser:
        p = sub.add_parser(name, help=help_text)
        p.set_defaults(func=func, **defaults)
        return p

    add("smoke", cmd_smoke, "Check that the API answers; prints counts only")
    add("list-pods", cmd_list, "GET /pods", path="/pods", key="pods")
    add("list-volumes", cmd_list, "GET /network-volumes", path="/network-volumes", key="networkVolumes")
    add("list-templates", cmd_list, "GET /templates", path="/templates", key="templates")
    add("list-endpoints", cmd_list, "GET /serverless", path="/serverless", key="endpoints")
    add("gpu-types", cmd_get, "GET /catalog/gpus", path="/catalog/gpus")
    add("cpu-types", cmd_get, "CPU flavors with price and stock",
        path="/catalog/cpus?include=AVAILABILITY&product=POD")
    add("balance", cmd_get, "GET /billing/balance", path="/billing/balance")

    p = add("cheap-gpus", cmd_cheap_gpus, "GPUs sorted by price, with live stock")
    p.add_argument("--limit", type=int, default=15)
    p.add_argument("--min-vram", type=int, default=0, help="Minimum VRAM in GB")
    p.add_argument("--count", type=int, default=1, help="GPUs on one pod")
    p.add_argument("--min-cuda", help="Lowest host CUDA version, e.g. 12.8")
    p.add_argument("--cloud", choices=("any", "community", "secure"), default="any")
    p.add_argument("--in-stock", action="store_true", help="Hide GPUs without stock")

    p = add("datacenter-availability", cmd_datacenter_availability, "Live GPU and CPU stock per data center")
    p.add_argument("--datacenter", "-d", action="append", help="Data center ID (repeatable)")
    p.add_argument("--gpu", "-g", action="append", help="Part of a GPU name or ID (repeatable)")
    p.add_argument("--json", action="store_true")

    p = add("openapi", cmd_openapi, "GET /openapi.json")
    p.add_argument("--output")

    p = add("get-pod", cmd_get, "GET /pods/{id}", path="/pods/{id}")
    p.add_argument("pod_id")

    p = add("wait-pod", cmd_wait_pod, "Wait until the pod's public SSH port answers")
    p.add_argument("pod_id")
    p.add_argument("--interval", type=float, default=10)
    p.add_argument("--timeout", type=float, default=600)

    p = add("logs", cmd_logs, "Print recent container and system logs")
    p.add_argument("pod_id")
    p.add_argument("--source", choices=("container", "system"))
    p.add_argument("--tail", type=int, default=100)
    p.add_argument("--follow", "-f", action="store_true")
    p.add_argument("--max-wait", type=float, default=5, help="Seconds of silence before exit without --follow")

    for action in ("start", "stop", "restart"):
        p = add(f"{action}-pod", cmd_pod_action, f"{action.capitalize()} a pod (needs --yes)", action=action)
        p.add_argument("pod_id")
        p.add_argument("--yes", action="store_true")
        if action == "start":
            p.add_argument("--stop-at", help="RFC 3339 time; every stop clears the old one")

    p = add("delete-pod", cmd_delete_pod, "Terminate a pod for good (needs --yes)")
    p.add_argument("pod_id")
    p.add_argument("--yes", action="store_true")

    p = add("create-pod", cmd_create_pod, "POST /pods with a JSON file (needs --yes)")
    p.add_argument("payload_json")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--yes", action="store_true")

    p = add("create-cpu-pod", cmd_create_cpu_pod, "Create a CPU pod with SSH (needs --yes)")
    p.add_argument("--name", default="cpu-pod")
    p.add_argument("--datacenter", action="append", help="Data center ID (repeatable)")
    p.add_argument("--cpu-flavor", default="cpu3g", help="From cpu-types")
    p.add_argument("--vcpu-count", type=int, default=2, help="Power of two")
    p.add_argument("--image", default="runpod/base:1.0.2-ubuntu2404")
    p.add_argument("--container-disk-gb", type=int, default=20, help="The flavor caps this per vCPU")
    p.add_argument("--network-volume-id")
    p.add_argument("--volume-mount-path", default="/workspace")
    p.add_argument("--port", action="append", help="e.g. 8888/http (repeatable; replaces the default 22/tcp)")
    p.add_argument("--env", action="append", metavar="NAME=VALUE",
                   help="Repeatable. For secrets use 'NAME={{ RUNPOD_SECRET_name }}'")
    p.add_argument("--stop-at", help="RFC 3339 time for an automatic stop")
    p.add_argument("--repo", help="OWNER/NAME on GitHub that holds a bootstrap script (official images only)")
    p.add_argument("--script-path", default="bootstrap.sh", help="Path of the script in --repo")
    p.add_argument("--github-token-from-gh", action="store_true",
                   help="Store your gh token as plain text in the pod's env, for a private --repo")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--yes", action="store_true")

    p = add("create-volume", cmd_create_volume, "POST /network-volumes with a JSON file (needs --yes)")
    p.add_argument("payload_json")
    p.add_argument("--yes", action="store_true")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    load_api_key(args.env_file)
    try:
        return args.func(args)
    except NetworkError as exc:
        print(f"{exc}\nIf this was a create, start or delete, it may still have worked: list first, then retry.",
              file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
