---
name: fleet
description: Peter's machines (Mac, RunPod, TrueNAS with claude-box and OpenClaw) and the shared Fleet Browser. How to tell where you are, reach another machine, and what may run where. Use before running or claiming anything about another machine, when Peter names one of them or says "the server" or "the pod", and for any Fleet Browser task.
---

# Fleet

**Read the private registry first:** `~/fleet/COMPUTERS.md`, on RunPod `/workspace/fleet/COMPUTERS.md`. It has addresses, services, container commands and recovery steps. This skill is public, so never copy details from that file into it or into anything else in the dotfiles.

If the registry and this skill disagree about how to connect, follow this skill.

## The machines

| Name | What it is | Files | Limits |
|---|---|---|---|
| **Mac** (`macbook`) | Peter's laptop, in daily use | `~` | No heavy jobs, computer use or browser automation unless Peter asks |
| **RunPod** (`runpod-cpu`) | Rented research box, paid by the hour | Only `/workspace` survives a restart | "Stop" means stop. Never terminate or delete it without Peter's explicit word |
| **TrueNAS** | Home server, always on, weak CPU. Runs the two containers below | | No heavy jobs or browser farms |
| ↳ **claude-box** (`claude-box`) | Container for agents and T3. "TrueNAS" usually means this one | `/root/workspace` | Same as TrueNAS |
| ↳ **OpenClaw** | Container for the OpenClaw assistant | The same files as claude-box | Not a separate machine to sync |

## Where am I?

Run `uname -s; hostname; pwd` and look at the paths:

- `Darwin`: the Mac
- `/root/workspace/dotfiles` exists: claude-box
- `/workspace/fleet` exists: RunPod

Check again after each `ssh`. The folder a session started in does not tell you the machine.

## Reach another machine

```bash
ssh -o BatchMode=yes claude-box 'bash -lc "<command>"'     # also: macbook, runpod-cpu
```

- **OpenClaw and TrueNAS: go through claude-box.** It sees the same files and can run `docker`. Do not SSH to them directly. A refused login there says nothing about the machine.
- `bash -lc` matters: without it, tools in `~/.local/bin` are not on the PATH.
- If RunPod does not answer, it was probably restarted and is off the network. The registry has the fix.
- In T3, each machine has its own T3 server. Use T3's environment tools to start work there.
- After a change to the dotfiles, `./sync.sh --all` covers all machines. OpenClaw needs no extra step for the files.

## Browsers

| | T3's built-in browser | Fleet Browser |
|---|---|---|
| What | Belongs to the current T3 session | One shared Chromium on TrueNAS with Peter's logins |
| Default on | Mac, claude-box | RunPod, and parallel tabs from any machine |

They are separate: if one works, that says nothing about the other. If the default fails, report the real error and do not switch silently. Do not change sandbox or container security settings to make one work.

**Fleet Browser, one agent:** use the `fleet-browser` MCP tools if your harness has them.

**Fleet Browser, several agents or no MCP:** one tab per agent, each with its own tag:

```bash
F=~/fleet; [ -d "$F" ] || F=/workspace/fleet
uv run -q --with playwright python "$F/scripts/browser-tab.py" my-tag \
  'await page.goto("https://example.com"); print(await page.title())'
```

- The script wakes the browser and handles the connection from RunPod.
- Keep your own tab, leave other tabs alone, and close yours with `await page.close()` at the end.
- Some sites overwrite the tag. If your tab seems lost, look at the open tabs before you make a new one.
- Read the `browser` entry in the registry before you say it is unavailable.
