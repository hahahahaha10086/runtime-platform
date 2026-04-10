# Skills

这个目录存放 runtime-platform 的 skill 入口文件。

当前入口：

- [deploy/deploy-skill.md](./deploy/deploy-skill.md)
- [validate/validate-skill.md](./validate/validate-skill.md)

这些文件刻意保持轻量。它们会把 agent 引导到：

- 存放原子知识的 capability 分类；
- 存放策略偏好的 playbooks；
- 当前轮次应读取和写入的 contracts。

Capability 索引位于：

- [../capabilities/deploy/README.md](../capabilities/deploy/README.md)
- [../capabilities/validate/README.md](../capabilities/validate/README.md)

它们不应包含：

- orchestrator 状态迁移；
- 重试计数；
- 升级阈值；
- 终态 case 逻辑。
