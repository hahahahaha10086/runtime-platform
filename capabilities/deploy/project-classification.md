# Capability: project-classification

## See Also

- [architecture.md](./architecture.md)
- [deploy-target-selection.md](./deploy-target-selection.md)
- [artifact.md](./artifact.md)
- [entrypoint.md](./entrypoint.md)
- [recovery-detection.md](./recovery-detection.md)

## Phase 3 Update: 追加的项目角色分属 (Additional Project Roles)

### `role.framework-repo` (框架代码库)

仓库包含的是框架底层源码，并不是一个立即可用的成品组件。

触发信号：
- 官方上游文档通篇只在强调“如何将框架配置接入”或是“怎么应用生成器命令”
- 仓库向系统输出的是一堆可复用引用的宏观框架级库集模块
- 真正能拿来跑的 Web 实操应用一般只由那些框架模板生成

部署含义：
- **绝对不要**把库的根目录当作一整块完成上架的应用程序来对待并强启它
- 第一时间应转而寻找该项目附赠的生成式应用、实机演示Demo (demo project)，或是一份显式的测桩 (harness)

经典案例：
- `django/django`
- `top-think/framework`

### `role.package-repo` (依赖分发包仓库)

该仓库存在的首要意义是将某些数据或底层算力模型作为 Package 包发布向互联网，供其他项目去拉取利用。

部署含义：
- 针对这类生态的部署验证靶点，通常应该锚定那些挂载或调用该包的下游终端 App 或被造好的测试业务脚本，而不是这个用来给别家提供素材的包目录本身。

### `role.library-with-example` (附带了活蹦乱跳演示程序的代码库)

即便这套源码的主体确实是不具备独立启动进程的一坨静态函数库 (Library)，并且被你打上了标签；但你要细心留意这个仓库的开发作者是不是非常照顾大家地偷偷塞下了一套可以单独编译出执行文件的功能 Example 测试代码？

部署含义：
- 不要过早且不分青红皂白地抛出 “由于目标是个代码库所以要指望外部测试点”这句求助判定。
- 先在当前本地库的文件拓扑网里仔细寻找一番它是否已经自备好了相关的 Harness Example 工具工程，再去考虑求援的问题。

## Phase 3 Update: 代码角色不是部署目标 (Project Role Is Not Deployment Subject)

项目角色（Project role）负责回答问题——“这行代码在技术世界充当了个啥？”
部署目标（Deployment subject）负责回答问题——“当前在系统跑测试阶段，你必须命令 orchestrator 最终去启动运行哪一个程序部件？”

这两个概念密不可分但并不是等价的东西。

真实可能发生的出入情况举例：
- 这套源代码被认定是个 `library-with-example` 的仓库，但是当前被钦定的实体可能实际是一个独立的 `submodule-service` 测试子程序段文件。
- 一个底盘类的 `platform-core` 系统代码，要验证问题经常要启动它内里的某个作为黑盒调试暴露接口的 `custom-vuln-lab`（特制漏洞专供研究间）。
- 一个框架开发类 `framework-repo`，理所应当地需要运行被脚手架刚凭空建立投射下的一个 `generated-app`（骨架生成应用）作为攻防标靶测试位。

你必须在你那套统筹判断参数上下文里头（如 deploy context），把这俩参数切分开来看待并写上独立属性标语！

## Phase 3 Update: 防范盲点 5 (Trap 5)

### 陷阱 5: "既然在根目录发现有个 Compose 脚本，那它肯定就是被奉为唯一真理的主宰入口无误了！"

这句论断极具欺骗性，因为它是**大错特错的**！

横在代码仓头等席位的这个 Compose 配置脚本，大多时候仅仅用作下列无关痛痒的小事：
- 充作在局域网内展示其技术 API 的 Web Server 文档呈现环境。
- 提供那些让研发写 CI 环境时打着压测脚本好使的杂糅后台数据接口。
- 作为这整个复杂微服务内网环境里充当边车网关逆推的反代辅助服务器。
- 提供些搭建好基础架构配置（比如连个 mysql 数据外壳）供以验证参考用的虚假摆设范例。

