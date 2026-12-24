# dotfiles

Portable terminal configs for macOS and Linux. Works in containers, VMs, and SSH sessions.

## Quick Install

```bash
git clone https://github.com/peternutter/dotfiles.git ~/.dotfiles
~/.dotfiles/install.sh
```

With optional extras:
```bash
~/.dotfiles/install.sh --nvim       # include Neovim/LazyVim
~/.dotfiles/install.sh --tools      # install CLI tools (bat, eza, fd, fzf, ripgrep, htop, uv)
~/.dotfiles/install.sh --all        # everything
~/.dotfiles/install.sh --sync       # only the agent part (fast)
```

## What's Included

| Config | What it does |
|--------|-------------|
| **shell** | Shared env vars, aliases, PATH for both bash and zsh |
| **zsh** | Oh-my-zsh, vi mode, history |
| **bash** | Clean prompt, history, same env as zsh |
| **tmux** | C-Space prefix, vim navigation, mouse scroll, catppuccin, OSC 52 clipboard |
| **vim** | OSC 52 clipboard (yank works over SSH), relative line numbers, sane defaults |
| **git** | Aliases, rebase on pull, auto setup remote |
| **ssh** | Generates ed25519 key if missing |
| **nvim** | LazyVim setup (`--nvim` flag) |
| **claude** | Instructions, skills, settings and default models for Claude Code, Codex and Gemini |

## How It Works

Configs are symlinked from this repo to your home directory.

- **Change something on all machines**: edit this repo, commit, then run `./sync.sh --all`. It pushes, then
  pulls and installs on every machine over ssh, and names the machines it could not reach.
- **Pull on one machine**: `./sync.sh`, or a plain `git pull`. Both install (`.githooks/post-merge`
  runs `install.sh --sync` after a pull).
- **Change something on one machine only**: put it in `~/.zshrc.local` or `~/.bashrc.local`.
- **API keys and secrets**: go in `~/.env` (never committed). See `shell/.env.example` for the template.

`sync.sh` keeps local edits. If a local edit and the pulled version change the same line, the pulled
version wins and the local edit stays in `git stash`.

## Local Overrides

Machine-specific config goes in:
- `~/.zshrc.local` — extra PATH entries, machine-specific exports
- `~/.bashrc.local` — same for bash
- `~/.env` — API keys and secrets (gitignored)

## Agents (Claude, Codex, Gemini)

All agents share the same files. `install.sh --sync` links them:

| | Claude Code | Codex | Gemini (Antigravity) |
|---|---|---|---|
| Instructions (`claude/CLAUDE.md`) | `~/.claude/CLAUDE.md` | `~/.codex/AGENTS.md` | `~/.gemini/AGENTS.md` |
| Output style (`claude/output-styles/`) | `~/.claude/output-styles` | none | `~/.gemini/GEMINI.md` |
| Skills (`claude/skills/`) | `~/.claude/skills` | `~/.codex/skills/*` | `~/.gemini/config/skills/*` |
| Default model | `claude/settings.json` | `claude/models.json` | `claude/models.json` |

OpenCode reads `~/.claude/CLAUDE.md` and `~/.claude/skills` by itself.

**Models.** `install.sh` writes a default from `models.json` when the machine has none, or when the
default in the repo changed since the last install. A model picked by hand stays until then. The first
install on a machine also sets it.

**Skills.** Links to deleted skills are removed. Skills must work in every harness, so they do not name
tools that only one harness has.

## OpenCode Vim

OpenCode does not support Vim/vi keybinding mode in its TUI input editor.
`EDITOR`/`VISUAL` are set to `vim` for external editor usage, but in-app
keybindings remain OpenCode defaults.
