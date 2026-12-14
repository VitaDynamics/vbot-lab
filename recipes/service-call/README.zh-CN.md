# 调用只读服务

<p align="center"><a href="README.md">English</a> | 中文</p>

[Recipes 索引](../README.zh-CN.md) · [Python](main.py) · [C++](main.cc)

接口: `/light_node/status` — service.

生成类型: `aorta.services.peripheral.GetLightStatusResponse`.

读取耳灯启用状态、当前模式、RGB 和亮度，请求仅包含 SDK 提供的 header，不改变灯效。状态 0 表示查询成功，不代表观察到了实体灯效。service 调用限定单一提供方，并禁用自动重试。

## Python：构建与离线预览

```bash
bazel build //recipes/service-call:main
bazel run //recipes/service-call:main
```

默认只输出 JSON 请求计划，不安装 SDK、不连接设备、不发送请求。

## Python：在设备上运行

先完成 [Python 部署流程](../../docs/development/python-deployment.zh-CN.md)：传输本示例及配套 wheel，并在设备创建 venv。保持位于部署所得的应用目录（APP_DIR），激活该目录的 venv、配置设备环境后运行：

```bash
python -m recipes.service-call.main --execute --timeout 10
```



## C++

先按 [C++ SDK 指南](../../packages/aorta/cpp/README.zh-CN.md)准备配套 SDK／Schema 压缩包与编译环境，设置两个发布制品路径。在构建机上显式构建 C++ 目标，预览也需要链接 SDK，但不会创建 Node 或访问设备：

```bash
bazel build //recipes/service-call:main_cpp
bazel run //recipes/service-call:main_cpp
```

按[二进制部署流程](../../packages/aorta/cpp/README.zh-CN.md#在机器人上运行)设置 RECIPE=service-call 并完成部署。以 vbot 身份 SSH 登录后，进入部署所得应用目录，按流程配置 shell 和动态库路径，满足上面的任务前提后直接运行可执行文件：

```bash
./bin/service-call --execute --timeout 10
```

设备无需 Bazel、编译器或仓库副本。C++ 使用与 Python 相同的路由、操作许可和完成条件；只读订阅不会发布指令。

## 离线服务字段

要查看原生 Aorta 字段的写入与读取方式，在开发容器中激活 [Python SDK 环境](../../packages/aorta/python/README.zh-CN.md)，
按容器架构配置 [C++ SDK 和 Schema](../../packages/aorta/cpp/README.zh-CN.md)，在仓库根目录运行以下命令。

```bash
bazel run //recipes/service-call:fields
bazel run //recipes/service-call:fields_cpp
```

[Python](fields.py) 与 [C++](fields.cc) 在内存中编解码相同的样本，依次输出
[跟随资源释放标志](../../docs/interfaces/locomotion.zh-CN.md#跟随与导航模式服务)、
[补光灯请求与生效亮度](../../docs/interfaces/system-peripherals.zh-CN.md#补光灯)、
[动作探测上下文与运行模式租约](../../docs/interfaces/locomotion.zh-CN.md#关联并取消指定动作)。
响应、epoch 和租约值均为模拟数据。这两个目标不连接设备，也不接受 `--execute`。
如需查询实际灯光状态，请使用上面的 `main` 程序。

## 完成、失败与退出

输出为逐行 JSON；退出码 0 表示完成本示例的操作（离线预览也返回 0），1 表示运行失败或超时，2 表示参数不合法，130 表示中断。检查 execute 参数和输出语义，不要把离线预览视为在线成功。所有等待都有上限；订阅队列溢出会报错，不把丢失样本当完整数据。退出时关闭订阅、客户端及 Node。

测试说明见 [Recipes](../README.zh-CN.md)；默认测试不连接或操作设备。
