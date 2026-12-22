# game-daily-skills-mac

适用于 **macOS（Apple Silicon）+ MuMuPlayer Pro** 的三套 Agent Skills 及配套脚本，用来在后台无感地完成：

- 《崩坏：星穹铁道》（国际服）每日任务 + 按角色养成计划自动刷材料 / 遗器 / 位面饰品（基于 [StarRailCopilot](https://github.com/LmeSzinc/StarRailCopilot)）
- 《重返未来：1999》（国际服）每日任务 + 按角色队列自动刷养成材料（基于 [M9A](https://github.com/MAA1999/M9A)）
- 《绝区零》（国际服美服）每日事项：录像店营业、咖啡、刮刮卡 / 惊喜盒、领取活跃度与丽都周纪奖励、邮件与城市基金免费奖励，并记录菲林增量（自写 ADB + macOS Vision OCR 脚本，参考 [OneDragon](https://github.com/OneDragon-Anything/ZenlessZoneZero-OneDragon)）

“后台无感”指：模拟器和自动化工具在后台启动、不抢前台焦点；只把模拟器内 Android 音量静音，不改 Mac 系统音量；成功与否按日志和游戏内数据如实判定，而不是看进程是否退出。

## 安装 Skills

```bash
npx skills add <owner>/game-daily-skills-mac
# 只装其中一个（<owner> 为本仓库所属的 GitHub 用户名）
npx skills add <owner>/game-daily-skills-mac --skill hsr-auto-daily-mac
```

安装 skill 后，把本仓库 `hsr/`、`r1999/` 或 `zzz/` 目录里的配套脚本复制到对应工具目录（见下文目录结构）。

## 目录结构

```
.
├── skills/
│   ├── hsr-auto-daily-mac/SKILL.md      # 星穹铁道：安装、配置、运行、排错、角色养成、版本监测
│   ├── r1999-auto-daily-mac/SKILL.md    # 重返未来1999：安装、配置、运行、排错、材料养成、版本监测
│   └── zzz-auto-daily-mac/SKILL.md      # 绝区零：安装、配置、运行、验收、排错、版本监测
├── hsr/                                 # 复制到 ~/StarRailCopilot/
│   ├── run_daily.sh                     # 后台启动 MuMu → 静音/隐藏 → 同步 ADB 端口 → 跑每日 → 记录星琼
│   ├── farm_plan/
│   │   ├── falala_lookup.py             # 从公开攻略数据查询角色推荐遗器/饰品
│   │   ├── farm_manager.py              # 养成计划：pre-run / post-run / set-target / 队列切换
│   │   └── state.example.json           # 养成状态示例（复制为 state.json）
│   └── patches/
│       └── src_planner_fixes.diff       # SRC「培养目标」Planner 界面识别修复（在 SRC 根目录 git apply）
├── r1999/                               # 复制到 ~/M9A/
    ├── common.sh                        # 公共函数：MuMu 后台启动、互斥锁、静音、OCR、雨滴记录、关卡轮换
    ├── run_daily.sh                     # 日常主流程，失败后只续跑剩余任务
    ├── stop.sh                          # 停止日常并关闭 M9A / MuMu
    ├── instance_tasks.py                # 续跑时临时只勾选剩余任务，结束后还原
    ├── remaining_tasks.py               # 从 M9A 日志计算剩余任务
    ├── ocr.swift                        # macOS Vision OCR（编译：swiftc -O ocr.swift -o ocr）
    ├── hide_app.swift                   # 隐藏指定 App 窗口
    ├── noactivate/
    │   ├── noactivate.m                 # 注入 M9A，使其窗口不显示、不抢焦点（编译为 noactivate.dylib）
    │   ├── frontwatch.swift             # 只读观察前台切换（调试用）
    │   └── probe.swift                  # 只读观察进程窗口状态（调试用）
    └── farm_plan/
        ├── kornblume_lookup.py          # 读取 Kornblume 公开数据计算角色养成材料
        ├── farm_manager.py              # 材料养成队列：pre-run / post-run / set-queue / 通知
        └── state.example.json
└── zzz/                                 # 复制到 ~/ZZZDaily/（依赖 ~/M9A/common.sh 与 ~/M9A/ocr）
    ├── run_daily.sh                     # 后台启动 MuMu → 隐藏/静音守护 → 跑 zzz_daily.py（最多 2 次）→ 记录菲林
    ├── zzz_daily.py                     # ADB 截屏 + Vision OCR 状态机：进游戏、读菲林、每日事项、活跃度校验
    └── stop.sh                          # 停止绝区零日常并关闭游戏 / MuMu
```

## 配置说明

- 脚本使用 `$HOME` 相对路径，默认目录为 `~/StarRailCopilot`、`~/M9A` 和 `~/ZZZDaily`。
- 星穹铁道的 SRC 配置文件名默认为 `mumu_test.json`，可用环境变量 `FARM_CONFIG` 指定。
- 重返未来1999 的 M9A 实例：用 `M9A_INSTANCE_NAME` 指定实例名（默认「日常」），用 `M9A_INSTANCE_ID=<your-instance-id>` 或 `M9A_INSTANCE_JSON` 指定实例 JSON；若 `config/instances/` 下只有一个实例会自动选用。
- 绝区零脚本可用环境变量 `ADB`、`ADB_SERIAL`、`OCR_BIN` 覆盖 adb 路径、设备串号和 OCR 工具路径；活跃度里程碑颜色判断需要带 Pillow 的 Python（默认 `~/M9A/python/bin/python3`）。
- `state.json`、仓库库存、日志和截图都属于个人运行数据，已被 `.gitignore` 排除，请勿提交。
- 应用 SRC 补丁：`cd ~/StarRailCopilot && git apply /path/to/src_planner_fixes.diff`（补丁基于 SRC 提交 `16f49e3`，SRC 更新后可能需要重新合并）。

## Windows

作者没有 Windows 电脑，因此目前只支持 macOS。欢迎社区贡献 Windows 适配。

## 许可

[MIT](LICENSE)。StarRailCopilot、M9A、MuMuPlayer Pro 等上游项目遵循其各自的许可证。
