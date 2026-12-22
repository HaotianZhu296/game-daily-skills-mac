# 给 AI 的安装指南（INSTALL_FOR_AI）

本文件给**替用户安装本仓库的 AI 助手**看。用户只需把 [README 的「让 AI 帮你安装」](README.md#让-ai-帮你安装)一节里的提示词整段复制给 AI。

## 先说明：本仓库验证过的范围

- 本仓库的 `hsr/`、`r1999/`、`zzz/` 脚本和 `skills/` 里的三个 Skill，是为 **macOS（Apple Silicon）+ MuMuPlayer Pro** 写的，只在这个组合上实际跑过。
- 本仓库**没有**经过测试的 Windows 版本，也**没有**经过测试的 PC 客户端实现。`r1999/ocr.swift`、`hide_app.swift`、`noactivate/` 依赖 macOS（Vision / AppKit），`zzz/zzz_daily.py` 依赖 macOS Vision OCR 编译出的 `~/M9A/ocr`。
- 在 Windows 或使用 PC 客户端时，由 AI 参考下面的上游开源项目来适配，并把所做的适配记录下来。适配结果属于该用户本机的改动，不代表本仓库已支持该平台。

## 上游项目及其平台支持（2026-12-22 查阅）

| 游戏 | 上游项目 | 平台支持（以上游文档为准） |
|---|---|---|
| 崩坏：星穹铁道 | [StarRailCopilot](https://github.com/LmeSzinc/StarRailCopilot) | README 写明支持 Windows/Mac/Linux；Windows 有自动安装包，Mac/Linux 按手动安装教程。围绕模拟器运行（推荐 MuMu 12、雷电等），其说明指出用桌面端运行时游戏窗口必须保持在前台。**未发现官方 PC 客户端的后台控制支持。** |
| 重返未来：1999 | [M9A](https://github.com/MAA1999/M9A) | Releases 提供 Windows（x86_64 / aarch64）、Linux、macOS（x86_64 / aarch64）、Android 包。文档写明支持主流模拟器与 PC 端；使用国际服 PC 端时 M9A 可自动检测已启动的游戏窗口并连接，PC 端分辨率需为横屏 16:9（推荐 1280x720），国际服 PC 端可用其「PC端初始化脚本」调整。 |
| 绝区零 | [ZenlessZoneZero-OneDragon](https://github.com/OneDragon-Anything/ZenlessZoneZero-OneDragon) | 仅 Windows（`pyproject.toml` 中 `environments = ["sys_platform == 'win32'"]`），操作 Windows PC 客户端。Release 提供集成启动器压缩包（解压即用，无需安装 Python）和安装程序。 |

上游项目会更新，安装前请重新查看它们当前的 README、Release 和文档，不要照搬上表。

## 运行环境选择规则

按游戏分别决定，三个游戏可以走不同的路线：

1. **macOS**：走本仓库的 macOS + MuMuPlayer Pro 路线，按对应 Skill 安装。本仓库在 Apple Silicon 上验证过；Intel Mac 未验证，需如实告知用户。
2. **Windows，且该游戏的官方 PC 客户端已安装**：优先使用 PC 客户端，**不安装、不要求模拟器**。
   - 重返未来：1999 → 用 M9A 连接国际服 PC 端。
   - 绝区零 → 用 ZenlessZoneZero-OneDragon。
   - 崩坏：星穹铁道 → StarRailCopilot 围绕模拟器设计。向用户说明这一点，并说明 SRC 用桌面端时窗口需要保持前台；由用户决定是接受这一点，还是改用模拟器。不要擅自改装 SRC 去控制 PC 客户端，也不要擅自安装模拟器。
3. **Windows，但该游戏没有 PC 客户端**：如果已有 MuMu 或其他 Android 模拟器，可以用模拟器 + 对应上游工具（SRC / M9A）；绝区零在 Windows 上优先建议用户安装 PC 客户端并使用 OneDragon。如果没有模拟器，先询问用户是否同意安装，未经同意不要安装。
4. **Linux 或其他系统**：本仓库未验证。只做环境检查并报告，说明上游项目的支持情况，由用户决定。

## 可复制给 AI 的提示词

提示词全文放在 [README 的「让 AI 帮你安装」](README.md#让-ai-帮你安装)一节，直接从那里复制即可。
