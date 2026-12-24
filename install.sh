#!/usr/bin/env bash
set -euo pipefail

# Dotfiles installer
# Usage: git clone <repo> ~/.dotfiles && ~/.dotfiles/install.sh [flags]
# Flags:
#   --nvim       Install Neovim/LazyVim config
#   --tools      Install recommended CLI tools (bat, eza, fd, fzf, ripgrep, htop, uv)
#   --all        Install everything
#   --sync       Only the agent part (Claude, Codex, Gemini). Fast; runs after every git pull
# Safe to re-run (idempotent)

DOTFILES="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OS="$(uname -s)"

# Parse flags
INSTALL_NVIM=false
INSTALL_TOOLS=false
SYNC_ONLY=false
for arg in "$@"; do
    case "$arg" in
        --nvim)  INSTALL_NVIM=true ;;
        --tools) INSTALL_TOOLS=true ;;
        --all)   INSTALL_NVIM=true; INSTALL_TOOLS=true ;;
        --sync)  SYNC_ONLY=true ;;
    esac
done

echo "Installing dotfiles from $DOTFILES"
echo "Detected OS: $OS"
echo ""

# ---------- Helpers ----------

# Move a real file or folder out of the way without overwriting an older backup
back_up() {
    local bak="$1.bak"
    [ ! -e "$bak" ] || bak="$1.bak.$(date +%Y%m%d%H%M%S)"
    echo "  Backing up existing $1 -> $bak"
    mv "$1" "$bak"
}

link_file() {
    local src="$1" dst="$2"
    if [ -L "$dst" ]; then
        rm "$dst"
    elif [ -f "$dst" ]; then
        back_up "$dst"
    fi
    ln -s "$src" "$dst"
    echo "  Linked $dst -> $src"
}

link_dir() {
    local src="$1" dst="$2"
    if [ -L "$dst" ]; then
        rm "$dst"
    elif [ -d "$dst" ]; then
        back_up "$dst"
    fi
    ln -s "$src" "$dst"
    echo "  Linked $dst -> $src"
}

install_tmux_if_missing() {
    if command -v tmux &>/dev/null; then
        return
    fi

    echo "  tmux not found, installing..."
    if [[ "$OS" == "Linux" ]]; then
        if [ "$(id -u)" -eq 0 ]; then
            apt-get update -qq && apt-get install -y -qq tmux
        else
            sudo apt-get update -qq && sudo apt-get install -y -qq tmux
        fi
    elif [[ "$OS" == "Darwin" ]] && command -v brew &>/dev/null; then
        brew install tmux
    else
        echo "  WARNING: cannot install tmux automatically, install it manually"
    fi
}

install_tmux_plugins() {
    if ! command -v tmux &>/dev/null; then
        echo "  WARNING: tmux not found, skipping tmux plugin install"
        return
    fi
    if ! command -v git &>/dev/null; then
        echo "  WARNING: git not found, skipping tmux plugin install"
        return
    fi

    mkdir -p "$HOME/.tmux/plugins"
    if [ ! -d "$HOME/.tmux/plugins/tpm" ]; then
        echo "  Installing TPM..."
        if ! git clone https://github.com/tmux-plugins/tpm "$HOME/.tmux/plugins/tpm"; then
            echo "  WARNING: failed to install TPM, skipping tmux plugins"
            return
        fi
    else
        echo "  TPM already installed"
    fi

    echo "  Installing tmux plugins..."
    if ! "$HOME/.tmux/plugins/tpm/bin/install_plugins"; then
        echo "  WARNING: tmux plugin install failed"
    fi
}

