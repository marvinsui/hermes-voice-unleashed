# Windows VoiceManager + VoxCPM2 / Windows VoiceManager + VoxCPM2 部署记录

This note records the Windows-native integration used with Voice Unleashed. It is a deployment guide, not a claim that this repository contains or maintains VoiceManager's Windows port. The VoiceManager and audio.cpp workspaces are separate projects.

本文记录 Voice Unleashed 配套的 Windows 原生集成方式。它是部署说明，不代表本仓库包含或维护 VoiceManager 的 Windows 移植版；VoiceManager 与 audio.cpp 的源码工作区是独立项目。

## Scope / 范围

- Build VoiceManager's audio.cpp sidecar with the Windows toolchain and preserve the existing framed transport protocol.
- Configure VoiceManager to use Nemotron streaming ASR and VoxCPM2 streaming TTS.
- Keep runtime state, logs, model locations, and local credentials outside this plugin repository.
- Validate the Windows VoiceManager endpoint before starting the Hermes profile gateway.

- 使用 Windows 工具链编译 VoiceManager 的 audio.cpp sidecar，并保持既有 framed transport 协议。
- 配置 Nemotron streaming ASR 与 VoxCPM2 streaming TTS。
- 运行状态、日志、模型路径及本机凭据留在插件仓库之外。
- 先验证 Windows VoiceManager endpoint，再启动 Hermes profile gateway。

## Build / 编译

The working setup used Visual Studio Build Tools (MSVC x64), CMake, Ninja, CUDA, the VoiceManager checkout, and its pinned audio.cpp checkout. From a Windows command prompt with those dependencies installed, configure and build the sidecar using the project's Windows scripts (adapt paths to your own checkout):

```bat
configure-sidecar.cmd
build-sidecar.cmd
```

The scripts configure `VoiceManager/sidecar` into `build/windows-cuda-release` and build `audiocpp_sidecar` plus the Windows TCP frame test. They are local workspace scripts, not files provided by this plugin repository. Do not overwrite an existing audio.cpp installation or model directory as part of this build.

本机验证环境使用 Visual Studio Build Tools（MSVC x64）、CMake、Ninja、CUDA、VoiceManager checkout，以及与 VoiceManager pin 匹配的 audio.cpp checkout。在已安装依赖的 Windows 命令提示符中，运行项目工作区的脚本（按你的 checkout 修改路径）：

```bat
configure-sidecar.cmd
build-sidecar.cmd
```

脚本将 `VoiceManager/sidecar` 配置到 `build/windows-cuda-release`，并构建 `audiocpp_sidecar` 与 Windows TCP frame 测试。它们属于本机独立工作区，不由本插件仓库提供。构建期间不要覆盖既有 audio.cpp 安装目录或模型目录。

## VoiceManager configuration / VoiceManager 配置

Use project-local environment/configuration and point the sidecar to the built executable and existing model files. The verified Windows setup used these engine roles:

- STT engine: `audiocpp`, model task `nemotron-3.5-asr-streaming`.
- TTS engine: `audiocpp`, model task `voxcpm2-tts-streaming`.
- TTS engine identity exposed to the plugin: `voxcpm2`.
- Reference voice: a configured VoxCPM2 voice preset backed by a WAV reference.
- Bind the local service to loopback unless remote access is explicitly required.

Keep secrets in an ignored local env file. Never copy `.env.local`, tokens, model weights, generated audio, database files, or runtime logs into a public plugin fork.

配置应使用项目本地环境文件，并将 sidecar 指向编译产物与已存在模型。已验证环境的 engine 角色如下：

- STT engine：`audiocpp`，model task 为 `nemotron-3.5-asr-streaming`。
- TTS engine：`audiocpp`，model task 为 `voxcpm2-tts-streaming`。
- 插件读取到的 TTS engine 标识：`voxcpm2`。
- Reference voice：使用关联 WAV reference 的 VoxCPM2 voice preset。
- 除非确有远程访问需求，否则服务只绑定 loopback。

密钥保存在受 ignore 规则保护的本机 env 文件中。不要把 `.env.local`、token、模型权重、生成音频、数据库或运行日志复制进公开插件 fork。

## Start and verify / 启动与验证

Start VoiceManager first and check its local `/health` endpoint. Then start the Hermes gateway for the intended profile and verify the configured Voice Unleashed port. Keep GPU inference serial when another model server is using the GPU; inspect active listeners and processes before starting another inference service.

VoiceManager 启动后，先检查本机 `/health` endpoint；再启动目标 profile 的 Hermes gateway，并核验 Voice Unleashed 监听端口。若 GPU 上已有模型服务，推理应串行进行；启动另一个推理服务前先检查 listener 与进程。

Acceptance checks for the Windows integration:

1. Sidecar build succeeds and the Windows transport handshake reaches `READY` for the ASR and TTS model tasks.
2. VoiceManager `/health` responds successfully.
3. A real Chinese ASR request returns recognized text.
4. A real VoxCPM2 request returns streamed audio.
5. The plugin preserves the original transcript while sending each complete parenthesized English instruction sentence as its own VoxCPM2 TTS request; other TTS engines retain the existing request path.

Windows 集成验收项：

1. Sidecar 编译成功；Windows transport handshake 对 ASR、TTS model task 均返回 `READY`。
2. VoiceManager `/health` 正常响应。
3. 实际中文 ASR 请求返回识别文本。
4. 实际 VoxCPM2 请求返回流式音频。
5. 插件在页面保留原始 transcript，同时将每个完整的英文括号 instruction 句子作为独立 VoxCPM2 TTS request；其他 TTS engine 保持原有请求路径。

## Instruction format / Instruction 格式

For VoxCPM2, place an English instruction in parentheses at the start of each sentence, for example `(Calm, reassuring.)Let's take this one step at a time.` Voice Unleashed splits complete instruction-prefixed sentences into individual requests and flushes a final unpunctuated sentence when the reply ends. Keep the instruction text in English for this integration.

VoxCPM2 的每个句子以英文括号 instruction 开头，例如 `(Calm, reassuring.)Let's take this one step at a time.` Voice Unleashed 会把完整的 instruction 句子拆成独立 request，并在回复结束时 flush 没有句末标点的最后一句。本集成中的 instruction 文本使用英文。

## Safety / 安全约束

Do not commit local `.env` files, tokens, user databases, model files, audio evidence, or logs. Do not silently alter another audio.cpp installation or restart unrelated services. This document intentionally omits machine-specific absolute paths and credentials.

不要提交本机 `.env` 文件、token、用户数据库、模型文件、音频证据或日志。不要擅自改动其他 audio.cpp 安装目录，也不要重启无关服务。本文有意省略机器专属绝对路径与凭据。
