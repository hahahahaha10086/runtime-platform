# Deployment Context Contract 草案

## 1. 文档目的

本文用于定义 `runtime-platform` 中 `deployment_context` 的契约语义。

它不是普通的部署记录，而是 deploy 阶段和 validate 阶段之间的标准桥接对象。

## 2. 设计目标

新的 contract 需要同时回答两类问题：

1. 部署结果

- 当前到底部署了什么
- 实际部署路径在哪里
- 当前环境是否已经运行、被阻塞、还是可恢复

2. 验证入口

- 当前是否可以进入 validate
- 如果还不能，卡在 target selection、recovery 还是 environment readiness
- 下一步建议动作是什么

## 3. 版本策略

建议采用兼容演进策略：

- `v1`: 兼容旧版 deployment 快照
- `v2`: 引入 canonical deployment / verification 结构
- `v3`: 引入 deploy target selection 和 recovery detection 语义

读取时应优先识别新字段，但不能因为缺少 v3 字段而拒绝旧 workspace。

## 4. V3 核心新增字段

### 4.1 部署对象相关

- `deployment_subject_type`
  表示这次真正部署的对象类型，例如：
  - `repo-root-service`
  - `submodule-service`
  - `generated-app`
  - `external-harness`
  - `custom-vuln-lab`

- `deploy_target_path`
  表示实际被部署的目录。它可以不同于 `project_root`。

- `target_scope`
  表示部署对象所在范围，例如：
  - `repo-root`
  - `submodule`
  - `generated-project`
  - `external`

- `subject_selection_reason`
  记录为什么选中了当前 deploy target。

### 4.2 候选目标相关

- `candidate_targets`
  记录候选目标列表。每一项建议包含：
  - `path`
  - `type`
  - `entrypoint`
  - `score`
  - `reason`
  - `selected`
  - `recoverability_status`

这个字段用于表达：

- repo root 不是最终 deploy target
- 存在多个可运行候选对象
- 当前需要 retarget，而不是直接 park

### 4.3 恢复态相关

- `recoverability_status`
  推荐枚举：
  - `running`
  - `stopped-but-recoverable`
  - `not-deployed`
  - `unknown`

- `historical_evidence`
  记录支持恢复判断的弱证据，例如：
  - 容器
  - 镜像
  - 网络
  - Compose 元数据
  - 构建产物
  - 端口配置
  - 历史日志

### 4.4 项目识别相关

- `project_classification`
  结构化记录仓库识别结果，例如：
  - `role`
  - `artifact_kind`
  - `runtime_model`
  - `build_model`
  - `confidence`

## 5. verification_ready 的 v3 扩展

`verification_ready` 仍然是 deploy -> validate 的核心门控对象。

在 v3 中建议至少包含：

- `can_verify`
- `reachable`
- `requires_manual_review`
- `preferred_validation_mode`
- `reason`
- `reason_code`
- `blocking_requirements`
- `suggested_next_action`
- `evidence`
- `deployment_status`

推荐的 `reason_code` 包括：

- `ok`
- `context-not-found`
- `environment-not-ready`
- `waiting-for-recovery`
- `waiting-for-target-selection`
- `manual-review-required`

## 6. 失败分类语义

推荐在 `failure_category` 中明确区分以下场景：

- `target-mismatch`
  表示当前 deploy target 选错了，但存在其他候选对象，应继续 retarget。

- `needs-harness-selection`
  表示 repo root 不是可部署对象，需要继续选择 example、demo 或 harness。

- `recoverable-stopped-deployment`
  表示部署资产仍然存在，只是当前停止，应优先恢复而不是重建。

- `precondition-not-met`
  只有在确认没有 repo-local target 且没有 recoverable deployment 时才应使用。

## 7. 关键语义约束

1. 仓库角色不等于部署对象

- `project_classification.role` 回答的是“这是什么仓库”
- `deployment_subject_type` 回答的是“这次实际部署谁”

2. `stopped-but-recoverable` 不等于 `not-deployed`

前者意味着应该进入 recovery 路径，后者才意味着需要从零开始部署。

3. `target-mismatch` 不应直接导致 parked

它应驱动 retarget，而不是被当作无解失败。

## 8. 消费规则

orchestrator、MCP tool、validate 阶段消费 `deployment_context` 时，不应只依赖单一字段，
而应优先组合判断：

- `deployment_status`
- `verification_ready.can_verify`
- `verification_ready.reason_code`
- `deploy_target_path`
- `candidate_targets`
- `recoverability_status`
- `failure_category`

## 9. 总结

`deployment_context` 已经不只是“部署快照”，而是“验证桥接对象”。

它必须稳定回答以下问题：

- 这次真正部署的对象是谁
- 当前环境是否可以直接验证
- 如果不能，是要 retarget、recover，还是补前置条件
- 当前有哪些证据支持这个判断