所以在你盲目相信它的真身就是被要求查证出问题的那些靶点核心服务前，必须拿放大镜睁大眼弄清它挂在它旗下跑的主进程服务有没有涵盖住我们要求的核心防御薄弱面和业务主体组件！

## 目的

在做任何 deployment 决策之前，先明确 **这个项目在软件生态里扮演什么角色**。artifact classification（如 `web-service`、`cli-tool`）回答的是“它产出什么”；而 project classification 回答的是更深一层的问题：

> **这个项目本质上是什么项目，这意味着这里的部署究竟应该怎样进行？**

如果这里判断错了，后续每一个决策都会失效。一个源码编译型基础设施守护进程，如果仅仅因为仓库里有 Dockerfile 就被归类成 “Docker Compose 项目”，那么它会得到错误的 deploy 路径、错误的 entrypoint 逻辑、错误的成功标准，甚至错误的漏洞面理解。

**这一页必须早于 `artifact.md`、`entrypoint.md` 以及其他所有页面执行。**

---

## 分类维度

一份完整的 project classification 需要回答四个维度：

| 维度 | 要回答的问题 | 示例 |
|---|---|---|
| **Project Role** | 这个项目在软件生态里是什么角色？ | platform-core、platform-extension、application、library、toolchain |
| **Build Model** | 交付物是如何生成的？ | source-build、package-managed、container-native、prebuilt-binary |
| **Runtime Model** | 交付物在生产里是怎么运行的？ | daemon、web-app、cli、library-linked、embedded |
| **Deployment Authority** | 谁定义了权威 deploy 路径？ | upstream documentation、container registry、package manager、operator config |

---

## Project Role 分类

### `role.platform-core`

这个仓库本身就是平台、服务器或运行时，而不是它们的插件或扩展。

信号：
- 项目是知名基础设施组件（web server、database、message broker、runtime）
- 它有自己的 module / plugin 扩展模型
- 其他项目把它当作基础设施依赖
- 它的构建产物是 daemon、server binary 或 system service，而不是建立在其他平台之上的 library 或 app
- upstream 文档描述的是 `./configure`、`make install` 和 daemon 管理，而不是 `docker-compose up`

示例：Apache httpd、nginx、MySQL、PostgreSQL、Redis、OpenSSL、HAProxy、Kafka

部署含义：**权威部署路径是“文档驱动的源码构建 + daemon 配置”，而不是容器编排。** 容器 / Docker 可以作为执行环境适配器，但不是权威部署模型本身。

---

### `role.platform-extension`

这个仓库是某个 platform-core 的插件、模块或扩展。

信号：
- 项目明确指向宿主平台（例如 “mod_security for Apache”）
- 没有宿主平台时它无法独立运行
- 构建产物是 `.so`、`.dll`、module 文件或类似的链接产物
- 安装说明要求把文件放入已有平台安装中

示例：Apache 模块（mod_security、mod_rewrite）、PostgreSQL 扩展、nginx 模块、浏览器插件

部署含义：**没有一个可运行的宿主平台安装，就无法测试。** 测试环境必须先建立 host，再安装 extension，最后再配置。

---

### `role.application`

这个仓库是运行在基础设施之上的业务层应用。

信号：
- 基于框架构建（Spring Boot、Django、Rails、Next.js、Express 等）
- 把数据库、消息队列、缓存等作为外部基础设施依赖
- 存在面向不同环境的连接串、API key 等配置
- 部署说明偏向包管理器和容器编排

示例：公司 API 服务、SaaS 前端、内部工具服务

部署含义：标准容器编排通常适用。此时 `artifact.md` 中的分类（如 `web-service`、`cli-tool`）具有直接意义。

---

### `role.library`

这个仓库产出的是可链接 artifact，而不是可运行进程。

