# Capability: artifact

## Phase 3 Update: 补充的 Artifact 语义 

Artifact 分类工序必须要在完成“仓库分类”与“目标主体选择”后执行。因为同一个仓库存活的根目录可能会被定义成某种类型，但当前我们需要它落地的真实子目标可能是另一套模型。

### `artifact.framework-package` (框架代码包)

如果这个项目绝大部分精力都在向外辐射各种代码中间件接口、框架设计模板，并没有真正去维护并交付一个完全可独立的具象系统应用，请使用这一类。

部署含义：
- **不要**试图把该仓库的根目录当做一个活生生的最终业务服务。
- 请偏向去寻找相关的由模板生成的 App、演示Demo项目或强行构建个 Harness 来装载这玩意。

### `artifact.harnessed-library` (搭载 Harness 的库)

虽然项目根目录本体无可争议是一个干巴巴的代码库 (Library)，但是当你赫然发现这个项目本地里藏有能将其引用的测试用 Harness、演示、示例程序或测试程序时使用此类。

部署含义：
- 最终能被塞入布署验证跑道的必须是那个被找到的 Harness 应用，而不是库代码的根目录！
- 在记录上下文时，既要记录这个库本身，也要把那个 Harness 的明确路径登记下来。

## Phase 3 Update: Library 决策分化模型

切忌把天底下的 Library (库) 都当做同一种死物来对待。

应当遵循这套切分判断流：
- `artifact.library` (没自带测试代码的裸库)：这种通常要求外部构建单独的外部测试脚手架环境。
- `artifact.harnessed-library` (带有示范实例的原生代码库)：果断先将兵锋指向用其自带的相关本地样例进行部署验证。

这套逻辑是用来拯救诸如 `fastjson2` 等本质上只对外赋能，但如果代码仓库本身就带有很好的测试演示项目，不该上来就惨绝人寰地放弃让它强行进入外挂 Harness 的寻找死循环中去。

## 目的

识别目标仓库的 artifact 类型。artifact 类型决定应该使用哪种 deploy 路径、哪种 entrypoint，以及用什么标准来判断部署成功。

**前置要求**：先运行 `project-classification.md`。项目角色会决定下面这些 artifact 分类是不是适用的分析框架。

---

## 分类规则

### `artifact.source-built-server`

目标是基础设施级别的服务器或守护进程，必须先从源码编译才能运行。

信号：
- 项目角色是 `platform-core`（来自 `project-classification.md`）
- 构建系统是 autotools、CMake（且产物是 daemon binary）或自定义 Makefile
- 主文档写的是 `./configure`、`make`、`make install`，而不是 `docker-compose up`
- 交付物是带配置文件的 daemon binary，而不是 web 框架应用
- 项目有扩展 / 模块加载系统（`.so` 模块、动态插件）
- 示例：Apache httpd、nginx、MySQL、PostgreSQL、Redis、HAProxy、基于 OpenSSL 的服务器

部署方式：
- **权威路径**：逐步遵循 upstream build 文档（`./configure [options] → make → make install → 配置 daemon → 启动`）
- Docker 是 build / run 步骤的**执行环境**，不是部署模型本身
- 关键配置产物是服务配置文件（`httpd.conf`、`nginx.conf`、`my.cnf`），而不是环境变量或 compose 文件
- 如果是漏洞实验室部署，需要识别为了暴露目标攻击面必须加载的模块 / 插件，并显式配置它们
- 成功标准：daemon 进程正常运行、监听预期端口、按预期协议响应

需要预判的失败模式：
- 编译期开关遗漏：脆弱模块可能只有在显式加上 `./configure --enable-<module>` 时才会编译
- 模块未加载：模块可能编译成功，但若没有写入 server config 仍不会被加载
- 协议未启用：如果配置里没有打开对应协议，服务不会监听该协议（例如 `Protocols h2 http/1.1`）

---

### `artifact.web-service`

目标是业务层 HTTP 或 RPC 服务应用。

信号：
- 建立在 web framework 之上（Express、Django、Spring Boot、FastAPI 等）
- 依赖数据库、缓存等外部服务作为基础设施，但本身不产出基础设施
- 启动脚本里出现 `server`、`serve`、`listen` 或 `port`
- Dockerfile 或 compose 中暴露端口

部署方式：
- 默认模型是 Docker Compose 加端口映射
- 若存在 `existing-compose` 或 `existing-dockerfile`，优先复用
- 在宣称部署成功前，先确认服务在预期端口上能响应

---

### `artifact.library`

目标产出的是可链接 artifact，而不是可独立运行的进程。

信号：
- 没有主入口点或 server loop
- 构建产物是 `.jar`、`.so`、`.a`、`.dll` 或包索引产物
- “Deploy” 的含义是作为依赖被引入，而不是启动一个服务

部署方式：
- 不能独立部署，必须有 harness
- 在漏洞验证里，应找到或编写一个最小 harness 应用，用它导入该 library 并暴露脆弱代码路径
- 要明确把 harness 记录为测试产物，而不是该 library 的生产部署方式

---

### `artifact.cli-tool`

目标是执行一次就退出的命令行程序。

信号：
- `main()` 是唯一入口点，且没有 server loop
- 不存在长期监听端口或 daemon 行为
- 行为由参数或 flags 驱动

部署方式：
- 构建二进制后，在容器中用一个明确的测试调用去运行它
- **不要**把它当成 web service，参见 `guard.no-cli-as-web-service`

---

### `artifact.desktop-app`

目标依赖 GUI 环境或窗口系统。

信号：
- 依赖 Qt、GTK、Electron 或类似 GUI 框架
- 文档中没有 headless 模式

部署方式：
- 不要尝试自动部署，参见 `guard.no-desktop-auto-deploy`

---

## 决策顺序

1. 先看 `project-classification.md` 的结果：如果 `project_role = platform-core` 且 `build_model = autotools/cmake-daemon`，则归类为 `source-built-server`
2. 检查该项目是否把其他平台当作基础设施依赖（如果是，归为 `library` 或寻找 harness）
3. 检查 web framework 信号 → `web-service`
4. 检查是否表现为 daemon，但又不需要 source-build；如果它是框架型服务，仍归为 `web-service`
5. 检查是否是纯 CLI 行为 → `cli-tool`
6. 检查是否依赖 GUI → `desktop-app`

**只分配一种 artifact type。**

---

## Artifact Type → Deployment Approach 速查表

| Artifact type | 默认部署模型 | 配置权威来源 | 成功标准 |
|---|---|---|---|
| `source-built-server` | 源码构建 + daemon 启动 | 服务配置文件（`httpd.conf`、`nginx.conf`） | daemon 运行且协议可响应 |
| `web-service` | 容器 / compose | Env vars + compose / dockerfile | HTTP 健康检查通过 |
| `library` | harness 应用包裹 library | Harness 配置 | harness 能触发脆弱路径 |
| `cli-tool` | 构建二进制 + 受控调用 | CLI 参数 | 产出预期输出 |
| `desktop-app` | 手动 / 若支持则 headless | 应用配置 | 人工验证 |

---

## 使用规则

在每轮 deploy 的开头使用这个 capability，并且要在 `project-classification.md` **之后**。
artifact type 会直接影响 entrypoint 选择、guard 应用和成功标准定义。

Legacy source: `deploy_auto_skills/foundations/artifact/`

## See Also

- [project-classification.md](./project-classification.md)
- [architecture.md](./architecture.md)
- [deploy-target-selection.md](./deploy-target-selection.md)
- [recovery-detection.md](./recovery-detection.md)
- [entrypoint.md](./entrypoint.md)
