# Capability: entrypoint

## Phase 3 Update: 入口点选择必须唯“部署主体”马首是瞻

在还没有真正下定决心挑出目标“部署主体 (Deployment Subject)”之前，**绝对不允许**去全局海捞一遍所有的入口点来做优先级排序！

正确的流程逻辑必须是：
1. 给这个项目及其结构定性归类
2. 识别该套源码里的实体架构分布
3. 精准选定这轮验证要主攻的部署“主体”
4. 把那些仅针对并隶属于该“主体”的可用启动入口点提出来，再做评估倒排

这套顺序旨在保护系统绝不被诸如下列这些冒牌货混淆视听：一个负责跑测试脚本的附带 Compose 文件，或者随意建立只为拉起开发周边辅助环境的顶级目录 Dockerfile！

## Phase 3 Update: 选取 Compose 入口前的终极拷问

在选定某个 Compose 文件作为最终首发登台入口前，必须校验并同时通过下列每一条死规矩：
- 它到底能不能真实启动我们选出来的最终核心 Deployment Subject！
- 绝不能只是单纯用来跑展示或预览的在线文档网页。
- 绝不能只是为了挂载说明书和示例样板而在那里充门面。
- 必须与上游给出的部署最佳指引贴合，或者是能吻合本次攻击特定脆弱面的客制化定点实验室目标环境。
- 保证它能拉起那些将特定代码攻击平面暴露在网络端口上的服务，而不是仅仅起辅助周边设施的作用。

任何一项对不上，必须将其作降级剔除操作，并继续物色下述其他真实验证用的环境入口。

## Phase 3 Update: 辅助 Compose vs 正主 Compose

对于下面这类场景里发现的辅佐型 Compose 环境，除非明确接到了要打这些周边的任务，否则应把其被作为主目标的可能性无限调低：
- 渲染文档的手册查看器
- 预览基础环境堆栈
- 针对 Dev 研发专用的辅助基础设施
- 摆明了和本次脆弱性分析毫不手牵手的纯测试测桩
- 只起个边车网关作用的基座架构

经典反例甄别：
- 例如存在 `httpd/docker-compose.yml` 并且它是来把其各种 HTML 说明文档推上端口跑着玩的，那这绝对不是用来做这轮攻防真枪实弹跑 Apache Server 的终极凭证！
- 但是如果存有比如 `httpd/custom_env/docker-compose.yml`，其内在配置明细是去老老实实通过代码编译跑起了一个我们需要的带洞 HTTPD 原生业务，那就赶紧把它请上来做主将入口点！

## 目的

为当前轮次选择正确的 deploy entrypoint。entrypoint 决定 agent 如何调用、构建或启动目标。只要存在现成 entrypoint，就始终优先复用，而不是新生成。

## Entrypoint 类型

### `entrypoint.existing-compose`

仓库已经存在 `docker-compose.yml`、`docker-compose.yaml`、`compose.yml` 或 `compose.yaml`。

扫描位置（按顺序）：
1. 仓库根目录
2. `docker/`、`deploy/`、`ops/`、`infra/` 子目录
3. README 部署章节中提到的目录

使用条件：
- 文件存在，并且引用的是正确服务
- 镜像可由仓库自身的 Dockerfile 构建
- Compose 版本与当前 Docker 安装兼容

执行动作：
- 运行 `docker compose up --build` 或等价命令
- 在宣告成功前，仔细阅读 compose 输出
- 只要现有 compose 文件可用，就不要新生成 compose 文件

消歧方式：
- 如果存在多个 Compose 文件，按目录语义和文档引用优先级排序
- 检查 `.env`、override 文件或外部配置依赖
- 记录所有 `depends_on`，它们通常意味着必要的启动顺序

停止条件：
- 多个 Compose 文件相互冲突，且文档没有解释区别
- Compose 依赖外部配置，但找不到清晰来源

---

### `entrypoint.existing-dockerfile`

