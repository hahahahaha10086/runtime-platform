# Capability: vuln-lab-scaffolding

## 核心原则

很多目标无法在“单机孤立状态”下暴露漏洞。脆弱代码路径只有在目标与其他服务交互时才会真正激活，例如 SMTP 接收端、后端代理目标、DNS 解析器、OAuth token endpoint 或数据库。

> **“目标服务跑起来了”不等于“攻击面可达”。只有当所有协议对端和依赖服务都存在，并且连线正确时，攻击面才真正可达。**

本能力规定如何识别实验环境所需脚手架、如何为每个依赖搭建最小实现，以及如何把这些依赖同时变成观测点。

## 什么时候使用

当 `project-classification.md` 或 case normalization 暴露出以下任一情况时，应使用本能力：

- 目标是协议级服务，需要对端参与才能完成交互，例如邮件服务、代理、联邦认证、身份服务
- 漏洞依赖在另一个系统上产生副作用，例如对外 exfiltration、回连、邮件投递
- 目标配置显式把流量路由到其他服务，例如 proxy backend、SMTP relay、LDAP directory、OAuth provider
- PoC 需要观测目标“向外发送了什么”，而不只是看目标“对外响应了什么”

## Step 1: 识别所需依赖

列出目标完成正常功能所需的全部外部服务。对每个依赖记录：

| Field | Questions to answer |
|---|---|
| Dependency type | 它扮演什么角色？协议对端、身份提供者、数据接收端、下游服务、基础设施？ |
| Protocol | SMTP、LDAP、HTTP、DNS、IMAP、gRPC、SQL、消息队列等 |
| Direction | 是目标主动连出去，还是依赖反过来联系目标？ |
| Observation value | 往返于这个依赖的流量，能揭示什么漏洞证据？ |
| Required behavior | 这个依赖需要正确响应，还是只需要接收并记录？ |

## 依赖类型分类

### `dep.protocol-peer`

目标处于双向协议的一侧，必须有一个合法对端。

例如：

- 邮件服务器（Postfix、Exim、Sendmail）需要 SMTP 接收端
- 联邦身份系统需要发起认证流的 service provider
- 依赖 DNS 的服务需要完成 MX、SPF、DKIM 解析
- IRC 服务端需要客户端或另一个 IRC 服务端

关键问题：**漏洞是在与对端交互时触发，还是在接收对端某个异常响应时触发？**

### `dep.proxy-backend`

目标是代理或网关，依赖项是被代理的后端。

例如：

- Apache httpd + `mod_proxy`
- nginx reverse proxy
- API gateway 对接下游微服务

关键问题：**问题发生在代理层、中转过程中，还是代理构造转发请求的方式上？**

### `dep.identity-provider`

目标依赖外部身份服务。

例如：

- SAML SP 需要 IdP
- OAuth client 需要 authorization server
- LDAP auth 需要 LDAP directory
- Kerberos client 需要 KDC

关键问题：**问题出在目标如何校验 IdP 响应，还是如何构造发往 IdP 的请求？**

### `dep.data-sink`

目标会向外部存储或日志系统发送数据，漏洞可能与“发了什么”或“发到了哪里”有关。

例如：

- 带 SSRF 的日志/回调系统
- Webhook 机制
- 向远端存储上传文件

### `dep.infrastructure`

目标依赖网络基础设施服务。

例如：

- DNS
- NTP
- Certificate Authority

## Step 2: 选择依赖满足策略

对每个依赖，选择能暴露攻击面的最小策略：

| Strategy | When to use | Examples |
|---|---|---|
| **Capture-only stub** | 只需要观察目标发出了什么，不关心依赖如何响应 | FakeSMTP、netcat listener、request-bin 风格 echo server |
| **Protocol stub** | 需要依赖正确说出协议，目标才会继续执行 | MailHog、mock OAuth server、简单 LDAP server |
| **Minimal real instance** | 只有真实协议行为才能触发漏洞，stub 无法复现 | 为 SPF/DKIM 交互类问题启动真实 Postfix，或为 DN 解析问题启动真实 LDAP |
| **Controlled replay** | 需要主动注入特定响应来触发漏洞 | Mitmproxy 拦截模式、自定义 TCP 响应脚本 |

最小足迹原则：总是优先选择最简单、仍足以暴露攻击面的方案。很多时候，一个 capture-only stub 比完整真实服务更干净，也更利于归因。

## Step 3: 常见协议的最小脚手架

### SMTP

```yaml
# MailHog：接收并展示所有 outbound 邮件
docker run -d -p 1025:1025 -p 8025:8025 mailhog/mailhog
```

