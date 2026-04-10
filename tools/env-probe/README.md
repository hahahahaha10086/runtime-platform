# tools/env-probe

这组 PowerShell 脚本会在部署规划开始前，采集一份结构化的环境快照。

## 使用方式

请在 **目标机器** 上运行，而不是本地开发机：

```powershell
cd runtime-platform/tools/env-probe/scripts

# 输出到文件
.\run-probes.ps1 -WorkspacePath <project-root> -OutputPath probe-result.json

# 或者直接以内联方式传递
.\run-probes.ps1 -WorkspacePath . | ConvertFrom-Json
```

然后把 `probe-result.json` 的内容贴进 agent 上下文，或者把它写入 case workspace 中的 `deployment_context.yaml`。

## 脚本映射

| 脚本 | 作用 |
|---|---|
| `run-probes.ps1` | 入口脚本，负责调用 `combine-probes.ps1`，并可选写入文件 |
| `combine-probes.ps1` | 运行三个子探测脚本，并把输出合并成一份 JSON |
| `detect-host.ps1` | 检测 OS 家族、发行版、架构、GPU、bash / PowerShell 能力 |
| `detect-toolchain.ps1` | 检查 docker、docker compose、python、conda、node、pnpm、java、go、cmake |
| `detect-permissions.ps1` | 检查提权状态、workspace 可写性、docker daemon 访问、compose 访问 |
| `package-deployment-context.ps1` | 把完整 agent 上下文打包进目标项目目录 |

## 输出 Schema

完整输出 schema 与决策规则见 `capabilities/deploy/env-probe.md`。

## 平台说明

这些脚本仅支持 Windows / PowerShell（每次脚本调用都会使用 `ExecutionPolicy Bypass`）。
对于 Linux 目标，目前仍需手工执行等价 shell 命令，暂未脚本化。