存在 `Dockerfile`，但不一定有 Compose 文件。

扫描位置（按顺序）：
1. 仓库根目录
2. 高价值服务子目录（尤其是 multi-service 仓库）
3. README、Compose 或 CI 引用的目录

使用条件：
- `Dockerfile` 存在且可构建
- 如果是 multi-service 仓库，要先确认该 Dockerfile 属于哪个服务，再构建

执行动作：
- 使用 `docker build -t <tag> .` 构建
- 如果 artifact 是 web service，则显式加端口映射运行
- 必须复用 Dockerfile 自己的安装命令与 lockfile 策略，不要擅自替换

停止条件：
- 存在多个 Dockerfile，但主 / 副关系不明确
- Dockerfile 明显只用于开发或测试（如 `Dockerfile.test`、`Dockerfile.dev`）

---

### `entrypoint.makefile`

存在 `Makefile`，并带有 `run`、`start`、`serve`、`up` 或 `deploy` 目标。

使用条件：
- Compose 和 Dockerfile 不存在，或者
- README 明确把 `make` 命令当作主入口

执行动作：
- 调用前先阅读 target 内容，检查它依赖哪些命令或环境变量
- 相比手工拼等价 shell 命令，更应优先使用 `make`
- 明确区分：deploy targets、dev targets、test targets 与 clean targets

停止条件：
- target 语义含糊不清
- target 会做高风险系统修改，但没有说明

---

### `entrypoint.script`

存在 shell 脚本（`start.sh`、`run.sh`、`deploy.sh`、`bootstrap.sh`、`run.ps1` 等）。

使用条件：
- 没有 compose 文件、没有 Dockerfile，也没有命名清晰的 Makefile target
- README 引用了该脚本，或它明显是标准启动路径

执行动作：
- 执行前先阅读脚本内容
- 检查所需 env vars、工作目录和假设依赖
- 如果脚本是 bash / sh，而当前环境是 Windows，先标记环境不匹配

停止条件：
- 脚本行为不透明，副作用很大
- 脚本依赖某个无法确认的外部环境

---

### `entrypoint.readme`

README 中给出了明确的 build / run 指令，但没有脚本、Dockerfile 或 Compose 文件。

使用条件：
- 其他 entrypoint 全部缺失
- README 带有可直接复制执行的 `Quick Start`、`Deployment` 或 `Install` 章节

执行动作：
- 按原文命令执行，执行前先补全其中的占位替换
- 将 README 步骤与仓库的真实文件结构做交叉核对

停止条件：
- README 过时、互相矛盾或明显不完整
- 关键步骤缺少必要上下文

---

### `entrypoint.ci-workflow`

CI 配置（`.github/workflows/`、`Jenkinsfile`、`.gitlab-ci.yml`）中包含权威的 build 步骤。

使用条件：
- README 很模糊，但 CI 配置里有规范环境准备、构建与测试命令
- 它只作为依赖和环境设置参考，而不是目标平台本身

执行动作：
- 提取相关 job steps，并翻译成当前本地 shell 的等价命令
- **不要**直接执行 CI 配置；应该把步骤适配到本地环境

---

## 决策顺序

1. 扫描 Compose 文件（根目录 → `docker/`、`deploy/`、`ops/`、`infra/`）
2. 扫描 Dockerfile（根目录 → 服务子目录）
3. 扫描是否存在合适的 Makefile target
4. 扫描 deploy 或 launch 脚本
5. 最后回退到 README 中记录的命令
6. CI 配置仅作为参考

**只要现有 entrypoint 可用，就绝不要新生成 entrypoint 文件。**

Legacy source: `deploy_auto_skills/foundations/entrypoint/`

## See Also

- [project-classification.md](./project-classification.md)
- [architecture.md](./architecture.md)
- [deploy-target-selection.md](./deploy-target-selection.md)
- [artifact.md](./artifact.md)
- [recovery-detection.md](./recovery-detection.md)