# Link every skill into an agent's own skills folder, and drop links to skills we deleted.
# Codex keeps its bundled skills in the same folder, so we cannot link the folder itself.
link_skills() {
    local dst="$1" link skill
    mkdir -p "$dst"
    for link in "$dst"/*; do
        if [ -L "$link" ] && [ ! -e "$link/SKILL.md" ] && [[ "$(readlink "$link")" == */claude/skills/* ]]; then
            rm "$link"
            echo "  Removed dead link $link"
        fi
    done
    for skill in "$DOTFILES/claude/skills"/*/SKILL.md; do
        skill="$(dirname "$skill")"
        link="$dst/$(basename "$skill")"
        if [ -e "$link" ] && [ ! -L "$link" ]; then
            echo "  WARNING: $link is not our link. Left as it is."
            continue
        fi
        ln -sfn "$skill" "$link"
    done
    echo "  Linked skills into $dst"
}

# Claude Code, Codex and Gemini (Antigravity) share one CLAUDE.md, one skills folder and one
# list of default models (claude/models.json).
install_agents() {
    echo "==> Claude Code"
    mkdir -p "$HOME/.claude"
    link_file "$DOTFILES/claude/CLAUDE.md" "$HOME/.claude/CLAUDE.md"
    link_file "$DOTFILES/claude/settings.json" "$HOME/.claude/settings.json"
    link_file "$DOTFILES/claude/statusline.sh" "$HOME/.claude/statusline.sh"
    link_dir "$DOTFILES/claude/output-styles" "$HOME/.claude/output-styles"
    link_dir "$DOTFILES/claude/skills" "$HOME/.claude/skills"

    echo "==> Codex"
    mkdir -p "$HOME/.codex"
    link_file "$DOTFILES/claude/CLAUDE.md" "$HOME/.codex/AGENTS.md"
    link_skills "$HOME/.codex/skills"

    # Gemini reads all of these global files. It does not follow @imports, so the private rules
    # get their own link (it dangles on machines that do not have them).
    echo "==> Gemini (Antigravity)"
    mkdir -p "$HOME/.gemini/config"
    link_file "$DOTFILES/claude/CLAUDE.md" "$HOME/.gemini/AGENTS.md"
    link_file "$DOTFILES/claude/output-styles/custom.md" "$HOME/.gemini/GEMINI.md"
    link_file "$HOME/.claude/GENERAL-RULES.md" "$HOME/.gemini/config/AGENTS.md"
    link_skills "$HOME/.gemini/config/skills"

    echo "==> Default models"
    python3 "$DOTFILES/claude/apply_models.py"

    # After every `git pull` in this repo, git runs .githooks/post-merge, which runs --sync.
    [ "$(git -C "$DOTFILES" config core.hooksPath)" = .githooks ] || git -C "$DOTFILES" config core.hooksPath .githooks
}

if [ "$SYNC_ONLY" = true ]; then
    install_agents
    exit 0
fi

# ---------- Shell ----------
echo "==> Shell configs"
link_file "$DOTFILES/shell/.zshrc" "$HOME/.zshrc"
link_file "$DOTFILES/shell/.bashrc" "$HOME/.bashrc"

if [ ! -f "$HOME/.env" ]; then
    cp "$DOTFILES/shell/.env.example" "$HOME/.env"
    echo "  Created ~/.env from template (edit with your API keys)"
fi

# ---------- Tmux ----------
echo "==> Tmux"
link_file "$DOTFILES/tmux/.tmux.conf" "$HOME/.tmux.conf"
install_tmux_if_missing
install_tmux_plugins

# ---------- Vim ----------
echo "==> Vim"
link_file "$DOTFILES/vim/.vimrc" "$HOME/.vimrc"

# ---------- Git ----------
echo "==> Git"
link_file "$DOTFILES/git/.gitconfig" "$HOME/.gitconfig"
# zdiff3 requires git >= 2.35; downgrade to diff3 on older systems
GIT_VER=$(git --version | sed 's/[^0-9.]*//' | cut -d' ' -f1)
GIT_MAJOR=$(echo "$GIT_VER" | cut -d. -f1)
GIT_MINOR=$(echo "$GIT_VER" | cut -d. -f2)
if [ "${GIT_MAJOR:-0}" -lt 2 ] || { [ "${GIT_MAJOR:-0}" -eq 2 ] && [ "${GIT_MINOR:-0}" -lt 35 ]; }; then
    git config --global merge.conflictstyle diff3
    echo "  git $GIT_VER: zdiff3 unsupported, using diff3"
