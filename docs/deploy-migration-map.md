# Deploy Skill Migration Map v1

这份文档把旧的 `deploy_auto_skills/` 结构映射到新的 runtime-platform deploy 入口与 playbooks。

目标：

- 保留旧目录不被破坏；
- 避免对每个旧 skill 做一比一复制；
- 保留仍然有价值的 deploy 知识；
- 明确新的 runtime-platform 入口位置。

## 新的落点

- `runtime-platform/skills/deploy/deploy-skill.md`
  - deploy 侧入口
  - capability 索引
  - playbook 索引
  - 阅读顺序与输出形状

- `runtime-platform/playbooks/deploy/deployment-decision.md`
  - 策略选择
  - 路径比较
  - 复用还是 fallback 的判断指导

- `runtime-platform/playbooks/deploy/failure-correction.md`
  - 失败分类
  - 修正指导
  - retry 与 manual-review 信号

## 直接迁移

| 旧路径 | 新位置 | 说明 |
| --- | --- | --- |
| `deploy_auto_skills/playbooks/deployment-decision/SKILL.md` | `runtime-platform/playbooks/deploy/deployment-decision.md` | 直接改写成更精简的策略 playbook。 |
| `deploy_auto_skills/playbooks/failure-correction/SKILL.md` | `runtime-platform/playbooks/deploy/failure-correction.md` | 直接改写成更精简的修正 playbook。 |
| `deploy_auto_skills/playbooks/project-understanding/SKILL.md` | `runtime-platform/skills/deploy/deploy-skill.md` | 合并进 deploy skill 入口和 capability 索引。 |

## Capability 索引映射

下面这些旧 deploy foundations 不再保留为独立顶层文档。
它们的内容被吸收到了 `runtime-platform/skills/deploy/deploy-skill.md` 对应的 capability 索引里。

| 旧路径 | 新 capability bucket |
| --- | --- |
| `deploy_auto_skills/foundations/artifact/web-service/SKILL.md` | `artifact.web-service` |
| `deploy_auto_skills/foundations/artifact/cli-tool/SKILL.md` | `artifact.cli-tool` |
| `deploy_auto_skills/foundations/artifact/desktop-app/SKILL.md` | `artifact.desktop-app` |
| `deploy_auto_skills/foundations/architecture/monorepo/SKILL.md` | `architecture.monorepo` |
| `deploy_auto_skills/foundations/architecture/multi-service/SKILL.md` | `architecture.multi-service` |
| `deploy_auto_skills/foundations/entrypoint/existing-compose/SKILL.md` | `entrypoint.existing-compose` |
| `deploy_auto_skills/foundations/entrypoint/existing-dockerfile/SKILL.md` | `entrypoint.existing-dockerfile` |
| `deploy_auto_skills/foundations/entrypoint/makefile/SKILL.md` | `entrypoint.makefile` |
| `deploy_auto_skills/foundations/entrypoint/script/SKILL.md` | `entrypoint.script` |
| `deploy_auto_skills/foundations/entrypoint/readme/SKILL.md` | `entrypoint.readme` |
| `deploy_auto_skills/foundations/entrypoint/ci-workflow/SKILL.md` | `entrypoint.ci-workflow` |
| `deploy_auto_skills/foundations/env-probe/SKILL.md` | `deploy-skill.md` 中的环境探测支持 |
| `deploy_auto_skills/foundations/environment/windows/SKILL.md` | `environment.windows` |
| `deploy_auto_skills/foundations/environment/linux/SKILL.md` | `environment.linux` |
| `deploy_auto_skills/foundations/environment/ubuntu/SKILL.md` | `environment.ubuntu` |
| `deploy_auto_skills/foundations/environment/centos/SKILL.md` | `environment.centos` |
| `deploy_auto_skills/foundations/environment/wsl/SKILL.md` | `environment.wsl` |
| `deploy_auto_skills/foundations/build/pnpm-workspace/SKILL.md` | `build.pnpm-workspace` |
| `deploy_auto_skills/foundations/build/cmake/SKILL.md` | `build.cmake` |
| `deploy_auto_skills/foundations/guard/reuse-official-config-first/SKILL.md` | `guard.reuse-official-config-first` |
| `deploy_auto_skills/foundations/guard/no-root-install-in-monorepo/SKILL.md` | `guard.no-root-install-in-monorepo` |
| `deploy_auto_skills/foundations/guard/no-cli-as-web-service/SKILL.md` | `guard.no-cli-as-web-service` |
| `deploy_auto_skills/foundations/guard/no-desktop-auto-deploy/SKILL.md` | `guard.no-desktop-auto-deploy` |
| `deploy_auto_skills/foundations/guard/env-persistence/SKILL.md` | `guard.env-persistence` |
| `deploy_auto_skills/foundations/guard/network-mirror/SKILL.md` | `guard.network-mirror` |
| `deploy_auto_skills/foundations/guard/windows-docker-io/SKILL.md` | `guard.windows-docker-io` |

## 生态专项 Skills

旧的生态专项 deploy skills，在 v1 中刻意不再保留为 runtime-platform 下的独立文档。

| 旧路径 | 新落点 |
| --- | --- |
| `deploy_auto_skills/ecosystems/fastapi/SKILL.md` | 按适用情况折叠进 `artifact.web-service`、`entrypoint.*` 和 deploy playbooks |
| `deploy_auto_skills/ecosystems/langgraph/SKILL.md` | 按适用情况折叠进 `artifact.web-service`、`entrypoint.*` 和 deploy playbooks |
| `deploy_auto_skills/ecosystems/nextjs/SKILL.md` | 按适用情况折叠进 `artifact.web-service`、`entrypoint.*` 和 deploy playbooks |
| `deploy_auto_skills/ecosystems/php-monolith/SKILL.md` | 按适用情况折叠进 `artifact.web-service`、`architecture.*` 和 deploy playbooks |
| `deploy_auto_skills/ecosystems/spring/SKILL.md` | 按适用情况折叠进 `artifact.web-service`、`entrypoint.*` 和 deploy playbooks |

## 旧 Registry 文档

`deploy_auto_skills/registry/` 下的文档是旧系统的支撑材料。
它们不会一比一迁移到新的 deploy skill 表面。

其中有价值的思想被拆分到了：

- `runtime-platform/skills/deploy/deploy-skill.md`
- `runtime-platform/playbooks/deploy/deployment-decision.md`
- `runtime-platform/playbooks/deploy/failure-correction.md`
- runtime-platform 的 contracts 与 orchestrator 文档

## 新结构的阅读顺序

1. `runtime-platform/skills/deploy/deploy-skill.md`
2. `runtime-platform/playbooks/deploy/deployment-decision.md`
3. `runtime-platform/playbooks/deploy/failure-correction.md`
4. `runtime-platform/docs/skill-boundaries-v1.md`
5. `runtime-platform/docs/runtime-orchestrator.md`

## 经验法则

如果旧内容回答的是：

- “这个 deploy skill 能做什么？”
  那就映射到 capability 索引；

- “我们该选哪条 deploy 路径？”
  那就映射到 `deployment-decision.md`；

- “deploy 失败后应该如何修正？”
  那就映射到 `failure-correction.md`；

- “什么时候该改变 case 状态？”
  那就不要放进 deploy skill 或 playbooks；那属于 orchestrator。
