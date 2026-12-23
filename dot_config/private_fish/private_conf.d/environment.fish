# XDG Base Directory
set -q XDG_CONFIG_HOME; or set -gx XDG_CONFIG_HOME $HOME/.config
set -q XDG_DATA_HOME; or set -gx XDG_DATA_HOME $HOME/.local/share
set -q XDG_STATE_HOME; or set -gx XDG_STATE_HOME $HOME/.local/state
set -q XDG_CACHE_HOME; or set -gx XDG_CACHE_HOME $HOME/.cache

# Pi
set -gx PI_CODING_AGENT_DIR $XDG_CONFIG_HOME/pi

# Codex CLI
set -gx CODEX_HOME $XDG_DATA_HOME/codex

# editor
if set -q SSH_CONNECTION
    set -gx EDITOR vim
else
    set -gx EDITOR nvim
end

# Rust mirror
set -gx RUSTUP_HOME $XDG_DATA_HOME/rustup
set -gx CARGO_HOME $XDG_DATA_HOME/cargo
set -gx RUSTUP_DIST_SERVER https://rsproxy.cn
set -gx RUSTUP_UPDATE_ROOT https://rsproxy.cn/rustup

# Go
set -gx GOPATH $XDG_DATA_HOME/go

# Bun
set -gx BUN_INSTALL $XDG_DATA_HOME/bun

# Dart
set -gx PUB_CACHE $XDG_CACHE_HOME/dart/pub-cache

# Gradle
set -gx GRADLE_USER_HOME $XDG_DATA_HOME/gradle

# NuGet
set -gx NUGET_PACKAGES $XDG_CACHE_HOME/nuget/packages

# npm and Yarn caches
set -gx npm_config_cache $XDG_CACHE_HOME/npm
set -gx YARN_CACHE_FOLDER $XDG_CACHE_HOME/yarn

# pnpm
set -gx PNPM_HOME $HOME/.local/share/pnpm

# PATH
fish_add_path \
    $PNPM_HOME/bin \
    $BUN_INSTALL/bin \
    $PUB_CACHE/bin \
    $GOPATH/bin \
    $CARGO_HOME/bin \
    $HOME/.local/bin
