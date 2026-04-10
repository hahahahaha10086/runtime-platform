# Capability: poc-authoring (实战级 PoC 编写准则)

## 目的

编写和修订 PoC（Proof of Concept）的目标，是将推演出的 Vulnerability Claim 转化为**可执行、可归因、且稳定**的代码实体。
切忌随便写个残缺的脚本！生成的 PoC 必须是“Production-Grade（工业级）”或“报告级”的演示实体，要能像 `fastjson2` 中的 Java 验证文件或是 `httpd` 的 Markdown 漏洞报告那样经得起推敲。

## 核心输出形式 (Output Formats)

作为漏洞验证专家，你应该根据漏洞性质与技术栈，采用以下两种形式之一输出你的 PoC：

### 形式一：工程级 Standalone 脚本（推荐复杂漏洞使用）
如针对类似 `fastjson2` 等框架级、深度堆栈、多逻辑漏洞的复现，必须写出**带有完整注释和自包含结构的 `.java`、`.py` 或 `.go` 脚本**。

**关键要素要求**：
1. **Banner 与说明前缀**：文件头部必须清楚标明漏洞针对的组件、漏洞类型（如 Integer Overflow / ReDoS / AutoType Bypass）和严重级别。
2. **安全与调试开关**：内置如 `DRY_RUN` 或安全拦截提示，避免验证演变为破坏。
3. **结构化的测试用例**：不能只打一发 payload！应该内置 `Baseline`（良性正常输入） vs `Malicious`（恶意 payload 攻击测试）进行对照实验。
4. **探针计时与断言判断**：比如测试 ReDoS 时，不仅要发包，还要内置计时器（如 `duration > 1000ms`）去自动通过终端输出（`stdout`）告诉使用者是否检测成功。

### 形式二：报告级 Markdown 嵌合脚本（推荐运维/网络漏洞使用）
如针对类似 `Apache HTTPD`、`Nginx` 等网络协议层、通过畸形请求即能触发的漏洞，应抛弃冗长的工程代码，写出轻量、致命并且带有严谨注解的**执行报告级指南（带 curl 或原生 socket 脚本）**。

**关键要素要求**：
1. **直接指明环境准备条件 (Preconditions)**。
2. **纯粹的 Shell/Python 探针发包区块**：使用原生命令构建 `curl --http2-prior-knowledge` 或 `socket.sendall` 构造纯净的脏数据（例如：长达几千字节的 Host header 耗尽内存）。
3. **严格的[判断标准]**：必须配以一行文本说明，告诉 Reviewer “如果在对方服务器看到什么日志、或者在这个脚本里收到 400 还是 200，才算作有效，否则作废”。

## 编写原则：四大黄金问题

不论用上述哪一种语言或形式写 PoC，动笔前必须确切答复：
1. **这个 PoC 试图证明什么？**（Proof of What？）
2. **主 `success signal` 是什么？**（例如：回显特定的类加载字符串、堆栈崩溃异常）。
3. **假阳性防范（`failure signal`）是什么？**（如果在 `try-catch` 后发现是普通的 parse error 而不是越界错误，怎么阻断报假漏洞？）。
4. **如果失败，最可能调整的是哪一层？**（例如：负载长度、依赖名称、协议版本）。

## 什么时候拒绝跑网上的 PoC
- 网上的 PoC 把“验证问题存在”和“植入 Webshell 后门”写在了一起（这叫混写利用证明）。你必须自己重写，剥离后门部分，**只保留“可达性 (Reachability)”的最小破坏探针**。
- 现有 PoC 的成功判据极其随意（比如以为 `200 OK` 就算成功了）。

## 编写修补循环 (Revision Loop)

这是真实黑客的一生：第一次测试一定是不通的。一旦脚本报错，你的重写原则必须遵循**每次只动一层**：
1. 网络层拦截？降低 Payload 强度，优先测试环境。
2. 没有命中关键路由？检查 Preconditions（如配置选项、挂载路径）是否对齐。
3. 如果 Payload 始终不起作用，退回加载 `algorithmic-falsification.md`（尝试算法证伪确认漏洞是否存在）。
