---
name: runpod
description: Manage and troubleshoot Runpod Pods, templates, network volumes, GPU stock and prices, REST API v2, runpodctl, SSH access, storage, logs, and Serverless endpoints. Use when the user asks about Runpod, cloud GPUs, launching pods, remote training, inference servers, persistent storage, pod lifecycle, or Runpod API automation.
---

# Runpod

Checked against the live API on 2026-12-24 (REST API v2, `runpodctl` 3.2.0). REST v1 (`rest.runpod.io/v1`) was shut down on 2026-11-15, and GraphQL retires in early 2027. If you find old code or old habits, read `references/migrate-v1-graphql.md`. When this skill and the live schema disagree, trust the schema.

## Safety

- **Confirm before spending money.** Before any create, start or resize, state the GPU, count, price per hour, image, storage, data center and automatic stop time. Then wait for an explicit yes. This includes queued pods: they start billing later, when nobody is watching.
- **Never terminate or delete a pod or volume unless the user told you to, for that exact resource.** A finished job, a high bill or low stock is not permission. Report it and ask.
- Stop, restart and edit also need approval. A stop wipes the container disk, and the GPU may be gone when you start again. An edit of a running pod resets its container.
- Before each change, read the resource and report its exact ID, name and mounts. Other people and agents can share the account: touch only what the user named.
- Never print or store API keys. Do not put tokens as plain text in a pod's `env`; use `{{ RUNPOD_SECRET_name }}`.
- After a stop or terminate, confirm it with a new read.

## Tools, in order of preference

1. Runpod MCP server tools, if your harness has them (official server: `https://mcp.runpod.io/`). Do not install it unless the user asks.
2. `runpodctl` 3.x, if installed. Check `runpodctl version`: older versions use other verbs.
3. The bundled helper below. It needs only Python 3.9+ and an API key.
4. The API itself: `https://api.runpod.io/v2/openapi.json` (no key needed) and `https://docs.runpod.io/llms.txt` (each docs page has a `.md` version).

## Bundled helper

Paths are relative to the directory of this SKILL.md. The key comes from `RUNPOD_API_KEY`, then `./.env`, then `~/.env`, or from `--env-file PATH` before the command.

```bash
python3 scripts/runpod_rest.py smoke                      # does the API answer? counts only
python3 scripts/runpod_rest.py list-pods                  # also: list-volumes, list-templates, list-endpoints
python3 scripts/runpod_rest.py get-pod POD_ID
python3 scripts/runpod_rest.py cheap-gpus --min-vram 48 --in-stock
python3 scripts/runpod_rest.py datacenter-availability -d US-CA-2 -g h200
python3 scripts/runpod_rest.py wait-pod POD_ID            # until SSH really answers
python3 scripts/runpod_rest.py logs POD_ID --source system
python3 scripts/runpod_rest.py balance                    # also: gpu-types, cpu-types, openapi
```

These change resources. They refuse to run without `--yes`; add it only after the user approved:

```bash
python3 scripts/runpod_rest.py create-pod payload.json --dry-run    # shows the body, creates nothing
python3 scripts/runpod_rest.py create-pod payload.json --yes
python3 scripts/runpod_rest.py create-cpu-pod --datacenter DC_ID --network-volume-id VOLUME_ID --dry-run
python3 scripts/runpod_rest.py create-volume payload.json --yes
python3 scripts/runpod_rest.py stop-pod POD_ID --yes                # also: start-pod, restart-pod
python3 scripts/runpod_rest.py delete-pod POD_ID --yes              # permanent
```

## Defaults that save money and time

- Set `stopAt` on every GPU pod. Runpod then stops it even if your session dies.
- Ask for `22/tcp` in `ports` and `startSsh: true`. API v2 has no default ports and no default storage.
- Put code, configs, checkpoints and results on a network volume. Put weights, venvs and caches on the container disk.
- Prefer official `runpod/pytorch` and `runpod/base` images: hosts often have them cached, and they start sshd.
- Run long work in `tmux` or as the container command, never in a bare SSH session.
- `LOW` stock often means a refused create. Have a second GPU type or data center ready, and ask before you change the plan.

## References

- `references/pods.md`: create body, stock, stop vs terminate, storage, SSH, logs, long jobs, known traps.
- `references/serverless.md`: endpoints, job routes, limits.
- `references/migrate-v1-graphql.md`: old name to new name, and what was removed.
