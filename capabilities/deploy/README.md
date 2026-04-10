# Deploy Capabilities

## Phase 3 Update

Recommended execution order:

```
project-classification -> architecture -> deploy-target-selection -> artifact -> recovery-detection -> build -> entrypoint -> env-probe -> environment -> guard
```

New capability pages:

- [deploy-target-selection.md](./deploy-target-selection.md)
- [recovery-detection.md](./recovery-detection.md)

These pages define:

- how to choose the real deployment subject for the current validation run
- how to distinguish `stopped-but-recoverable` from `not-deployed`
- how to avoid selecting helper Compose files as the primary deployment path

这个索引用来把 deploy 侧 capability 区域映射到各自的 runtime capability 页面。

旧的权威知识来源仍保留在：

- `deploy_auto_skills/foundations/`
- `deploy_auto_skills/ecosystems/`
- `deploy_auto_skills/foundations/env-probe/`

当前正在使用的 runtime 入口是：

- [deploy skill](../../skills/deploy/deploy-skill.md)

当前正在使用的策略 playbook 是：

- [deployment decision](../../playbooks/deploy/deployment-decision.md)
- [failure correction](../../playbooks/deploy/failure-correction.md)

## 流水线顺序

运行 capability 页面时请按这个顺序执行，顺序有意义：

```
project-classification → artifact → architecture → build → entrypoint → env-probe → environment → guard
```

---

## Capability 页面

### [project-classification.md](./project-classification.md)

**必须最先执行，早于其他所有页面。** 它负责识别项目的生态角色（platform-core、platform-extension、application、library、toolchain）、构建模型（autotools、cmake、maven、container-native）、运行模型（daemon、web-app、linked-library）以及部署权威来源（upstream-docs、container-registry）。这样可以避免把源码编译型基础设施守护进程误判为 Docker 项目。

### [artifact.md](./artifact.md)

分类交付物类型：`source-built-server`（源码编译型守护进程，如 httpd、nginx、MySQL）、`web-service`（基于框架的应用）、`library`（需要 harness）、`cli-tool`、`desktop-app`。每种类型都有各自的部署模型、配置权威来源与成功标准。应在 `project-classification.md` 之后执行。

### [architecture.md](./architecture.md)

识别仓库的结构模式：`monorepo`（pnpm workspace、rush、turborepo、nx）或 `multi-service`（多个可运行角色）。它决定哪些入口点是有效的，以及哪些 guard 需要生效。

### [entrypoint.md](./entrypoint.md)

选择正确的 deploy 入口点。变体包括：`existing-compose`（扫描根目录 + docker/ + deploy/ + ops/）、`existing-dockerfile`、`makefile`、`script`、`readme`、`ci-workflow`。每种变体都有扫描位置、消歧规则和 stop conditions。决策顺序必须严格遵守优先级。

## 工具

探测脚本位于 `tools/env-probe/scripts/`。使用方式见 `tools/env-probe/README.md`。
脚本包括：`run-probes.ps1`（入口）、`detect-host.ps1`、`detect-toolchain.ps1`、`detect-permissions.ps1`、`combine-probes.ps1`、`package-deployment-context.ps1`。

### [env-probe.md](./env-probe.md)

描述结构化探测 schema 与决策规则：Docker 可用性、compose 权限、GPU、兼容性提示等。它会调用 `deploy_auto_skills/foundations/env-probe/scripts/` 中的脚本。

### [environment.md](./environment.md)

描述运行环境画像与约束：`windows`（无 bash、Docker Desktop 路径）、`linux`（通用）、`ubuntu`（apt、bash）、`wsl`（文件系统放置、Docker 集成）。它决定应使用哪些命令与 guard。

### [build.md](./build.md)

识别构建系统并应用正确的构建流程：`pnpm-workspace`（避免 npm，按 workspace 感知安装）以及 `cmake`（原生二进制、平台相关、不能自动容器化）。

### [guard.md](./guard.md)

阻断常见 deploy 误判的规则：
- `reuse-official-config-first`
- `no-root-install-in-monorepo`
- `no-cli-as-web-service`
- `no-desktop-auto-deploy`
- `env-persistence`
- `network-mirror`
- `windows-docker-io`

## 使用规则

当当前轮次需要 deploy 知识时，使用这个 capability 索引。
只有在需要路径比较或失败解释时，才进入 deploy playbooks。
如果问题是状态迁移、重试策略之类的运行时控制问题，请转到 orchestrator 文档。
