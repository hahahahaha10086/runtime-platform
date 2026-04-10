# Capability: guard

## 目的

Guard 是用来阻断常见 deploy 误判的规则。在执行任何 deploy 动作前，都应检查所有适用的 guards。只要 guard 失败，就应停止当前路径并重新评估。

## Guard 目录

### `guard.reuse-official-config-first`

**规则：** 如果仓库中已经存在 `docker-compose.yml`、`Dockerfile` 或官方启动脚本，就使用它。不要再并行生成一套新的。

原因：生成式配置经常会把 build context、环境变量、端口绑定或卷路径弄错。官方配置里编码了很多 agent 看不到的决策。

违规示例：仓库里已经有一个 `docker-compose.yml`，但又额外写了一个服务名不同的新文件。

### `guard.no-root-install-in-monorepo`

**规则：** 如果项目是带 package workspaces 的 monorepo，就不要在根目录运行 `npm install`、`pip install` 或类似安装命令。

原因：在 workspace 管理的仓库（pnpm、npm workspaces、yarn workspaces）里，根目录安装可能会污染 lockfile，并安装出错误依赖树。

检查点：`pnpm-workspace.yaml`、`package.json` 中的 `workspaces` 字段、`.npmrc` 中的 workspace 设置。

### `guard.no-cli-as-web-service`

**规则：** 不要通过临时 HTTP server 或 reverse proxy 包装 CLI 工具，再把它暴露成 web service。

原因：CLI 工具并不是为长生命周期服务行为设计的。额外包裹会在 init、端口绑定和信号处理上引入未定义行为。

当 artifact 属于 `artifact.cli-tool` 时，应把它当作单次执行任务，而不是服务。

### `guard.no-desktop-auto-deploy`

**规则：** 不要尝试自动部署那些依赖图形环境的桌面应用。

原因：没有 headless 模式的桌面应用无法在 Docker 容器中启动，通常会在初始化或渲染阶段失败。

首先检查：这个 app 是否有 `--headless` 参数、test mode，或文档化的 CLI 替代路径？如果有，记录该路径；如果没有，把 deploy 标记为 `not-applicable`，并说明原因。

### `guard.env-persistence`

**规则：** 任何会影响已部署服务的环境变量、端口绑定或 build 参数，都必须在进入 validate 前写入 `deployment_context.yaml`。

原因：validate 轮次需要复现 deploy 成功时的那一套精确环境。如果 deploy 环境没有记录下来，validate 轮次就无法可靠地触达同一个服务。

### `guard.network-mirror`

**规则：** 如果当前环境位于受限网络之后，在拉取镜像前先配置 registry mirror。

原因：在受限网络里，来自 `registry-1.docker.io` 或其他公共 registry 的拉取往往会静默超时，随后引出“image not found”或“layer missing”之类误导性错误。

检查点：Docker daemon 的代理设置、企业镜像源 URL 或 `DOCKER_BUILDKIT` 配置。

### `guard.windows-docker-io`

**规则：** 在 Windows + Docker Desktop 环境下，验证文件行尾和卷挂载路径是否符合要求。

原因：
- 带 CRLF 行尾的 shell 脚本在 Linux 容器内执行时会报 `exec format error` 或 `/bin/bash^M: bad interpreter`
- Windows 上的卷路径需要使用正斜杠或 Docker Desktop 的路径翻译格式

检查点：
- 所有会被挂载或复制进容器的脚本都应先转换为 LF 行尾
- 共享 Windows 路径给 Docker 时，优先使用 `//c/path/...` 形式

Legacy source: `deploy_auto_skills/foundations/guard/`
