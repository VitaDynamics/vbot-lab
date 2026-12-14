# VBOT Lab Agent 指令

<p align="center"><a href="AGENTS.md">English</a> | 中文</p>

帮助用户开发 VBOT EDU／DEV 机器人应用。根据任务按需读取相关资料；本仓库不是设备运行时。

## 任务路由

| 用户任务 | 从这里开始 |
| --- | --- |
| 检查或搭建开发环境 | [vbot-dev-setup](skills/vbot-dev-setup/SKILL.zh-CN.md)，再查阅[环境指南](docs/getting-started/README.zh-CN.md) |
| 配置 vbot 设备 shell 或检查 Aorta／ROS 2 访问 | [设备环境](docs/getting-started/device-environment.zh-CN.md)、[vbot-dev-setup](skills/vbot-dev-setup/SKILL.zh-CN.md)与[接口范围](docs/interfaces/aorta-ros2.zh-CN.md) |
| 查找开放能力、选择接口 | [能力索引](catalog/README.zh-CN.md)，再读取对应接口文档 |
| 选择应用／SDK 版本或核对兼容性 | [版本与兼容性](docs/compatibility.zh-CN.md)、[发布配置](catalog/release.zh-CN.md)，再查阅所链接的 SDK 指南 |
| 读取硬件遥测或相机数据 | [传感器](docs/interfaces/sensors.zh-CN.md)或[相机](docs/interfaces/cameras.zh-CN.md)，只选择所需数据流 |
| 检测人体、见人问候或使用人体关键点 | [感知接口](docs/interfaces/perception.zh-CN.md)|
| 接收本体／UWB 音频或输入结束事件 | [audio](docs/interfaces/audio.zh-CN.md)，统一音频帧与 UWB 输入结束 |
| 观察或控制运动 | [运动](docs/interfaces/locomotion.zh-CN.md)，区分状态／报告订阅与控制输入 |
| 观察系统／显示状态或使用耳灯 | [系统与外设](docs/interfaces/system-peripherals.zh-CN.md) |
| 编排、执行或追踪 RCP 任务 | [DAG 编写](docs/guides/rcp-dag.zh-CN.md)、[RCP 预设目录](docs/guides/rcp-presets.zh-CN.md)，再看 [RCP](docs/interfaces/rcp.zh-CN.md)；区分预设 Goal 与节点，保留资源和生命周期约束 |
| 选择身体／头部轨迹、屏幕表情或灯光模式 | [设备资源](docs/resources/README.zh-CN.md)；RCP 节点字段见 [NodeCommand 参考](docs/interfaces/rcp-commands.zh-CN.md) |
| 检查里程计、建图／保存地图或定位 | [建图与定位](docs/guides/mapping-localization.zh-CN.md)，区分只读检查与模式切换 |
| 开发 VPP 应用或打包 `.vbot` | [VPP 应用开发](docs/development/README.zh-CN.md#vpp-应用开发)，使用 [VBOT VPP Studio](https://github.com/VitaDynamics/vbot-vpp-studio) 的能力目录、模板和示例 |
| 创建／扩展 Python 或 C++ 应用，或组合数据流 | [vbot-app-dev](skills/vbot-app-dev/SKILL.zh-CN.md)、[健康监测 Blueprint](blueprints/health-monitor/README.zh-CN.md)及[应用模板](templates/README.zh-CN.md)；保留所选语言与已有项目，使用对应 SDK 指南和能力参考 |
| 设备重启后自动启动用户程序 | [用户程序自启动](docs/guides/user-autostart.zh-CN.md)，保留已有启动命令，区分开机启动与崩溃恢复 |
| 了解设备或连接设备 | [设备指南](docs/robots/README.zh-CN.md)，先确认用户的设备类型 |
| 查看机器人模型、关节或 URDF | [Vbot Viewer](docs/guides/vbot-viewer.zh-CN.md)，再查阅[机器人模型](assets/robots/README.zh-CN.md)；先读取 model.json 可用状态，不假定本地模型文件存在 |
| 查找背部安装尺寸或机械臂转接板 CAD | [机器狗共用背部安装参考](docs/hardware/quadruped-common/back-mounting.zh-CN.md)，适用于 foot_quadruped 与 wheel_quadruped，不适用于 foot_humanoid；不把机械适配等同于负载或机械臂控制支持 |
| 获取帮助或整理问题反馈 | [社区与支持](docs/community/README.zh-CN.md)，整理最少且脱敏的反馈供用户审阅，不自动发帖 |
| 编写或注入设备 Skill／AGENTS.md | [设备内容 API](docs/interfaces/agent/content-api.zh-CN.md)，不是开发者侧 Skills |
| 为设备 Agent 注册或配置外部 MCP 服务 | [MCP 连接配置 API](docs/interfaces/agent/mcp-config.zh-CN.md)，再读[工具契约](docs/interfaces/agent/http-mcp.zh-CN.md)；使用运行时可达的 URL，确认发现结果后再开始新 Turn |
| 修改 VBOT Lab 仓库 | [贡献说明](CONTRIBUTING.zh-CN.md)与相关测试 |
| 定位应用环境或收不到数据的问题 | [vbot-diagnose](skills/vbot-diagnose/SKILL.zh-CN.md)，再读[分层诊断](docs/development/diagnostics.zh-CN.md)；显式选择层级，不自动连接设备 |

在其他应用工作区使用时，遵循 [Agent 快速开始](docs/agents/README.zh-CN.md)。
使用链接 Skill 的相对资源前，先解析其实际所在的仓库路径。

## 事实与范围

- V1.7.0-9 应用开发使用 `release/V1.7.0`，按[快速开始](docs/getting-started/README.zh-CN.md)操作。搭建前确认当前分支，保留本地修改，不擅自替换为 `main`、旧版本正式分支或 tag；用户自行创建的应用分支可基于该正式分支。
- 当前发布对象为 EDU、DEV 系列的 `foot_quadruped`。两个系列共用文档中的软件接口、Schema、SDK 与 Recipes，选择相同的 `robot_type`，保留现有 `edu` 路径与包名。其他设备类型处于规划阶段，共用硬件或连接指南不改变这一范围。
- 当前适配的机器人应用版本为 `V1.7.0-9`，由设备配置的 `supported_application_versions` 明确列出；`application_version` 记录默认配套版本 `V1.7.0-9`，不代表完整兼容清单。应用版本与 SDK、Schema、系统镜像及外设固件版本分别管理，不推断未列出版本或连续范围兼容。
- 能力目录是索引，不是在线可用性证明。未知固件／SDK 版本、路由与 ROS2 映射应保持未知，不得猜测。
- 使用 Python SDK 指南指定的发布版 wheel 配套与已入库的开放 Schema，保留 Aorta 包名与 API。Recipes 提供离线预览及显式设备执行，构建成功不代表在线兼容。
- 设备 Aorta CLI 访问与 SDK 接入独立。ROS 2 使用设备本机 bridge 子集，遵循已整理的映射与限制，不凭同名推测。
- 字段和类型以 Schema 为准，行为与安全条件以所链接的接口文档为准；Skills 引用这些来源，不重复维护。
- 开发者侧 Coding Agent Skills 位于 `skills/`；`.agents/skills/` 与 `.claude/skills/` 暴露同一份来源，不上传给 `vbot-agent-harness`。
- 应用代码使用 Python 或 C++，统一采用 Bazel。开发容器运行在工作站，设备程序使用 `vbot` 账户。

## 执行与证据

- 纯仓库检查可在宿主机或 CI runner 通过 `python3 tools/run_checks.py --scope repository` 运行。Bazel 构建／测试、Recipe 预览、SDK 执行检查、依赖准备和打包仅在配套开发容器内进行，CI 同样遵守。按[执行位置](docs/development/README.zh-CN.md)确认镜像与工作区挂载，再使用 `tools/container_context.py` 和带检查的 `tools/in_container.py` 入口；不回退到宿主机或机器人工具链，清点模式声明不代表容器证据。
- 环境清点工具离线、只读；不安装工具、不拉取镜像、不访问 Docker、不通过 SSH 连接，也不联系机器人 API。设备配置和在线只读采样是设备指南中按用户请求单独执行的步骤。
- 设备操作优先使用 SSH 公钥免密登录。按[连接指南](docs/robots/quadruped-common/connection.zh-CN.md)复用已有可用配置；尚未配置时先引导用户完成，再从后续实际执行命令的环境验证非交互登录。不自动回退到内嵌密码。安装公钥属于配置修改，不属于只读检查；不向设备复制私钥，也不覆盖已有密钥。
- 使用用户选定的设备地址或 SSH 别名。SSH 不可达或连接被拒绝时停止，提示先连接设备或提供实际 IP。认证与主机密钥错误分别说明，不扫描其他设备，也不绕过主机密钥核验。
- 操作范围应符合用户请求。设备写入、部署、内容注入或运动前，明确任务授权、目标设备／版本及文档要求的前置条件。运动还需确认安全场地与停止方法。
- 依赖缺失或接口不可用时报告阻塞，不自行编造 API，也不调整设备权限、配额或服务。
- Viewer 模型编辑／姿态不是机器人控制指令；区分本地变体与共享关键帧修改，不从网页控件猜测控制 API，也不将导出模型自动部署到设备。
- 使用问题仍未解决时，可推荐对应社区板块并整理反馈草稿；未经明确请求不发布帖子或上传日志，漏洞细节不进入公开渠道。
- 区分本地检查、构建／测试、harness 会话验证与实机验证；构建成功不代表设备操作成功。
- 默认测试不联系或控制真实设备。参阅[测试范围](tests/README.zh-CN.md)和 [Agent 工作流检查](tests/agent-scenarios/README.zh-CN.md)。

## 文档与修改

文档默认英文，配套 `.zh-CN.md` 页面及同语言链接。
章节直接说明任务、前置条件、操作步骤与预期结果。项目定位保留在首页，不在各章重复受众描述。
优先保证功能使用流程正确、完整。使用指南不放设备测试报告、性能或精度实测；
保留接口契约、使用限制、完成条件与排障步骤。
描述共用产品范围时使用 `VBOT EDU and DEV robots`／`VBOT EDU／DEV 机器人`。EDU、DEV 保持大写，已发布的包、资源与配置名称保持原样。
调整结构或共用设备文档前，阅读[贡献说明](CONTRIBUTING.zh-CN.md)。
VBOT Lab 版本迭代在选定的 `pre_release/V<major>.<minor>.<patch>.X` 分支准备，
每个分支只对应一个版本族，不作为所有后续版本的共用分支。
只有仓库维护者可以向仓库分支提交和推送更新；其他贡献者通过 fork 提交 PR，由仓库维护者评审。
`main` 保存最新正式版本。当前 V1.7.0 开发使用 `release/V1.7.0`；
`release/V1.6.0` 与 `Rel/V1.6.0` 保留先前正式版本，不是当前开发入口。
未明确要求时，不创建正式发布提升 PR，也不发布版本。
参阅[协作流程](.github/WORKFLOWS.zh-CN.md)。
运行 `python3 tests/check_repository.py`、`python3 tests/test_agent_workspace.py`
及适用的 Bazel 目标进行验证。先保留本地未提交修改供审阅，
仅在仓库维护者确认修改并要求同步后，再提交和推送。
