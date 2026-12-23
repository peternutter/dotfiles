# Pods, storage and access

API base: `https://api.runpod.io/v2`, header `Authorization: Bearer $RUNPOD_API_KEY`.
Docs: [create a pod](https://docs.runpod.io/api-reference-v2/pods/create-a-pod.md), [lifecycle](https://docs.runpod.io/pods/pod-lifecycle.md), [rate limits](https://docs.runpod.io/api-reference-v2/rate-limits.md).

```text
GET/POST          /pods                      list, create
GET/PATCH/DELETE  /pods/{id}                 read, edit, terminate
POST              /pods/{id}/action          {"action": "start" | "stop" | "restart" | "terminate"}
GET               /pods/{id}/logs            event stream: source, tail, since
POST              /pods/{id}/exec            run one command, no SSH needed
GET/DELETE        /queued-pods[/{id}]        pods that wait for capacity
GET/POST          /network-volumes           also GET/PATCH/DELETE /network-volumes/{id}
GET               /catalog/gpus, /catalog/cpus, /catalog/datacenters
```

Lists are paginated (`pagination.nextCursor`). Unknown query parameters are ignored without an error; unknown body fields give `422`.

## Create a GPU pod

```json
{
  "name": "train-example",
  "image": "runpod/pytorch:1.0.2-cu1281-torch280-ubuntu2404",
  "gpu": {"id": "NVIDIA L40S", "count": 1, "minCudaVersion": "12.8"},
  "cloud": "SECURE",
  "dataCenterIds": ["DC_ID"],
  "disk": 100,
  "ports": ["22/tcp"],
  "startSsh": true,
  "mounts": {"network": [{"volumeId": "VOLUME_ID", "path": "/workspace"}]},
  "stopAt": "YYYY-MM-DDTHH:MM:SSZ"
}
```

- `gpu.id` is one exact ID from `gpu-types`, such as `NVIDIA H200` or `NVIDIA H100 80GB HBM3`. There is no fallback list: try the next type yourself.
- Set `minCudaVersion` to what your wheels need (cu128 wheels: `12.8`), not to what the image ships.
- `disk` is the container disk in GB. Size it for weights, venvs and caches.
- `mounts` takes up to 4 `network` volumes and 1 `global` volume, or one `persistent` volume disk (`{"size": 50, "path": "/workspace"}`). Without `mounts`, nothing survives a stop.
- `stopAt` is an absolute RFC 3339 time with an offset. Every stop clears it, so pass it again with `start`. For 8 hours from now: `python3 -c "import datetime as d; print((d.datetime.now(d.timezone.utc) + d.timedelta(hours=8)).strftime('%Y-%m-%dT%H:%M:%SZ'))"`
- `entrypoint` and `cmd` are arrays. A `cmd` replaces the image's `/start.sh`, which starts sshd in official images. End your own command with `exec /start.sh`, or start sshd yourself.
- CPU pods use `"cpu": {"id": "cpu3g", "vcpuCount": 2}` in place of `gpu`. They cannot have a volume disk, and the flavor caps `disk` per vCPU (see `cpu-types`).
- `templateId` copies the template once. Later template edits do not reach the pod.

After a timeout, list the pods before you try again: the first create may have worked. An `Idempotency-Key` header makes a retry safe.

## Stock and refused creates

- `cheap-gpus` shows stock for one pod of `--count` GPUs. `datacenter-availability` shows GPU and CPU stock per data center.
- The catalog is a snapshot. In one test in November 2026, 15 creates over 28 minutes were refused while it said `LOW`; the pod came up when a second data center appeared in the list.
- `400` means either a bad rule or no capacity. If every candidate gives `400`, read `detail`: the body is wrong. `402` means no balance. Do not retry `422`.
- A different GPU count changes the training setup (world size, accumulation). Say so before you fall back.
- `"queue": {}` makes Runpod keep trying, about every five minutes, for up to 30 days. It cannot be combined with `stopAt`. Ask first, set `expiresAt`, and cancel it with `DELETE /queued-pods/{id}`.

## Stop or terminate

| | Stop | Terminate |
| - | - | - |
| GPU billing | ends | ends |
| Container disk | wiped | deleted |
| Volume disk (`mounts.persistent`) | kept, billed at twice the running rate | **deleted** |
| Network volume | kept, billed | kept, billed |
| Can it come back? | normally only on the same host, if its GPU is free | no |

- If all results are on a network volume, terminate loses nothing and a new pod can use any free host. Recommend it, then wait for the user's yes.
- If results are on a volume disk, stop, start again or copy them off first. If the host has no free GPU, the console can start the pod with zero GPUs to rescue the data.
- At a balance of $0, pods without a network volume are terminated and their data is lost ([pricing](https://docs.runpod.io/pods/pricing.md)).
- `locked: true` blocks stop and `stopAt`, so a locked pod keeps billing.
- An edit of image, env, ports or disk resets a running pod's container. A `PATCH` with only `stopAt` or `restarts` does not.

## Storage

| | Survives stop | Survives terminate | Notes |
| - | - | - | - |
| Container disk | no | no | fastest; weights, venvs, caches |
| Volume disk | yes | no | tied to one host |
| Network volume | yes | yes | one data center, Secure Cloud only, shared between pods, can only grow |
| Global volume | yes | yes | any data center, best for reading large files |

- The pod must be in the network volume's data center, which limits the GPU choice. For another data center, use a pod with its own disk and copy with `rsync`.
- Prices differ per tier and data center: see `networkVolumePrice` in `/catalog/datacenters`.
- Network volumes are mounted over NFS. Many small files are slow, and SQLite databases in WAL mode can get corrupted. Two pods must not write the same file.
- For speed, copy weights from the volume to the container disk at job start (measured in one data center: 1.5 to 2 GB/s).
- File access without a pod: the [S3 API](https://docs.runpod.io/storage/s3-api.md) or `runpodctl network-volume upload`. Both need S3 keys that only the user can create in the console, and only some data centers support them.

## SSH and ports

- Use `ssh.direct.command` from `get-pod` and add `-i KEY`. It needs `22/tcp` and a running sshd. The list call returns `null` here, so read the single pod.
- `ssh.proxy` works without a public port, but only for an interactive shell: no `scp`, `rsync` or port forwarding.
- `startSsh` injects the public keys saved in the account. With no saved key there is no SSH. On organization accounts, only saved keys work.
- The public port changes when the pod resets. Read it again after each start.
- For scripts: `ssh -o BatchMode=yes -o ConnectTimeout=15 -o ServerAliveInterval=30 ...`.
- `ssh HOST 'command'` does not get the container's environment. On official images, run `. /etc/rp_environment` first.
- Append to `authorized_keys`, never overwrite it: `~/.ssh` may be a link to a shared volume.
- HTTP ports are at `https://POD_ID-PORT.proxy.runpod.net`. They are public, so add authentication. Requests over 100 seconds fail with `524`. Bind the server to `0.0.0.0`.

## Commands and logs without SSH

`logs` and `runpodctl pod logs POD_ID` read both streams: `container` is your program, `system` is image pull, start and exit codes. Look at `system` first when a pod does not come up.

`POST /pods/{id}/exec` with `{"command": ["sh", "-c", "nvidia-smi"], "timeoutSeconds": 20}` returns stdout, stderr and the exit code. The limit is 25 seconds. It runs code on the pod, so treat it as a change.

`triggered memory limits (OOM)` in the system log is often only page cache that reached the limit. Check `oom_kill` in `/sys/fs/cgroup/memory.events` and `anon` in `memory.stat` before you ask for a bigger pod.

## Long jobs

- Start work in `tmux new-session -d -s job 'bash job.sh 2>&1 | tee /workspace/job.log'`. It survives a lost SSH connection, but not a container restart.
- Or make the job the container command with `"restarts": {"policy": "NEVER"}`: the pod stops when the job ends. The default policy `ALWAYS` runs a finished command again. `terminateOnExit: true` deletes the pod: only with approval and with results on a network volume.
- Treat `stopAt` as a lease: set it about an hour ahead and extend it with `PATCH` while the work is healthy. In a pod that must stop itself, use `$RUNPOD_POD_ID` and the injected `$RUNPOD_API_KEY` with the `stop` action.
- Write results per unit and make the job resume from them. A fixed number of retries around a job that restarts from zero only burns money.
- Watch the first minutes. Check that the log grows and the GPU is busy, and test the imports of later steps early.
- Do not edit a bash script while it runs: bash reads it as it goes.
- Start-up time is mostly the image pull. Measured in November 2026: 37 to 89 seconds for a cached official image, 3 to 13 minutes for an 11.7 GB third-party image on a new host.
- `runpodctl` inside an older image can be version 1.x (`runpodctl stop pod ID`); 3.x uses `runpodctl pod stop ID`. In 3.x, `pod list` hides stopped pods, which can still bill for a volume disk: use `pod list --all`.
