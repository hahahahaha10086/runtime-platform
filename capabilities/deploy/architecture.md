# Capability: architecture

## Phase 3 Update: 架构分析必须指导部署目标（Deployment Subject）的选择

架构分析不仅用于判定仓库是 monorepo 还是 multi-service 布局。它还必须回答仓库根目录是否为准确的部署目标。

利用架构输出结果来决策：
- 仓库根目录是否仅仅是一个聚合层（aggregator）
- 是否应该选择一个可运行的子模块（submodule）作为替代
- 是否存在预生成的应用（generated app）或定制的漏洞实验室（custom vuln lab）
- 在选择入口点之前，是否需要对多个候选目标进行优先级排序

## Phase 3 Update: Monorepo 和 Multi-Service 防护墙

如果架构分析发现了多个可运行的候选目标，**绝对不要**立刻抓取最顶层的 Compose 文件或第一个 Dockerfile。

相反，必须：
1. 枚举所有候选部署目标（candidate targets）
2. 按照与验证目标的相关性进行优先级排序
3. 选定**唯一**的部署主体（deployment subject）
4. 只有完成上述步骤后，才去选择具体的入口点（entrypoint）

这对于以下场景至关重要：
- `library-with-example`（附带样例用法的包）类型的仓库
- 带有自定义实验室环境源码构建（source-built）服务器
- 内部同时包含样例工程的框架型（framework）仓库

## 目的

在选择入口点或 deploy 策略之前，先识别仓库的结构模式。架构类型决定根目录是不是 deploy 目标、真正可运行的应用位于哪里，以及需要防范哪些风险。

## 分类规则

### `architecture.monorepo`

这个仓库是由 workspace 工具管理的多包、多应用或多服务聚合体。

触发信号：
- 根目录存在 `pnpm-workspace.yaml`、`rush.json`、`turbo.json` 或 `nx.json`
- 存在 `apps/`、`packages/`、`services/` 或 `modules/` 目录
- 根目录 `package.json` 带有 `workspaces` 字段
- README 描述了多个 package、app 或子项目

分析步骤：
1. 识别 workspace 管理器（`pnpm`、`rush`、`turborepo`、`nx`）
2. 在 `apps/` 或等价目录中找到真正可运行的应用
3. 找到该应用自己的 entrypoint 与 build 配置
4. 确认根目录只是聚合层，而不是直接运行时
5. 如果存在多个候选 app，确定优先级

决策规则：
- **不要**在根目录直接安装或启动
- 先定位目标 app，再判断它的 build / run 方式
- 如果根目录存在编排文件（compose、Makefile），优先采用它

适用的关键 guards：
- `guard.no-root-install-in-monorepo`
- `guard.reuse-official-config-first`

相关 capability：
- `build.pnpm-workspace`（如果工具链是 pnpm workspace）
- `entrypoint.existing-compose`

---

### `architecture.multi-service`

这个仓库包含多个可以独立运行的服务，它们必须一起或按顺序启动。

触发信号：
- 存在多个服务目录：`frontend/`、`backend/`、`gateway/`、`worker/`、`agent/`、`server/`
- README 描述多个角色、容器或进程
- 存在覆盖多个服务的 compose 文件或编排脚本

分析步骤：
1. 先找到 compose 文件或编排入口
2. 识别所有服务角色（哪些必需，哪些可选）
3. 确认主入口点与服务间依赖顺序
4. 判断哪些服务是验证目标，哪些只是基础设施
5. 识别为了让 exploit surface 可达，哪些服务必须处于运行状态

决策规则：
- 优先使用 Compose 或等价编排方式，而不是单独逐个构建服务
- 如果仓库本质上是 multi-service，不要生成单服务 Dockerfile
- 对 multi-service 系统来说，单端口健康检查不足以证明系统已正确运行

适用的关键 guards：
- `guard.reuse-official-config-first`

相关 capability：
- `artifact.web-service`
- `entrypoint.existing-compose`

---

## 决策顺序

1. 检查根目录是否有 workspace 配置文件（`pnpm-workspace.yaml`、`rush.json`、`turbo.json`、`nx.json`）
2. 检查是否存在多个服务目录
3. 检查 README 是否描述多应用或多容器结构
4. 如果两类模式都不存在，则先按单服务或单 package 处理

如果同时存在 `monorepo` 与 `multi-service` 信号，应该同时记录二者；它们并不互斥。

## 使用规则

在每一轮 deploy 里，都应尽早使用这个 capability，并且早于 entrypoint 选择。
架构类型会收窄哪些 entrypoint 合法、哪些 guard 需要启用。

Legacy source: `deploy_auto_skills/foundations/architecture/`

## See Also

- [project-classification.md](./project-classification.md)
- [deploy-target-selection.md](./deploy-target-selection.md)
- [artifact.md](./artifact.md)
- [recovery-detection.md](./recovery-detection.md)
- [entrypoint.md](./entrypoint.md)
