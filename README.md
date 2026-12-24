# game-daily-skills-mac

适用于 **macOS（Apple Silicon）+ MuMuPlayer Pro** 的三套 Agent Skills 及配套脚本，用来在后台无感地完成：

- 《崩坏：星穹铁道》（国际服）每日任务 + 按角色养成计划自动刷材料 / 遗器 / 位面饰品（基于 [StarRailCopilot](https://github.com/LmeSzinc/StarRailCopilot)）
- 《重返未来：1999》（国际服）每日任务 + 按角色队列自动刷养成材料（基于 [M9A](https://github.com/MAA1999/M9A)）
- 《绝区零》（国际服美服）每日事项：录像店营业、咖啡、刮刮卡 / 惊喜盒、领取活跃度与丽都周纪奖励、邮件与城市基金免费奖励，并记录菲林增量（自写 ADB + macOS Vision OCR 脚本，参考 [OneDragon](https://github.com/OneDragon-Anything/ZenlessZoneZero-OneDragon)）

仓库里还有 [`panel/`](panel/)：三个游戏共用的养成面板网页模板。它把每日任务结果、每日截图、养成规划和活动日历放在同一个页面里。公开的只是去掉账号数据的模板，实际使用的面板是私有部署。

“后台无感”指：模拟器和自动化工具在后台启动、不抢前台焦点；只把模拟器内 Android 音量静音，不改 Mac 系统音量；成功与否按日志和游戏内数据如实判定，而不是看进程是否退出。

## 让 AI 帮你安装

把下面代码块里的内容整段复制，发给你常用的 AI 助手（需要它能在你的电脑上执行命令），它会先检查你的电脑环境，再按系统选择安装方式：

- macOS：按本仓库的 macOS + MuMuPlayer Pro 路线安装。
- Windows：如果已经装了某个游戏的官方 PC 客户端，就用 PC 客户端，不需要模拟器；没有 PC 客户端时，可以用已有的模拟器，或在你同意后安装模拟器。
- 运行方式与本仓库脚本不同时，AI 会参考对应的上游开源项目来适配，并记录所做的改动。

注意：本仓库自带的脚本只在 macOS（Apple Silicon）+ MuMuPlayer Pro 上验证过，仓库里没有经过测试的 Windows 或 PC 客户端实现；Windows 和 PC 客户端路线由 AI 基于上游项目适配。详细规则和上游项目的平台支持见 [INSTALL_FOR_AI.md](INSTALL_FOR_AI.md)。环境检查可以用只读脚本 `python3 tools/detect_env.py`。

```text
请帮我安装这个游戏每日自动化项目：https://github.com/HaotianZhu296/game-daily-skills-mac
先阅读仓库的 README.md、INSTALL_FOR_AI.md 和 skills/ 下对应游戏的 SKILL.md，再按下面的步骤执行。

1. 检查这台电脑
   - 检测操作系统和 CPU 架构（macOS Apple Silicon / Intel、Windows x64 / ARM、Linux 等）。
   - 如果仓库里有 tools/detect_env.py，先运行 python3 tools/detect_env.py（Windows 上可能是 python 或 py）。它只读取信息，不安装、不启动任何东西。没有 Python 时就用系统命令自己检查。
   - 检查 git、Python、adb、OCR 是否可用：macOS 看有没有 swiftc（用来编译仓库里的 Vision OCR）；Windows 看上游工具是否自带 OCR。不要假设任何绝对路径，按实际检测到的位置来。

2. 按游戏检查已安装的东西（星穹铁道、重返未来：1999、绝区零分别检查）
   - Windows：检查该游戏的官方 PC 客户端是否已安装（开始菜单、卸载列表、常见安装目录如 HoYoPlay 下的游戏目录；没找到时再搜一下其他盘里的 StarRail.exe、ZenlessZoneZero.exe、reverse1999-launcher.exe）。
   - 检查有没有 Android 模拟器：macOS 看 MuMuPlayer Pro；Windows 看 MuMu、雷电、蓝叠等。
   - 检查 StarRailCopilot、M9A、OneDragon 是否已经装过。

3. 为每个游戏选择运行方式
   - macOS：使用本仓库的 macOS + MuMuPlayer Pro 脚本和 Skill，按其步骤安装配置。
   - Windows 且该游戏已装官方 PC 客户端：使用 PC 客户端，不要安装、也不要要求安装模拟器。
     · 重返未来：1999 用 M9A 连接国际服 PC 端。
     · 绝区零用 ZenlessZoneZero-OneDragon（仅支持 Windows，操作 PC 客户端）。
     · 星穹铁道的 StarRailCopilot 围绕模拟器设计，用桌面端时游戏窗口需要保持在前台。请向我说明，由我决定怎么做，不要擅自改装或安装模拟器。
   - Windows 且该游戏没有 PC 客户端：已有模拟器就用模拟器加对应的上游工具；没有模拟器时先问我是否同意安装。绝区零在 Windows 上可以建议我改用 PC 客户端并用 OneDragon。
   - 其他系统：只做检查并报告，说明可行方案，由我决定。

4. 安装
   - 缺少的依赖（git、Python、adb 等）告诉我缺什么、怎么装；需要安装软件或修改系统设置前先征得我同意。
   - 运行方式与本仓库的 macOS 脚本不同时（Windows、PC 客户端），安装对应的上游项目，并按它当前的官方文档来做，不要从零自己写：
     StarRailCopilot https://github.com/LmeSzinc/StarRailCopilot
     M9A https://github.com/MAA1999/M9A
     ZenlessZoneZero-OneDragon https://github.com/OneDragon-Anything/ZenlessZoneZero-OneDragon
   - 安装前先核对上游项目当前声明的平台支持，不要声称它支持文档里没写的平台或功能。
   - 本仓库的脚本只在 macOS + MuMuPlayer Pro 上验证过，仓库里没有经过测试的 Windows 或 PC 客户端实现。你为适配所做的每处改动，都记录到本机的一个适配说明文件里（改了什么、为什么、参考了哪个上游项目）。
   - 本仓库里的养成队列等配置是示例，不要照搬别人的角色；问我要养哪些角色，或者先只配置每日任务。

5. 验证（只做 dry check，不正式跑每日）
   - 确认工具能启动、能识别到模拟器或 PC 客户端、依赖齐全。
   - 不要为了验证而消耗体力、理智或电量，验证阶段只做检查，不执行每日任务。

6. 向我汇报
   - 检测到的系统、架构、已装的 PC 客户端 / 模拟器 / 工具；
   - 每个游戏选择了哪条路线以及原因；
   - 已完成的安装、做过的适配；
   - 还需要我自己做的事（例如登录游戏账号、首次进入游戏、授权）。
   - 登录由我自己完成，需要登录时把窗口显示到前台让我看到。

安全规则：绝不花费星琼、古老梦华、菲林底片等付费货币，也不使用它们兑换体力；绝不打印、记录或上传密码、验证码、Cookie 或 token；未经我同意不安装软件、不删除文件、不修改系统设置。
```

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
├── zzz/                                 # 复制到 ~/ZZZDaily/（依赖 ~/M9A/common.sh 与 ~/M9A/ocr）
    ├── run_daily.sh                     # 后台启动 MuMu → 隐藏/静音守护 → 跑 zzz_daily.py（最多 2 次）→ 记录菲林
    ├── zzz_daily.py                     # ADB 截屏 + Vision OCR 状态机：进游戏、读菲林、每日事项、活跃度校验
    └── stop.sh                          # 停止绝区零日常并关闭游戏 / MuMu
├── panel/                               # 三游戏养成面板模板（账号数据已去掉）
│   ├── README.md                        # 面板说明：页面、文件、本地预览、私有部署
│   ├── PANEL_FOR_AI.md                  # 给 AI 的面板维护说明
│   ├── index.html                       # 首页：三张游戏卡片、今日汇报、每日截图、3 天内即将结束的活动
│   ├── hsr.html / r1999.html / zzz.html # 各游戏详情页：顶部活动日历、当前规划、可拖动的规划槽、发布任务、每日截图
│   ├── calendar-embed.js                # 详情页顶部的活动时间轴
│   ├── calendar.html                    # 旧的独立日历地址，现在跳回首页
│   ├── characters.js                    # 角色名单（中文名、全拼、首字母、英文名），供模糊搜索
│   ├── events.js                        # 三个游戏的活动日期
│   ├── _worker.js                       # Cloudflare Pages worker：/api/tasks 保存任务和规划
│   └── img/                             # 三张卡片背景图，以及每日截图的占位图
├── tools/
│   └── detect_env.py                    # 只读环境检查：系统、架构、依赖、模拟器、PC 客户端、已装上游工具
└── INSTALL_FOR_AI.md                    # 给 AI 的安装指南：验证范围、上游平台支持、运行环境选择规则
```

## 配置说明

- 脚本使用 `$HOME` 相对路径，默认目录为 `~/StarRailCopilot`、`~/M9A` 和 `~/ZZZDaily`。
- 星穹铁道的 SRC 配置文件名默认为 `mumu_test.json`，可用环境变量 `FARM_CONFIG` 指定。
- 重返未来1999 的 M9A 实例：用 `M9A_INSTANCE_NAME` 指定实例名（默认「日常」），用 `M9A_INSTANCE_ID=<your-instance-id>` 或 `M9A_INSTANCE_JSON` 指定实例 JSON；若 `config/instances/` 下只有一个实例会自动选用。
- 绝区零脚本可用环境变量 `ADB`、`ADB_SERIAL`、`OCR_BIN` 覆盖 adb 路径、设备串号和 OCR 工具路径；活跃度里程碑颜色判断需要带 Pillow 的 Python（默认 `~/M9A/python/bin/python3`）。
- `state.json`、仓库库存、日志和截图都属于个人运行数据，已被 `.gitignore` 排除，请勿提交。
- 应用 SRC 补丁：`cd ~/StarRailCopilot && git apply /path/to/src_planner_fixes.diff`（补丁基于 SRC 提交 `16f49e3`，SRC 更新后可能需要重新合并）。

## Windows 与 PC 客户端

本仓库自带的脚本只在 macOS（Apple Silicon）+ MuMuPlayer Pro 上验证过，仓库里没有经过测试的 Windows 脚本或 PC 客户端实现。

Windows 用户可以用上面「让 AI 帮你安装」的提示词，让 AI 检查电脑并适配：已装官方 PC 客户端的游戏优先用 PC 客户端，不需要模拟器；没有 PC 客户端时再用模拟器。适配基于上游项目：重返未来1999 用 [M9A](https://github.com/MAA1999/M9A)（支持 Windows，可连接国际服 PC 端），绝区零用 [ZenlessZoneZero-OneDragon](https://github.com/OneDragon-Anything/ZenlessZoneZero-OneDragon)（仅 Windows，操作 PC 客户端），星穹铁道用 [StarRailCopilot](https://github.com/LmeSzinc/StarRailCopilot)（支持 Windows，围绕模拟器运行）。欢迎社区贡献经过测试的 Windows 适配。

## 感谢

感谢这些开源项目。本仓库的日常脚本建立在它们之上，或参考了它们的实现：

- [StarRailCopilot](https://github.com/LmeSzinc/StarRailCopilot)：星穹铁道自动化。我们修改了其中养成计划相关的识别和操作，修改后的文件在 `hsr/modified-src/`，对应补丁在 `hsr/patches/src_planner_fixes.diff`。这些文件遵循 StarRailCopilot 的 GPL-3.0。
- [M9A](https://github.com/MAA1999/M9A)：重返未来：1999 自动化。我们在它外面写了后台日常、养成队列和日志检查脚本，放在 `r1999/`。M9A 自身的任务和资源文件没有改动，因此这里不重复收录它的程序本体。M9A 遵循 AGPL-3.0。
- [ZenlessZoneZero-OneDragon](https://github.com/OneDragon-Anything/ZenlessZoneZero-OneDragon)：绝区零日常流程的参考。`zzz/` 里的脚本是我们自己写的。

## 养成面板模板

[`panel/`](panel/) 是《崩坏：星穹铁道》《重返未来：1999》《绝区零》共用的养成面板网页模板。页面说明见 [panel/README.md](panel/README.md)，AI 每次维护要做的事见 [panel/PANEL_FOR_AI.md](panel/PANEL_FOR_AI.md)。

**公开的是模板，不是账号数据。** 每日游戏截图、每日任务完成细节、抽卡资源数量（星琼、雨滴、菲林等）、电量、活跃度、养成百分比、等级、洞悉、共鸣，以及和账号相关的预计完成日期，都换成了「—」、`YYYY-MM-DD` 或 `img/screenshot-placeholder.svg`。规划里的角色名留作示例。实际运行的面板部署在 Cloudflare Pages 上，由 Cloudflare Access 限制为本人访问。本仓库不托管那个面板，也不要为它开启 GitHub Pages。

### 页面

首页 `index.html` 从上到下是：

1. 三张游戏卡片。点击卡片进入该游戏的详情页，不弹出发任务的窗口。
2. 「今日汇报」和三张每日截图。今日汇报里每个游戏的第一条是「今日每日任务」的完成情况。
3. 「3 天内即将结束的活动」，列出三个游戏里结束日期落在今天到之后 3 天内的活动。

每个游戏的详情页（`hsr.html`、`r1999.html`、`zzz.html`）从上到下是：

1. 该游戏自己的活动日历。每个活动是一条横条，只标注开始、结束和今天等关键日期。日历在养成界面顶部，不是单独的页面。
2. 「当前规划」，以及下面的养成规划槽。规划里的角色同时出现在槽里。槽是可以拖动排序的小卡片，每张可以改名或删除。输入角色名、拼音或拼音首字母可以模糊搜索，例如 `yjy` 对应耀嘉音；点选角色会按点击顺序加入规划。
3. 「给这个游戏发布任务」。
4. 该游戏的每日截图。

有百分比进度的养成任务显示百分比。刷遗器这类没有百分比进度的任务不显示百分比列。语音里的「仪器」指遗器。「刷 xx 的材料」指升级和技能的基础养成材料，只有明确说「刷 xx 的遗器」才是遗器。

### 文件

| 文件 | 作用 |
| --- | --- |
| `panel/index.html` | 首页 |
| `panel/hsr.html`、`panel/r1999.html`、`panel/zzz.html` | 三个游戏的详情页 |
| `panel/calendar-embed.js` | 详情页顶部的活动时间轴 |
| `panel/calendar.html` | 旧的独立日历地址，跳回首页 |
| `panel/characters.js` | 角色名单。每个角色有 `name`、`py`、`ini`、`en`。星穹铁道和绝区零来自 nanoka 的角色数据，来源地址记在 `ROSTER_SOURCE`。重返未来：1999 目前没有 nanoka 角色名单 |
| `panel/events.js` | 三个游戏的活动日期，首页和详情页日历都读它 |
| `panel/_worker.js` | `/api/tasks`：`POST` 保存任务（`kind` 为 `task`）或规划（`kind` 为 `plan`），`GET` 按游戏列出已保存的内容。数据存在 KV，绑定名 `TASKS` |
| `panel/img/` | 三张卡片背景图，以及每日截图占位图 |

规划同时写在浏览器的 localStorage（键为 `plan-<游戏>`）里。本地用 `python3 -m http.server` 预览时没有 KV，发布任务和规划同步会失败，规划仍留在 localStorage。

### AI 维护时要做的事

- 每日任务跑完后，把三个游戏的每日截图和今日汇报更新到同一个私有面板，链接保持不变。
- 每日任务有异常时，尤其是抽卡资源增加不对劲时，把那一行设为红色加粗（`class="bad"`）。
- 每次游戏版本更新时，按 nanoka 的角色数据更新 `characters.js` 里的角色名称，并保留拼音和首字母，方便模糊搜索。
- 养成进度按游戏内实际养成计算，不能假定角色从 0 开始。
- 每日结果更新到面板即可。只有出现异常时才向使用者汇报；只有某个角色的全部材料刷好、阶段任务完成时才提醒。不单独通知活动。
- 不要把线上的面板改成公开访问，也不要把账号数据、本机路径、Cloudflare 账号信息或 token 提交到这个公开仓库。
- 未经允许不要登录游戏，不要花费星琼、古老梦华、菲林底片等付费货币。

完整步骤以 [panel/PANEL_FOR_AI.md](panel/PANEL_FOR_AI.md) 为准。

## 许可

[MIT](LICENSE)。StarRailCopilot、M9A、MuMuPlayer Pro 等上游项目遵循其各自的许可证。
