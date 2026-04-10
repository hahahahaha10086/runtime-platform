# Capability: environment

## 目的

识别部署实际发生的运行环境。环境会决定哪些命令有效、哪些路径安全、哪些风险必须显式处理。

## 环境画像

### `environment.windows`

部署运行在 Windows 主机上，或者目标就是 Windows 主机。

触发信号：
- 用户明确指定目标为 Windows
- 执行环境显示为 PowerShell、CMD 或 `cmd.exe`
- 部署涉及 Windows 上的 Docker Desktop
- 项目提到 Windows 特定路径、注册表或 GUI

分析步骤：
1. 确认项目是在容器（Linux layer）中运行，还是原生运行在 Windows 上
2. 检查是否有脚本使用 bash、`systemctl`、`apt` 或 `chmod`，这些都应标记为 Linux-only
3. 如果项目有 Docker entrypoint，优先采用它，因为容器内部无论宿主是什么通常都运行 Linux
4. 如果没有 Docker 路径，则评估所有必要步骤是否存在 PowerShell 等价实现

决策规则：
- **不要**假设 bash 一定可用；不要直接用 `./script.sh`
- **不要**使用 `chmod +x`、`systemctl` 或 `apt`；它们属于 Linux-only
- 如果项目仅支持 Linux 且没有文档化的 Windows 替代路径，应标记为需要人工复核
- 跨卷挂载的脚本文件必须使用 LF 行尾，参见 `guard.windows-docker-io`

停止条件：
- 官方部署文档明确写着 Linux-only，且没有 Windows 路径
- 所有 entrypoint 都依赖 `bash` 或 `systemd`，且没有替代方案

相关 capability：
- `entrypoint.script`
- `guard.windows-docker-io`
- `guard.no-desktop-auto-deploy`

---

### `environment.linux`

部署运行在 Linux 主机上（通用 Linux）。

触发信号：
- 部署目标是通用 Linux 机器（VPS、裸机、云主机）
- 用户没有指定更具体的发行版

决策规则：
- 检查 `uname -m` 识别架构（amd64 还是 arm64），这会影响镜像选择
- 检查发行版使用 `apt` 还是 `yum`
- 检查是否存在 `systemd`（某些 README 中的运行命令依赖它）
- 在假设容器部署可行前，必须先确认 Docker daemon 可访问

---

### `environment.ubuntu`

Ubuntu 特定部署环境，通常是 Docker 宿主或干净 VM。

关键说明：
- 默认 shell 是 bash，bash 脚本通常无需修改即可运行
- 包管理器是 `apt` / `apt-get`
- `systemd` 通常存在，但在容器内部它未必是真正的 init 进程
- 很多 CI runner 都使用 Ubuntu，因此从 CI 迁移来的步骤通常可以直接复用

---

### `environment.wsl`

部署运行在 WSL（Windows Subsystem for Linux）中。

触发信号：
- 用户提到 “WSL” 或 “WSL2”，或者提到 Windows 里的 Ubuntu
- 路径中出现 `/mnt/c/` 之类的 Windows-to-Linux 挂载路径

特殊考虑：
- WSL2 通过 Windows 上的 Docker Desktop 集成自己的 Docker daemon
- 跨越 `/mnt/c/` 的文件系统访问性能很差，workspace 应尽量放在 WSL 自己的文件系统里（如 `~/`）
- 大多数情况下，网络端口会从 WSL2 自动转发到 Windows 主机
- 如果文件来自 Windows，脚本必须先转换为 LF 行尾，可用 `dos2unix`

决策规则：
- 优先把项目 workspace 放在 `/home/<user>/` 这类 WSL 文件系统，而不是 `/mnt/c/`
- 若 WSL 设置中启用了 Docker Desktop 集成，则可直接使用 Docker 命令

---

## 决策顺序

1. 如果用户或执行端是 Windows → `environment.windows`
2. 检查是否有 WSL 信号 → `environment.wsl`
3. 检查是否有 Ubuntu 特定 CI / setup 步骤 → `environment.ubuntu`
4. 否则默认按通用 Linux 处理 → `environment.linux`

## 使用规则

在每轮 deploy 开始时，且早于 env-probe 与 entrypoint 选择，先识别环境。
环境类型会决定哪些命令、路径与 guard 是适用的。

Legacy source: `deploy_auto_skills/foundations/environment/`
