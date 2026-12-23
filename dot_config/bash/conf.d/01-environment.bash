[[ ${BASH_ENVIRONMENT_LOADED:-0} == 1 ]] && return
BASH_ENVIRONMENT_LOADED=1

# Shared shell secrets
# shellcheck source=/dev/null
[[ -r "$XDG_CONFIG_HOME/shell/secrets.sh" ]] && source "$XDG_CONFIG_HOME/shell/secrets.sh"

# Pi
export PI_CODING_AGENT_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/pi"

# Codex CLI
export CODEX_HOME="${XDG_DATA_HOME:-$HOME/.local/share}/codex"

# Editor
if [[ -n ${SSH_CONNECTION:-} ]]; then
  export EDITOR=vim
else
  export EDITOR=nvim
fi

# Rust
export RUSTUP_HOME="${XDG_DATA_HOME:-$HOME/.local/share}/rustup"
export CARGO_HOME="${XDG_DATA_HOME:-$HOME/.local/share}/cargo"
export RUSTUP_DIST_SERVER="https://rsproxy.cn"
export RUSTUP_UPDATE_ROOT="https://rsproxy.cn/rustup"

# Go
export GOPATH="${XDG_DATA_HOME:-$HOME/.local/share}/go"

# Bun
export BUN_INSTALL="${XDG_DATA_HOME:-$HOME/.local/share}/bun"

# Dart
export PUB_CACHE="${XDG_CACHE_HOME:-$HOME/.cache}/dart/pub-cache"

# Gradle
export GRADLE_USER_HOME="${XDG_DATA_HOME:-$HOME/.local/share}/gradle"

# NuGet
export NUGET_PACKAGES="${XDG_CACHE_HOME:-$HOME/.cache}/nuget/packages"

# npm and Yarn caches
export npm_config_cache="${XDG_CACHE_HOME:-$HOME/.cache}/npm"
export YARN_CACHE_FOLDER="${XDG_CACHE_HOME:-$HOME/.cache}/yarn"

# pnpm
export PNPM_HOME="$HOME/.local/share/pnpm"

# Neovide
export NEOVIDE_FORK=1

# PATH: add entries once, preserving their order.
for directory in "$HOME/.local/bin" "$GOPATH/bin" "$CARGO_HOME/bin" "$BUN_INSTALL/bin" "$PUB_CACHE/bin" "$PNPM_HOME/bin"; do
  [[ :$PATH: == *":$directory:"* ]] || PATH="$directory:$PATH"
done
export PATH
unset directory
