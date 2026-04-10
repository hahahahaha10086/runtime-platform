# Capability: deploy-target-selection

## 目的

为当前验证轮次选择准确的部署主体（Deployment Subject）。

该能力需要回答的问题不同于仓库分类：
- 仓库分类（project-classification）回答的是“这是什么类型的代码库？”
- 部署目标选择（deploy-target-selection）回答的是“现在到底应该部署哪个具体对象？”

部署管道必须在执行 `project-classification.md` 与 `architecture.md` 后，并在进入 `entrypoint.md` 前，使用这项能力。

## 部署主体类型

在以下类型中精确选择一个作为部署主体：
- `repo-root-service` (仓库根目录服务)
- `submodule-service` (子模块服务)
- `generated-app` (生成式应用)
- `external-harness` (独立外挂测试桩)
- `custom-vuln-lab` (定制化漏洞实验室)

## 选择顺序

严格按照以下顺序评估候选目标：
1. 检查仓库根目录本身是否为一个可运行的服务。
2. 结合架构分析结果，检查根目录是否仅仅是一个包罗万象的聚合层。
3. 搜索仓库本地的且可运行的子模块（submodules）、样例（examples）、演示（demos）或测试应用。
4. 寻找能产出真实应用的生成脚本路径或项目模板脚手架。
5. 寻找明确标志为定制漏洞环境的实验室对象。
6. **只有**在上述所有选项都行不通时，才退而求其次选择基于外部环境的 Harness（测试桩）。

## 候选信号

将以下特征视作可运行部署目标的**强信号**：
- 明确的端口配置
- 专门的服务或后台启动命令
- 应用自己专用的 Compose 或 Dockerfile
- 框架引导加载配置（Bootstrapping files）
- 官方文档指明的具有实在意义的运行路径
- 此前成功遗留的构建产物或运行期构件

将以下特征视作需要进一步确认的**弱信号**：
- 仅有泛化命名的根目录 Compose 文件
- 仅仅是为了辅助开发所用的 Dockerfile
- 仅用于文档呈现或静态预览的服务
- 仅服务于 CI 测试编排的隔离文件

## 防御准则

绝对不能仅因为以下原因就选定目标：
- 仅仅是因为它在目录扫描中排第一
- 仅仅是因为它距离仓库根目录最近
- 仅仅是因为该路径里碰巧有个 Compose 文件
- 仅仅是因为它带 Docker 环境（而上游应用本来是主张源码构建型的）

当存在多个候选选项时，按照以下维度对它们进行打分并排序：
1. 与核心漏洞验证目标的相关度
2. 直接暴露攻击面的能力
3. 与官方上游文档意图的一致性
4. 重建该环境所需付出的代价成本差异

## 预期产出

该能力最终应当让你产明：
- 选定目标的类别（Deployment Subject Type）
- 选定目标的具体系统相对路径（deploy_target_path）
- 为什么它能击败其他候选者的确切说服性原因（subject_selection_reason）
- （当存在多个合理候选时）需要保留所有的被审视目标清单（candidate_targets）

## 失败预案 (Failure Categories)

当遇到无法选出目标或者目标冲突时，对应返回以下归类：
- `target-mismatch`：当前选定的目标是错的，但分明还有其他有效子模块和候选可以尝试。
- `needs-harness-selection`：仓库根目录不可部署，且压根没有任何代码迹象提供 Demo，此时必须在下一步切换成测试样例或测试脚手架的外部寻找逻辑。
- `precondition-not-met`：既没有可部署的本地仓库目标，也压根不存在对应的外部测桩线索。

## 经典案例分析

### `fastjson2`
- 项目角色: `library-with-example`（附带样例库）
- 部署主体建议选型: `submodule-service`（子模块业务服务）
- 高优选定目标应是: `example-solon-test` 等内部可以发号施令拉起验证的服务目录。

### `httpd`
- 项目角色: `platform-core`（核心平台软件底座）
- 部署主体很可能是由于外部指引生成配置的 `custom-vuln-lab`（漏洞黑盒化定点实验室）。
- 根目录那个只为了展示项目静态帮助页 HTML 文档的 Compose 绝对不能优先于真正通过编译运行二进制服务器的特制 Lab。

### `django/django`
- 项目角色: `framework-repo`（庞大的框架源码库）
- 部署主体肯定且绝不可能是仓库根目录。
- 必须要依托一份由脚手架生产代码跑出来的 `generated-app` (生成应用) 或外部注入专制的 Harness。