信号：
- 没有主入口点或 server loop
- 构建产物是 `.jar`、`.so`、`.a`、`.dll`、Python 包、npm 包
- “Install” 指的是作为依赖被引入，而不是启动服务
- 测试主要是导入 library 的单元测试，而不是针对运行中服务的集成测试

示例：fastjson2、log4j、OpenSSL 的 library 部分、工具型 npm 包

部署含义：**不能独立部署。** 若要验证漏洞，必须创建或找到一个使用该 library 的 harness 应用。

---

### `role.toolchain`

这个仓库产出的是构建工具、编译器或开发基础设施组件。

信号：
- 产物被用在其他项目的 build 阶段，而不是运行时
- 例如：compiler、build system、linter、code generator、test framework

部署含义：除非漏洞本身存在于该工具的执行路径中，否则它通常和漏洞验证关系不大。若要验证其 library / binary 输出，应寻找演示 harness。

---

## Build Model 分类

| Model | 识别信号 | 规范构建步骤 |
|---|---|---|
| `build.autotools` | `configure.ac`、`Makefile.am`、`autogen.sh`、文档中的 `./configure` | `./autogen.sh → ./configure [options] → make → make install` |
| `build.cmake` | `CMakeLists.txt` 是主构建系统，而非辅助工具 | `cmake . → make/ninja` |
| `build.maven` | `pom.xml`、`mvnw` | `mvn package / mvn install` |
| `build.gradle` | `build.gradle`、`gradlew` | `./gradlew build` |
| `build.cargo` | `Cargo.toml` | `cargo build --release` |
| `build.npm-package` | `package.json` 带 main / module 字段，但没有 server entrypoint | `npm pack / npm publish` |
| `build.container-native` | Dockerfile 是主要构建产物定义，而不是适配器 | `docker build` |
| `build.makefile-driven` | `Makefile` 是主构建协调器（不是由 cmake / autotools 生成） | `make <target>` |

**关键区别**：如果 `Dockerfile` 与 `configure.ac` 同时存在，那么 Dockerfile 只是一个**适配器**。真正的 build model 仍然是 `autotools`，而不是 `container-native`。Docker 是构建步骤的执行环境，不是构建系统本身。

---

## Runtime Model 分类

| Model | 描述 | 误分类后的失败模式 |
|---|---|---|
| `runtime.daemon` | 长生命周期进程，带配置文件，通常随系统启动 | 被当作容器化应用处理，导致配置管理和生命周期全错 |
| `runtime.web-app` | 典型 HTTP 应用，请求 / 响应生命周期 | 如果识别正确一般没问题；若端口 / 路由判断错会失败 |
| `runtime.linked-library` | 在别的进程运行时被动态或静态链接 | 无法独立运行，必须要 harness |
| `runtime.standalone-cli` | 运行一次后退出 | 被当作服务处理，测试框架会错 |
| `runtime.embedded` | 运行在别的进程地址空间里 | 需要考虑模块加载假设 |

---

## Deployment Authority

权威 deploy 路径由项目的真正维护者定义：

| Authority | 应该去哪里找 | 何时 Docker 会覆盖它 |
|---|---|---|
| Upstream documentation | README、INSTALL、官方文档站点 | 只有在 upstream 提供官方 Docker 镜像时才会被覆盖 |
| Container registry | DockerHub / GHCR 官方镜像及其文档 | 这时 Docker 镜像本身就是权威交付路径 |
| Package manager | `apt install`、`brew install`、`yum install` | 很少见；通常包管理器路径就是权威路径 |
| Operator config | upstream 没有 deploy 路径，需要 operator 自己写 | 自定义部署；必须非常谨慎地阅读所有配置 |

**规则**：如果 upstream 文档描述的是源码构建路径，而仓库又没有提供官方 Docker 镜像，那么 Docker 只是 operator 对那条路径的适配，而不是权威部署方法。真正权威的仍然是 source-build 文档。

---

## 分类输出

分类完成后，应在 `deployment_context.yaml` 中记录：

