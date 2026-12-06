# 新机器初始化顺序

本仓库用 chezmoi 管理配置与 age 加密密钥，用 mise 安装系统软件包和开发工具。首次设置必须先由 chezmoi 解密并部署 mise 配置，再运行 mise bootstrap。

## 配置目录

mise 配置托管在 `dot_config/mise/`，应用后对应 `~/.config/mise/`：

```text
dot_config/mise/
├── config.toml                  # 开发工具版本与 setup task
└── conf.d/
    └── bootstrap-packages.toml  # pacman / Flatpak 软件清单
```

mise 自动加载 `~/.config/mise/conf.d/*.toml` 配置片段；`setup` task 保留在主 `config.toml`，因为它只负责串联少量初始化步骤。

## 首次设置

### 1. 准备最小前置工具

新系统需要先有 Git、mise、chezmoi 和 age，用于克隆仓库、运行初始化工具和解密 age identity。Arch/CachyOS 可先安装：

```sh
sudo pacman -S --needed git mise chezmoi age
```

### 2. 克隆并应用 chezmoi 配置

```sh
chezmoi init --apply https://github.com/aevre/dotfiles.git
```

首次应用时，passphrase 加密 age identity 的引导脚本会提示输入 passphrase，并将 identity 解密到 `~/.config/chezmoi/key.txt`。chezmoi 随后解密配置中的 age 密文并部署 `~/.config/mise/`。

可先用 `chezmoi diff` 查看将要部署的差异，再运行 `chezmoi apply` 应用。

### 3. 运行 mise bootstrap

chezmoi 部署 mise 配置后，再运行：

```sh
mise run setup
mise install
```

`mise run setup` 会依次安装 pacman 软件包、确保 Flathub system remote 已配置，再安装 Flatpak 应用。开发工具版本由 `config.toml` 的 `[tools]` 管理，使用 `mise install` 安装。清单包含 AUR helper `paru`；需要托管 AUR 软件时，在 `conf.d/bootstrap-packages.toml` 加入 `"aur:<包名>" = "latest"`。mise 的 AUR 包管理器要求 `paru` 或 `yay` 已安装。

## 日常更新

更新并应用 dotfiles：

```sh
chezmoi update
```

配置新增或修改软件包后，重新运行 `mise bootstrap --yes`。Arch/CachyOS 完整系统升级仍使用 `sudo pacman -Syu`，不要用 mise 只升级清单中部分 pacman 包。

## 安全说明

- passphrase、解密后的 age identity 和明文密钥不进入仓库。
- identity 文件保存在 `~/.config/chezmoi/key.txt`，权限限制为当前用户可读写。
- passphrase 加密 identity 需要外部 `age` 命令；chezmoi 内置 age 实现不支持 passphrase。
- 首次执行前应检查仓库内容；mise 对尚未信任的配置会要求显式 `mise trust`。
