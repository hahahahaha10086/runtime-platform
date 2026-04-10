# Playbooks

这个目录存放 runtime platform 的策略文档。

当前 playbooks：

- `deploy/deployment-decision.md`
- `deploy/failure-correction.md`
- `validate/verification-routing.md`
- `validate/whitebox-analysis.md`

Playbook 回答的是这类问题：

- 应该优先哪条路径；
- 哪些信号需要比较；
- 失败应该如何解释；
- 当前轮次什么样的证据才足够强。

它们不负责：

- 状态迁移；
- 重试计数；
- 升级控制；
- 任务生成。