fi

# ---------- SSH ----------
echo "==> SSH"
mkdir -p "$HOME/.ssh"
chmod 700 "$HOME/.ssh"
if [ ! -f "$HOME/.ssh/id_ed25519" ]; then
    ssh-keygen -t ed25519 -C "peternutter100@gmail.com" -f "$HOME/.ssh/id_ed25519" -N ""
    echo "  Generated ~/.ssh/id_ed25519"
    echo "  Public key:"
    cat "$HOME/.ssh/id_ed25519.pub"
else
    echo "  SSH key already exists, skipping"
fi

# ---------- Agents ----------
install_agents
# Turn on Claude Code remote control for every session
if command -v jq &>/dev/null; then
    [ -f "$HOME/.claude.json" ] || echo '{}' > "$HOME/.claude.json"
    if ! jq -e '.remoteControlAtStartup' "$HOME/.claude.json" >/dev/null 2>&1; then
        jq '.remoteControlAtStartup = true' "$HOME/.claude.json" > "$HOME/.claude.json.tmp" \
            && cat "$HOME/.claude.json.tmp" > "$HOME/.claude.json" && rm "$HOME/.claude.json.tmp"
        echo "  Enabled remoteControlAtStartup"
    fi
fi

# ---------- Oh-My-Zsh ----------
echo "==> Oh-My-Zsh"
if ! command -v zsh &>/dev/null; then
    echo "  zsh not found, installing..."
    if [[ "$OS" == "Linux" ]]; then
        if [ "$(id -u)" -eq 0 ]; then
            apt-get update -qq && apt-get install -y -qq zsh
        else
            sudo apt-get update -qq && sudo apt-get install -y -qq zsh
        fi
    elif [[ "$OS" == "Darwin" ]] && command -v brew &>/dev/null; then
        brew install zsh
    else
        echo "  WARNING: cannot install zsh automatically, install it manually"
    fi
fi
if [ ! -d "$HOME/.oh-my-zsh" ]; then
    echo "  Installing oh-my-zsh..."
    RUNZSH=no KEEP_ZSHRC=yes sh -c "$(curl -fsSL https://raw.githubusercontent.com/ohmyzsh/ohmyzsh/master/tools/install.sh)" || true
else
    echo "  Already installed"
fi

# ---------- Optional: Neovim (LazyVim) ----------
if [ "$INSTALL_NVIM" = true ]; then
    echo "==> Neovim config (LazyVim)"
    mkdir -p "$HOME/.config"
    link_dir "$DOTFILES/nvim" "$HOME/.config/nvim"
fi

# ---------- Optional: Install utilities ----------
if [ "$INSTALL_TOOLS" = true ]; then
    echo "==> Installing CLI tools"
    if [[ "$OS" == "Darwin" ]]; then
        if command -v brew &>/dev/null; then
            brew install bat eza fd fzf ripgrep htop uv
        else
            echo "  Homebrew not found, skipping"
        fi
    elif [[ "$OS" == "Linux" ]]; then
        # Use sudo only if not root
        SUDO=""
        [ "$(id -u)" -ne 0 ] && SUDO="sudo"
        if command -v apt-get &>/dev/null; then
            $SUDO apt-get update -qq
            $SUDO apt-get install -y -qq bat fd-find fzf ripgrep htop jq
            curl -LsSf https://astral.sh/uv/install.sh | sh
        elif command -v apk &>/dev/null; then
            $SUDO apk add --no-cache bat fd fzf ripgrep htop jq
            curl -LsSf https://astral.sh/uv/install.sh | sh
        fi
    fi
fi

echo ""
echo "Done! Restart your shell or run: source ~/.zshrc"
echo ""
echo "Next steps:"
echo "  1. Edit ~/.env with your API keys"
echo "  2. Put machine-specific config in ~/.zshrc.local or ~/.bashrc.local"
echo ""
echo "To change configs on all machines: edit this repo, commit, then run ./sync.sh --all"