把目标配置成 relay 到 `localhost:1025`。这样目标发出的每一封邮件都能被捕获和检查。

### HTTP backend

```python
from http.server import BaseHTTPRequestHandler, HTTPServer

class EchoHandler(BaseHTTPRequestHandler):
    def do_GET(self): self._echo()
    def do_POST(self): self._echo()
    def _echo(self):
        body_len = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(body_len)
        print("=== REQUEST ===")
        print(f"{self.command} {self.path}")
        for k, v in self.headers.items():
            print(f"  {k}: {v}")
        if body:
            print(f"  body: {body}")
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"echo-ok")

HTTPServer(("0.0.0.0", 9000), EchoHandler).serve_forever()
```

它会记录代理转发过来的每个 header 和 body，适合 `header-trust`、proxy injection、SSRF 等场景。

### LDAP

```bash
docker run -d -p 389:389 \
  -e LDAP_ORGANISATION="test" \
  -e LDAP_DOMAIN="test.local" \
  -e LDAP_ADMIN_PASSWORD="admin" \
  osixia/openldap:latest
```

对于注入测试，只填最小必要条目，不要复制生产 schema。

### DNS

可使用本地 `dnsmasq` 做简单解析，或用最小 `bind9`。如果测试 DNS rebinding，则使用可控 TTL 的本地服务。

### OAuth / OIDC stub

```bash
docker run -d -p 4444:4444 mockoon/mockoon-cli --data /data/oauth-mock.json
```

## Step 4: 接入实验网络

多服务实验环境至少做到：

1. 使用共享 Docker 网络
2. 先画出依赖图，明确谁连谁
3. 把目标配置到 stub / real instance，而不是生产或公网端点
4. 在打 payload 前，先用 benign probe 验证依赖互通

```yaml
networks:
  vuln-lab:
    driver: bridge

services:
  target:
    networks: [vuln-lab]

  smtp-stub:
    image: mailhog/mailhog
    networks: [vuln-lab]

  backend-echo:
    networks: [vuln-lab]
```

## Step 5: 把每个依赖当作观测点

每个 stub 或依赖服务本身也是一个观测仪器。对每个依赖都要定义：

- 看什么：什么流量模式能证明漏洞被触发？
- 去哪看：哪份日志、哪个端点、哪个抓包文件？
- 正常长什么样：先建立 benign baseline，再发攻击输入

例如：

- SMTP stub：看 MailHog UI 中异常 `RCPT TO`、注入 header、异常附件
- HTTP echo：比较正常请求与攻击请求转发到后端的 header 差异
- LDAP：比较实际构造出的 search filter 与预期 filter

## 在 `deployment_context.yaml` 中记录

```yaml
vuln_lab_scaffolding:
  dependencies_required:
    - type: "protocol-peer"
      protocol: "SMTP"
      fulfillment: "capture-only-stub"
      tool: "mailhog"
      endpoint: "smtp-stub:1025"
      observation_point: "http://smtp-stub:8025 (web UI)"
    - type: "proxy-backend"
      protocol: "HTTP"
      fulfillment: "capture-only-stub"
      tool: "custom-echo-server"
      endpoint: "backend-echo:9000"
      observation_point: "stdout of echo server container"
  network_name: "vuln-lab"
  baseline_verified: true
  notes: ""
```

## 相关能力

- `project-classification.md`：判断目标属于哪类，`source-built-server` 和 `library` 最容易漏依赖
- `artifact.md`：`library` 类型通常总要有 harness，本质上也是实验脚手架的一种
- `poc-authoring.md`：最终 PoC 要面向完整实验拓扑，而不只是单点目标
- `payload-derivation.md`：某些漏洞类型还需要读取依赖的真实配置来推导 payload

## Reference Cases

**Apache httpd vuln-4（header trust, h2c proxy）**  
目标是带 `mod_proxy` 的 httpd。真正可观察的点不在 httpd 外部响应，而在“它转发给 backend 的 header 长什么样”。因此需要一个后端 HTTP echo server 来接收并记录转发请求。

**Mail server open relay / header injection**  
目标是 Postfix 一类 SMTP 服务。没有接收端，SMTP 事务就不会完整结束，也无法观察到 envelope 和 header 注入行为。MailHog 是合适的最小脚手架。

**SSRF via user-controlled URL**  
目标是服务端取 URL 的 Web 应用。真正的证据是“目标向攻击者控制主机发起了出站请求”。因此必须准备一个带日志的外部接收端。
