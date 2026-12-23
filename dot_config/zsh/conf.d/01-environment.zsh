# =========================
# Zsh Function Search Path
# =========================
typeset -U fpath
fpath=(/usr/share/zsh/site-functions $fpath)

# =========================
# Codex CLI
# =========================
export CODEX_HOME="${XDG_DATA_HOME:-$HOME/.local/share}/codex"

# =========================
# Editor
# =========================
if [[ -n "$SSH_CONNECTION" ]]; then
  export EDITOR=vim
else
  export EDITOR=nvim
fi

# =========================
# Rust
# =========================
export RUSTUP_HOME="${XDG_DATA_HOME:-$HOME/.local/share}/rustup"
export CARGO_HOME="${XDG_DATA_HOME:-$HOME/.local/share}/cargo"
export RUSTUP_DIST_SERVER="https://rsproxy.cn"
export RUSTUP_UPDATE_ROOT="https://rsproxy.cn/rustup"

# =========================
# Go
# =========================
export GOPATH="${XDG_DATA_HOME:-$HOME/.local/share}/go"

# =========================
# Bun
# =========================
export BUN_INSTALL="${XDG_DATA_HOME:-$HOME/.local/share}/bun"

# =========================
# Dart
# =========================
export PUB_CACHE="${XDG_CACHE_HOME:-$HOME/.cache}/dart/pub-cache"

# =========================
# Gradle
# =========================
export GRADLE_USER_HOME="${XDG_DATA_HOME:-$HOME/.local/share}/gradle"

# =========================
# NuGet
# =========================
export NUGET_PACKAGES="${XDG_CACHE_HOME:-$HOME/.cache}/nuget/packages"

# =========================
# npm and Yarn caches
# =========================
export npm_config_cache="${XDG_CACHE_HOME:-$HOME/.cache}/npm"
export YARN_CACHE_FOLDER="${XDG_CACHE_HOME:-$HOME/.cache}/yarn"

# =========================
# pnpm
# =========================
export PNPM_HOME="$HOME/.local/share/pnpm"

# =========================
# Neovide
# =========================
export NEOVIDE_FORK=1

# =========================
# PATH
# =========================
typeset -U path
path=(
  "$PNPM_HOME/bin"
  "$BUN_INSTALL/bin"
  "$PUB_CACHE/bin"
  "$GOPATH/bin"
  "$CARGO_HOME/bin"
  "$HOME/.local/bin"
  $path
)
export PATH
