# Capability: build

## 目的

在知道 architecture type 和 artifact type 之后，识别构建系统并应用正确的构建流程。构建系统决定依赖如何安装、项目如何编译，以及哪些命令是合法的。

## 构建系统画像

### `build.pnpm-workspace`

项目使用 `pnpm` 作为包管理器，且可能带有 workspace 布局。

触发信号：
- 存在 `pnpm-lock.yaml`
- 存在 `pnpm-workspace.yaml`
- `package.json` 中存在 `"packageManager": "pnpm@..."` 字段
- Dockerfile 或 CI 配置里调用了 `pnpm install` 或 `pnpm run`

分析步骤：
1. 确认项目是单 package 还是 workspace
2. 在 workspace 中定位目标 app 所在目录
3. 检查是否已有官方 Dockerfile 或 compose 文件正确处理了 pnpm
4. 判断安装和构建命令应在根目录执行还是子目录执行
5. 确认启动命令及其工作目录

决策规则：
- 一旦发现 `pnpm` 证据，就**不要**使用 `npm install`
- 一旦发现 workspace 证据，就**不要**假设根目录可以直接构建
- 如果存在使用 pnpm 的官方 Dockerfile，就严格沿用它的安装模式

风险：
- 在 pnpm workspace 上运行 `npm install` 会污染 lockfile，并可能静默安装出错误版本的依赖树
- workspace 的根目录 `package.json` 往往只是配置层，不是真正应用入口

适用的关键 guards：
- `guard.no-root-install-in-monorepo`
- `guard.reuse-official-config-first`

相关 capability：
- `architecture.monorepo`
- `entrypoint.existing-dockerfile`

---

### `build.cmake`

项目使用 CMake 作为主要构建系统，目标通常是原生二进制、系统服务或桌面应用。

触发信号：
- 根目录或其附近存在 `CMakeLists.txt`
- 存在 `CMakePresets.json`
- README 或 BUILD 文档中包含 `cmake` 或 `make` 命令

分析步骤：
1. 阅读 README / BUILD 文档，确认规范构建命令顺序
2. 阅读 `CMakeLists.txt`，理解产物类型（executable、library 等）
3. 判断输出是 binary、desktop app，还是具备网络能力的 service
4. 确认平台依赖（Linux / Windows / macOS、GUI、系统库）
5. 区分“可以构建”与“可以自动以容器服务部署”

决策规则：
- 默认把 CMake 项目视为 **build-type**，而不是 web-service 类型
- 结合 artifact capability 判断输出究竟是 desktop app、CLI 还是 service
- 在缺少额外信号时，**不要**自动生成容器部署方案

风险：
- 带网络功能的 CMake 项目并不自动等于 web service
- CMake 构建常常带有平台特定依赖，在通用容器里很容易失效
- 桌面 / GUI 目标（`Qt`、`GTK`、`Win32`）无法 headless 自动部署

适用的关键 guards：
- `guard.no-desktop-auto-deploy`（如果输出是 desktop app）

相关 capability：
- `artifact.desktop-app`
- `artifact.cli-tool`
- `playbooks/deploy/deployment-decision.md`

---

## 决策顺序

1. 检查 `pnpm-lock.yaml` 或 `pnpm-workspace.yaml` → `build.pnpm-workspace`
2. 检查 `CMakeLists.txt` → `build.cmake`
3. 检查 `mvnw` 或 `pom.xml` → Maven 构建（当前还没有独立 capability 页面；先参考 README）
4. 检查 `gradlew` 或 `build.gradle` → Gradle 构建（同上）
5. 检查 `Cargo.toml` → Rust / Cargo
6. 如果都找不到，记录这一缺失，并标记为需要人工复核

## 使用规则

在识别完 architecture type 之后、选择 entrypoint 之前使用这个 capability。
构建系统会决定哪些安装命令合法，哪些 entrypoint 可以安全使用。

Legacy source: `deploy_auto_skills/foundations/build/`
