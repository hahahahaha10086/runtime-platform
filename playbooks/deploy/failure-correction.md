# Failure Correction

## 目的

这个 playbook 用来帮助 agent 解释 deploy 失败，并判断问题属于错误假设、错误入口点、环境约束，还是 build / run 不匹配。

它是修正指南，不是状态机。

## 何时使用

当一次 deploy 尝试失败，或产出了过弱的结果时，使用这个 playbook。

## 首要问题

先问这几个问题：

1. 入口点选错了吗？
2. 架构分类做错了吗？
3. 是否漏掉了 repo-owned 的 deploy 流程？
4. 是否误读了构建工具或包管理器？
5. 是否忽略了环境或权限事实？
6. 失败是因为执行问题，而不是理解问题吗？

## 常见修正类型

### Phase 3 Update: Target Selection Failure (`waiting-for-target-selection` / `target-mismatch`)

当仓库根目录无法部署，且返回原因包含上述内容时，使用这一类。

修正方式：

- 不要在根目录循环尝试 build / compose。
- 检索上下文的 `candidate_targets`（如子模块或 examples）。
- 退回 Target Selection 阶段，在平级或子目录选定真实可执行对象，并更新 `deploy_target_path` 后重试。

### Phase 3 Update: Recovery Failure (`waiting-for-recovery` / `recoverable-stopped-deployment`)

当环境资产（容器、网络）已存在但当前处于被停止或暂停状态时，使用这一类。

修正方式：

- **绝对不要**执行无脑的 `rm`、`down -v` 等抹除已有现场破坏残留证据的操作。
- 识别 `recoverability_status`。
- 直接改为使用 `docker start` 或原有的 `docker-compose up` 将环境拉回到 running 状态（完成“状态恢复”而非“全新构建”）。

### Wrong Entrypoint

当仓库其实已经提供了更好的官方路径，但 agent 选了一个生成式或较弱路径时，使用这一类。

修正方式：

- 回到入口点发现阶段；
- 优先采用官方或文档化路径；
- 避免重复走同一条错误路径。

### Wrong Architecture Assumption

当仓库被当成单服务项目处理，但实际上是 monorepo 或 multi-service 应用时，使用这一类。

修正方式：

- 重新检查架构信号；
- 切换到 monorepo 或 multi-service capability；
- 阻止根目录安装这类错误假设继续扩散。

### Environment Constraint

当失败由权限、Docker 访问、文件系统限制或平台特有限制造成时，使用这一类。

修正方式：

- 更新 deploy 事实；
- 选择兼容路径；
- 如果约束无法安全绕过，则请求人工复核。

### Build or Run Mismatch

当仓库识别本身没有问题，但所选路径在当前环境里并不能真正 build 或 run 时，使用这一类。

修正方式：

- 保留正确的仓库理解；
- 切换 deploy 策略；
- 不要把这种失败错误地回退成 project-understanding 错误。

## 输出形状

修正摘要应保持简洁：

- `failureCategory`
- `wrongAssumption`
- `correctionAction`
- `shouldRetry`
- `requiresManualReview`
- `reasoningSummary`

## 不在范围内

不要在这里放入：

- retry counters
- terminal decisions
- validation routing
- whitebox escalation
- orchestrator transitions