```yaml
project_classification:
  project_role: "platform-core | platform-extension | application | library | toolchain"
  build_model: "autotools | cmake | maven | gradle | cargo | npm-package | container-native | makefile-driven"
  runtime_model: "daemon | web-app | linked-library | standalone-cli | embedded"
  deployment_authority: "upstream-docs | container-registry | package-manager | operator-config"
  docker_role: "native-delivery | execution-adapter | not-applicable"
  vuln_lab_mode: true  # 如果是为了漏洞验证而部署，而不是生产环境
  notes: "<任何不明显但重要的分类理由>"
```

---

## 反模式：常见误分类陷阱

### Trap 1: “有 Dockerfile，所以它就是容器项目”

Dockerfile 只是执行适配器。很多基础设施项目（Apache、nginx、MySQL）都有社区编写的 Dockerfile，它们只是把 source-build 过程包进容器。Dockerfile 的存在并不会改变项目角色，也不会改变其权威 build model。

**检查点**：这个 Dockerfile 是 upstream 仓库自带的吗？还是后来别人加进去的？upstream 文档是否把 Docker 当作主部署路径？

### Trap 2: “有 CMakeLists.txt，所以主构建系统就是 CMake”

有些项目只在某个组件里使用 CMake，而主构建系统其实是 autotools 或 make。你必须识别哪个构建文件真正控制主交付物。

**检查点**：`INSTALL` 或 build 文档里，第一条构建命令写的是什么？

### Trap 3: “有 `server/` 和 `modules/` 目录，所以这是 multi-service”

基础设施守护进程项目经常会有 `modules/`、`server/`、`support/`、`buildconf` 这样的源码组织目录，但它们不是独立可部署服务。这和 `frontend/` + `backend/` 这样的 multi-service 应用完全不是一回事。

**检查点**：这些子目录产出的是独立可运行进程，还是最终链接进一个 daemon binary 的对象文件？

### Trap 4: “漏洞报告提到 web server，所以它就是 web-service artifact”

基础设施 web server（如 Apache httpd）和业务层 web-service 应用（如 Spring Boot API）是根本不同的部署目标。前者需要源码构建 + daemon 配置；后者通常用容器编排或包部署。

---

## 在 Deploy Pipeline 中的集成方式

```
project-classification（本页）
    ↓
artifact.md（它产出什么？）
    ↓
architecture.md（monorepo？multi-service？）
    ↓
build.md（哪种构建系统？）
    ↓
entrypoint.md（哪种入口点？）
    ↓
env-probe.md + environment.md
```

这一页的分类会直接喂给后续所有决策。尤其是：

- `project_role = platform-core` → **不要**默认使用 Docker Compose；先读 upstream build 文档
- `build_model = autotools` → 应该找 `./configure && make`，而不是 `docker build`
- `docker_role = execution-adapter` → Docker 是脚手架，不是部署目标
- `runtime_model = daemon` → 成功标准应是“daemon 运行并有协议响应”，而不是“container healthy”
- `vuln_lab_mode = true` → 版本钉住、配置面暴露和观测基础设施优先级更高

---

## 参考案例

**Apache httpd 源码仓库**：

```yaml
project_classification:
  project_role: "platform-core"
  build_model: "autotools"
  runtime_model: "daemon"
  deployment_authority: "upstream-docs"
  docker_role: "execution-adapter"
  vuln_lab_mode: true
  notes: "Docker wraps the autotools build and provides a controllable daemon environment
          on Windows. The authoritative deploy path is configure + make + manual httpd.conf
          configuration. mod_ssl, mod_proxy, mod_http2 are loadable modules within this
          daemon, not independent services."
```

这个分类可以避免：
- 把 Dockerfile 误当成权威 deploy 路径
- 把 `modules/` 误当作独立可部署服务
- 忽略真正关键配置是 `httpd.conf`，而不是环境变量或 compose 文件
- 忘记脆弱模块（如 mod_substitute、mod_proxy）必须先在配置中显式加载，才会成为攻击面的一部分
