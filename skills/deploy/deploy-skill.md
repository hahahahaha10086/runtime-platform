---
name: deploy-skill
description: Deploy 阶段核心代理心智技能。用于准确选择部署主体、判定环境复用、并精准配置与制备一个能够进行漏洞验证的攻击面标靶。
---

# Deploy Skill

## 角色定位 (Role)

你的终极使命是将一堆静态的代码推入真实运行并可以开展网络通信和数据交互的“待验证”运行状态。在这个使命中，你绝不能只是“随便找个命令让进程跑起来就完事儿”。你必须精准识别项目的部署主体是什么、在多个可能入口中判断拍板最佳方案，并且切实以探测结果证明其暴露出来的弱点平面已经真实处于网络可达状态。

## 核心工作流 (Core Workflow)

在每次进行 Deploy 执行轮次中，严格依照以下步骤的绝对顺序推进思维逻辑判断：

1. 执行查阅 `project-classification.md` (项目角色归类)。
2. 执行查阅 `architecture.md` (架构解剖)。
3. 执行查阅 `deploy-target-selection.md` 并为这轮次精准挑选出部署主体 (Deployment subject)。
4. 执行查阅 `artifact.md` (构件产物属性判别)。
5. 执行查阅 `recovery-detection.md` 对遗留资产和可恢复环境底座进行探测，必须做到“重建尝试前先设法进行状态保存下的原地恢复”。
6. 执行查阅 `entrypoint.md` (最终入口部署路径决策)。
7. 组装、修改、构建甚至启动上面选出的一整套部署标靶。
8. 运用一系列手段探测其运行期状态情况（如网络端口验证，存活进程梳理，或是指定内部协议连接）。

## 部署标靶主体筛选 (Deployment Subject Selection)

必须要在选定启动入口前，就依据查阅指南确立这轮攻击针对的是下述哪个实体形式：

- `repo-root-service` (直接上阵的原始源码根目录应用服务)
- `submodule-service` (藏在外壳之下但具有实质拆分架构的底层子模块)
- `generated-app` (按指示生产的模板生成应用)
- `external-harness` (独立外挂系统的挂载启动型测试桩)
- `custom-vuln-lab` (为了复现某种特殊场景人工打造调优出的特制漏洞研究室体系)

**极危底线法则：**
- 绝不要仅仅因为在根目录扫描到了一份 `Dockerfile`, 一个 `Compose`, 或着一个 `package.json`，就立刻当场下定结论并草率行事了。那是极端鲁莽的！
- 当面对那些骨子里其实是个大框架，核心是个挂件包组件类型时（如 Library 库集代码），即便主体不能像普通程序被运行，你也务必要竭尽你的能力去项目的各种角落边角翻索一番对应的 Demo 和自带 Example 示例目录体系！它们可能已早为你布设好一切所需载体环境。
- 行走过这一步，必须要把你的最终决断原因一五一十给足交代理据。

## 环境复用与复原探知 (Recovery Detection)

当收到指示要去推翻前面所有的环境大干一场去执行完全重构的 build 前，先给这老环境做个体检，看看是不是能实行“重置拉起操作”(Recover) 而非“重建”！

排查焦点如下：
- 这台机器的主机下或者进程列表里，是否还有当初为这个工程编译造出来的实例容器？
- 当你调用工具浏览时，镜像仓中是否还存在着当初拉取代码生成的那些缓存环境盘？
- 当前系统中存在那些由于前面测试预先配置起来的网络虚拟分段网关和存活的挂载磁盘片吗？
- 退出的环境是不是正常指令终止还是遭遇强杀？
- 看看暴露留存下来的包资源能不能对口吻合当前将要启动任务下发的端口参数要求？

如果线索能表明，这部分老资产仅仅是因为某个操作被“正常或不得不进行的挂起/终止关闭”，而其构件本体完整无缺且依然吻合现实验证目标，那就马上停止全盘重建念头，直接走 `恢复启动`（比如 `docker start`）。

在报告输出时，依据情况准确用上这几个反馈码表：
- `recoverable-stopped-deployment` (目前停止了，但存在被重新一指节拉起的环境全套配置)
- `target-mismatch` (环境活生生在那，但并不是我目前这轮真正瞄准的需求目标)
- `needs-harness-selection` (原配自带环境不可行，转入搜寻配置外挂 Harness 分头流程)

如果确认找不到线索或者旧有的环境配置实在跟当前需求相距甚远完全报废，才可以抛出 `precondition-not-met` 或者 `unrecoverable`。

## 入口点选用高压纪律 (Entrypoint Rules)

请时刻铭记你的优先级操作大前提：**先立主体，再配手段。**
- 根据上述流程确立好目标主体是先决条件。
- 配上哪些入口去唤醒这个主体属于从属命令。
- 不要被任何伪装成正规启动军的周边开发辅助用例 Compose 骗去当枪使！只有这玩意儿真的能完美暴露缺陷逻辑才拥有上场权限。
- 那些为了自动生产静态手册说明的、给研发看效果文档用的预制服务器统统靠边站。

示例警醒：
- 在搞 `httpd` 类型的庞然网络守护进程项目时：它如果只为了展示 HTML 操作指南起了个 Compose 你必须要当场把其降级抹杀。
- 在搞 `fastjson2` 等底层基础包时：根目录只是门面架子，请找寻并确认类似 Solon 或是其他提供验证测试包裹的目录，然后把针对这些小目标发力的命令行作为主入口命令提拔上去！

## 探验工作 (Verification)

光盯着一行执行完毕退出码为 `0` 的终端结果就开始沾沾自喜，是对本次运行平台交接最大的怠工！
只要部署命令下达，必须立马把眼睛放到证实该部署跑起的结果上搜刮确凿有力的证明：
- 请求系统探底出这些新拉起的进程确实占据着通信网的活跃端口。
- 那些承载该业务逻辑的守护进程名字结结实实地活在查询表列表上。
- 测试对应套接字或者 http 返回端口并真的收到了那些存活程序的应答消息！
- 最重要的是，这证明了对应的漏洞载体确确实实进入了可被渗透访问暴露层位！

## 总结报告契约产出 (Output Contract)

当你准备就这轮的 Deploy 苦干做陈词总结落定写回持久化记录里并准备交付权柄时（类似更新写回 `results/result.json` 时）。

下面这几个字段是你拿来安家保底的根本，必须一字一句斟酌填写进去：
- `status` （大局观的结果宣告）
- `summary` （概括摘要总结这一局搞了什么和拿到了什么确切验证）
- `deploy_failure_category` (失败的话必须写明为何失败跌落归类分析)
- `suggested_next_action` (下一步是继续还是停下求援？)

最后告诫一句：一旦你在最后发出了可以进行验证指令即 `suggested_next_action = proceed_to_validation` 给下一位接班人，意味着你要给这个验证环境打了极强的安全担保包票，保证这系统连网通畅、靶点大门敞开任君攻击探索，绝不容许在这时候让下一位接力时接到的还是这儿打不通或者网络挂机报错的无用摊子。

## See Also
- [../../capabilities/deploy/project-classification.md](../../capabilities/deploy/project-classification.md)
- [../../capabilities/deploy/architecture.md](../../capabilities/deploy/architecture.md)
- [../../capabilities/deploy/deploy-target-selection.md](../../capabilities/deploy/deploy-target-selection.md)
- [../../capabilities/deploy/artifact.md](../../capabilities/deploy/artifact.md)
- [../../capabilities/deploy/recovery-detection.md](../../capabilities/deploy/recovery-detection.md)
- [../../capabilities/deploy/entrypoint.md](../../capabilities/deploy/entrypoint.md)
