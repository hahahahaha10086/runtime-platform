# Capability: env-probe (structured)

## 目的

在真正承诺某个部署方案之前，先运行结构化环境探测。原始探测输出可以把“目标机器上究竟装了什么、能访问什么、允许做什么”从猜测变成事实。

这个 capability 是对过程型 `env-probe.md` 的补充，它提供的是解释和记录探测结果的结构化 schema。

## 何时探测

**默认应该运行 probes。** 只有当以下条件全部成立时，才可以跳过：

- 本轮的 `deployment_context.yaml` 中 `env` 区域已有完整的 probe 结果
- 当前轮次与上次 probe 之间，目标机器上没有发生环境变更
- 当前出现的失败与环境无关（已有其他明确归因）

否则，下列任一情况**都必须运行 probes**：

- 第一次对某台机器进行部署（不管是本机 Docker、本机 WSL、局域网机器还是远程服务器）
- 环境能力未知或不确定（OS、Docker 版本、GPU、权限等）
- 上一轮失败的原因不明，且可能与环境有关
- 切换了部署目标（例如从本机换到远程，或换了 Docker 环境）

> **本机也需要探测。** 漏洞验证实验室最常见的场景就是在本地开发机上运行 Docker 或 WSL 进行部署。"本地"并不意味着环境已知——Docker daemon 权限、compose 版本、GPU 是否可用，这些都可能和预期不符。

### Library / Whitebox 项目豁免

当满足以下条件时，**跳过网络寻址类探针**（healthcheck、端口扫描、HTTP 探测）：

- `project_classification.project_role` 为 `library` 或 `toolchain`
- 或 `validation_mode` 为 `whitebox` 且项目没有服务入口点

此类项目**仍然需要**运行工具链环境探测（JDK 版本、Maven/Gradle 可用性、classpath 扫描等），以确保 PoC 可以正常编译执行。探测重心从"服务可达性"转移到"构建与执行环境完整性"：

```yaml
# Library 项目 probe 重点
tools:
  java: true
  maven: true      # 或 gradle
  node: false      # 无关
docker: false      # 不需要，除非 PoC 本身依赖容器
```

完成工具链探测后，直接填写：
- `build_status: "success"`（编译/测试通过后）
- `run_status: "not_applicable"`
- `healthcheck_status: "not_applicable"`
- `deployment_status: "library-ready"`
- `environment_confirmed: true`


## Probe 脚本位置

脚本位于：`runtime-platform/tools/env-probe/scripts/`（从 `deploy_auto_skills` 迁移后的新位置）

应在**真正执行部署的那台机器**上运行（本机部署就在本机运行）：

```powershell
# Windows / PowerShell
.\run-probes.ps1 -WorkspacePath <project-root> -OutputPath probe-result.json
```

然后把 `probe-result.json` 的内容贴回上下文。

## Probe 输出 Schema

```json
{
  "host": {
    "osFamily": "windows | linux",
    "distribution": "Ubuntu 22.04 | Windows 11 Pro | ...",
    "version": "...",
    "architecture": "amd64 | arm64"
  },
  "tools": {
    "docker": true,
    "dockerCompose": true,
    "python": false,
    "conda": false,
    "node": true,
    "pnpm": false,
    "java": false,
    "go": false,
    "cmake": false
  },
  "toolVersions": {
    "docker": "Docker version 24.0.5",
    "node": "v20.11.0"
  },
  "capabilities": {
    "supportsSystemd": false,
    "supportsBash": true,
    "supportsPowerShell": true,
    "hasGpu": false
  },
  "permissions": {
    "executionIdentity": "MACHINE\\user",
    "isElevated": false,
    "canWriteWorkspace": true,
    "canWriteTemp": true,
    "canWriteLogs": true,
    "canAccessDockerDaemon": true,
    "canRunCompose": true,
    "canManageServices": false
  },
  "compatibilityHints": []
}
```

## 基于 Probe 输出的决策规则

### Docker 可用性

| 条件 | 动作 |
|---|---|
| `tools.docker = true` 且 `permissions.canAccessDockerDaemon = true` | 容器部署可行 |
| `tools.docker = true` 且 `permissions.canAccessDockerDaemon = false` | 需要加 docker 组权限或以更高权限运行 |
| `tools.docker = false` | 必须使用原生进程部署 |

### Compose

| 条件 | 动作 |
|---|---|
| `tools.dockerCompose = true` 且 `permissions.canRunCompose = true` | 使用 `docker compose` |
| 否则 | 只能生成 `docker run` 命令，不要依赖 compose 文件 |

### 权限

- `permissions.isElevated = false` → 生成的脚本不能依赖管理员 / root 操作
- `permissions.canWriteWorkspace = false` → 在任何文件写入前先向用户显式预警

### GPU

- `capabilities.hasGpu = true` → 可考虑加入 docker GPU runtime 配置
- 否则 → 完全省略 GPU 配置

### Compatibility hints

| Hint | 含义 |
|---|---|
| `docker_installed_but_daemon_access_denied` | 需要先修复权限 |
| `workspace_not_writable` | 文件写入会失败，应先通知用户 |
| `probe_execution_failed:<script>` | 对应子 probe 失败；它输出的字段应视为不可靠 |

## 记录结果

在下发下一条 instruction 之前，把已确认的 probe 事实写入 `deployment_context.yaml` 的 `env` 区域。不要只把它们停留在对话上下文里。

Legacy source: `deploy_auto_skills/foundations/env-probe/SKILL.md`
