# Whitebox Analysis

## 目的

这个 playbook 描述当 case 进入 whitebox analysis 后该做什么，此时目标通常是解释机制、消除歧义，或解决 blackbox probing 无法收束的 claim。

它不是状态机。它默认 orchestrator 已经把当前轮次切换为 whitebox。

## Whitebox 用来做什么

当你需要完成这些事情时，使用 whitebox：

- 找到真正的 interceptor、guard 或 sink
- 解释 blackbox 信号为什么会出现
- 把真实的 boundary break 与噪声症状区分开
- 判断 claim 应该被 confirmed、rejected，还是交给 manual review

## Whitebox 问题清单

这一轮应回答：

- 实际处理输入的是哪条代码路径
- 哪个条件或 guard 造成了关键差异
- 观测到的效果是否真的归因于这个 claim
- 当前证据是否已经足以停止

## 常见分析动作

whitebox 常见动作包括：

- 从入口点一路追踪输入到 sink
- 检查 sink 周围的 guard 或 interceptor
- 比较脆弱路径与非脆弱路径
- 把 candidate trigger 缩小到最稳定的最小形式
- 捕获真正改变结果的精确条件

## 证据质量

优先选择能直接把效果与路径绑定起来的证据：

- 源码级 trace
- guard 检查
- 与 trigger 对齐的日志或 sanitizer 输出
- 最小化复现器加机制解释

不要把下面这些单独视为充分证据：

- 没有路径解释的 crash
- 没有稳定原因的症状
- 只能说明“似乎发生了什么”的证明

## 结果指导

whitebox 通常应以这些结果之一结束：

- claim 被 confirmed，并附机制解释
- claim 被 rejected，因为路径本身不支持它
- claim 需要 manual review，因为剩余分歧已经是判断问题，而不是机制问题

## 旧到新的映射

这个 playbook 浓缩了旧的 whitebox 相关材料：

- `references/core/verification-model.md` 中 whitebox 相关部分
- `references/workflow/retry-strategy.md` 中与分析相关的部分
