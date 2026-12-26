---
name: hsr-auto-daily-mac
description: "Use when setting up, running, debugging, or scheduling fully unattended background Honkai: Star Rail (崩坏：星穹铁道) daily farming and character building on macOS with MuMuPlayer Pro, StarRailCopilot (SRC), falala_lookup, and farm_plan, including config binding, Planner UI fixes, focus/audio isolation, Stellar Jade tracking, and official update monitoring."
license: MIT
compatibility: "macOS on Apple Silicon; MuMuPlayer Pro; Python 3"
---
# 崩坏：星穹铁道 macOS 后台无感自动每日与角色养成（MuMuPlayer Pro + StarRailCopilot）

本指南面向**完全零基础的执行者或 AI**：只要严格按顺序执行每一节的命令与检查项，就能在一台 Apple Silicon macOS 电脑上稳定跑通《崩坏：星穹铁道》后台自动清每日、**按角色养成计划自动查攻略→刷材料→队列切换→刷指定遗器/位面饰品**、统计星琼增量、以及跟踪官方版本维护与限时活动，且做到**不抢前台焦点、不外放声音、不改 Mac 系统音量、不误判成功**。

---

## 一、核心原则与安全红线（执行前必读）

1. **绝不使用 `sudo` 或 `rm`**：清理临时文件一律用 `mv` 移到 `~/.Trash`；修改任何脚本或 SRC 源码前先在同目录留 `.bak-...` 备份。
2. **后台无感**：
   - 用 `open -g -j -a "MuMuPlayer Pro"` 后台启动模拟器管理器，并用后台循环持续 `mumutool hide`；如焦点被抢，立刻切回原先的前台应用。
   - 只通过 `adb` 把模拟器内部 Android 音频流 `1..5` 设为 `0`，**绝对不修改 macOS 系统音量**。
   - 与同机其他 MuMu 自动化（如 M9A）共用互斥锁 `/tmp/mumu_daily.lock`，避免并发抢模拟器。
3. **如实判定成功**：必须先跑 `restart` 确保游戏真的进主界面；监控日志里只要出现 `Game not running` 就视为失败并重启重试；只有全部任务真正返回 `True` 才写入当天 `OK`。
4. **必须绑定任务配置（最关键的坑）**：直接调 `bot.run("dungeon")` 时，SRC 默认只绑定 `['Alas']`，会忽略你在配置文件里选的副本、默认去刷信用点！每次调用 `bot.run(name)` 前**必须**先调用 `bot.config.bind(TASK_NAME)`。
5. **绝不打印或保存任何账号登录凭据或会话凭证**。

---

## 二、环境自检（先跑这一步，确认缺什么）

在目标 Mac 上执行：

```bash
echo "=== 1. MuMuPlayer Pro ==="
ls -ld "/Applications/MuMuPlayer Pro.app"
"/Applications/MuMuPlayer Pro.app/Contents/MacOS/mumutool" info 0 2>&1 || true

echo "=== 2. Bundled ADB ==="
ls -l "/Applications/MuMuPlayer Pro.app/Contents/MacOS/MuMu Android Device.app/Contents/MacOS/tools/adb"

echo "=== 3. StarRailCopilot, farm_plan & Python venv ==="
ls -ld "$HOME/StarRailCopilot" "$HOME/StarRailCopilot/.venv/bin/python" "$HOME/StarRailCopilot/config" "$HOME/StarRailCopilot/farm_plan" 2>&1 || true
"$HOME/StarRailCopilot/.venv/bin/python" --version 2>&1 || true
```

- 如果上述路径都存在且 `.venv/bin/python` 是 Python 3.10.x，直接跳到 **第四节（配置文件）** 或 **第九节（角色养成方案）**。
- 如果缺失，按 **第三节（从零安装）** 补齐。

---

## 三、从零安装（仅在自检缺失时执行）

1. **安装 MuMuPlayer Pro（macOS Apple Silicon）**
   - 安装到 `/Applications/MuMuPlayer Pro.app`，创建默认安卓实例（编号 `0`）。
   - 在实例 0 内安装《崩坏：星穹铁道》（国际服包名 `com.HoYoverse.hkrpgoversea`；国服按实际渠道包名），手动登录一次账号并进入游戏主界面，确认：
     - 游戏内语言为**简体中文**（与下方 `GameLanguage: "cn"` 对应）；
     - 模拟器分辨率设为 **1280×720（DPI 240）**；
     - 已经编好 1 号自动战斗队伍（`Team: 1`）并开启游戏内自动战斗。

2. **安装 StarRailCopilot（SRC）**
   ```bash
   git clone https://github.com/LmeSzinc/StarRailCopilot.git "$HOME/StarRailCopilot"
   cd "$HOME/StarRailCopilot"
   python3.10 -m venv .venv
   .venv/bin/pip install --upgrade pip
   .venv/bin/pip install -r requirements.txt
   ```
   > 如本机无 `python3.10`，先用 `brew install python@3.10` 安装。

3. **初始化配置文件**
   - 启动一次 WebUI 或复制模板生成 `~/StarRailCopilot/config/mumu_test.json`（名字可自定义，只要与脚本里的 `PROFILE` 一致）。

---

## 四、配置文件检查与设置（`~/StarRailCopilot/config/mumu_test.json`）

### 4.1 必查字段清单

| 配置路径 | 推荐值 | 说明 |
| --- | --- | --- |
| `Alas.Emulator.Serial` | `"127.0.0.1:<port>"` | 运行脚本会自动从 `mumutool info 0` 同步，无需手改 |
| `Alas.Emulator.GameClient` | `"android"` | 安卓模拟器 |
| `Alas.Emulator.PackageName` | `"OVERSEA-Asia"`（国际服） | 国际服常用 `OVERSEA-Asia`（涵盖 `com.HoYoverse.hkrpgoversea`）；国服填 `CN-Official` |
| `Alas.Emulator.GameLanguage` | `"cn"` | 与游戏内简体中文界面一致 |
| `Alas.Emulator.ScreenshotMethod` | `"scrcpy"` | 截图方式 |
| `Alas.Emulator.ControlMethod` | `"MaaTouch"` | 点击控制方式 |
| `Dungeon.PlannerTarget.Enable` | `true`（刷材料阶段）/ `false`（刷遗器阶段） | 由 `farm_manager.py pre-run` 自动切换 |
| `Dungeon.Dungeon.Name` | 目标副本英文 ID | 例如雳涌之径：`"Cavern_of_Corrosion_Path_of_Thundersurge"` |
| `Dungeon.Dungeon.NameAtDoubleRelic` | 同目标遗器本英文 ID | **务必同步设置**，否则双倍遗器活动期间会退回 `do_not_use` |
| `Dungeon.Dungeon.Team` | `1` | 游戏内 1 号编队 |
| `Ornament.Scheduler.Enable` | `false`（外圈/材料阶段）或 `true`（内圈阶段） | 刷位面饰品时开启并配置 `Ornament.Ornament.Dungeon` |
| `Weekly.Scheduler.Enable` | 仅当当前养成角色需要周本材料时为 `true` | 不跑固定周常；由 `farm_plan` 按材料需求自动开关 |
| `Rogue.Scheduler.Enable` | `false` | 模拟宇宙默认关闭 |
| `Assignment.Scheduler.Enable` | `true` | 委托收派 |
| `Freebies.Scheduler.Enable` | `true` | 邮件/支援奖励 |
| `DailyQuest.Scheduler.Enable` | `true` | 领取每日实训活跃度与 60 星琼 |
| `BattlePass.Scheduler.Enable` | `true` | 领取无名勋礼经验与奖励 |
| `DataUpdate.Scheduler.Enable` | `true` | 供脚本读取运行前后星琼（`StallerJade`） |

### 4.2 如何查任意副本或角色的准确英文 ID

不要靠猜，直接从 SRC 源码查关键字：

```bash
grep -rn -B 1 -A 4 "魔占之径" "$HOME/StarRailCopilot/tasks/dungeon/keywords/dungeon.py"
grep -rn -B 1 -A 4 "藿藿" "$HOME/StarRailCopilot/tasks/character/keywords/character_list.py"
```

把搜到的 `name='...'` 原样填入 `Dungeon.Dungeon.Name` / `NameAtDoubleRelic` / `PlannerTarget.Character`。

### 4.3 一键修改刷本目标并校验（不启动模拟器，0.3 秒完成）

```bash
cd "$HOME/StarRailCopilot"
.venv/bin/python - <<'PY'
import json
p = "config/mumu_test.json"
cfg = json.load(open(p, encoding="utf-8"))
target = "Cavern_of_Corrosion_Path_of_Possession"  # 按需替换为目标副本英文 ID
cfg["Dungeon"]["Dungeon"]["Name"] = target
cfg["Dungeon"]["Dungeon"]["NameAtDoubleRelic"] = target
cfg["Ornament"]["Scheduler"]["Enable"] = False
json.dump(cfg, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

from module.config.config import AzurLaneConfig
c = AzurLaneConfig("mumu_test", task="Dungeon")
assert c.Dungeon_Name == target, f"unexpected Dungeon_Name: {c.Dungeon_Name}"
assert c.Dungeon_NameAtDoubleRelic == target, f"unexpected NameAtDoubleRelic: {c.Dungeon_NameAtDoubleRelic}"
print("CONFIG VERIFIED OK:", c.Dungeon_Name)
PY
```

---

## 五、核心运行脚本（`~/StarRailCopilot/run_daily.sh`）

脚本职责（按执行顺序）：
1. 检查当天 `daily_done.log`（除非 `FORCE_RUN=1`）与 `run_daily.pid` 防止重复跑；获取 `/tmp/mumu_daily.lock` 互斥锁。
2. 后台无感冷启动 `MuMuPlayer Pro` 管理器与实例 0（`open -g -j -a` + `mumutool hide` 守护 + 焦点恢复 + ADB 静音流 `1..5`）。
3. 等待动态 ADB 端口与 Android 启动完成，同步 `Alas.Emulator.Serial`。
4. **调用角色养成调度器 `farm_plan/farm_manager.py pre-run`**（可通过 `FARM_PLAN_DISABLE=1` 临时跳过）：自动根据 `state.json` 写入今天的 `mumu_test.json`（材料/外圈/内圈/周本）并输出任务顺序 `TASKS=...`。
5. 按 `TASK_BIND` 显式 `bot.config.bind(TASK_NAME)` 依次运行：`restart` → `data_update(before)` → 业务任务（`assignment`、`freebies`、`weekly`[按需]、`ornament`[按需]、`dungeon`、`daily_quest`、`battle_pass`）→ `data_update(after)`，拦截 `Game not running` 并在失败时自动重启重试。某个任务重试 3 次仍失败时，先重启游戏再继续后面的任务，避免下一个任务从未知页面开始（借鉴了 BetterGI 的流程设计）。
6. 写入 `jades.csv` 与 `daily_done.log`（仅全部返回 `True` 且末尾为 `SUMMARY ALL_OK` 才记 `OK`）。
7. **调用 `farm_plan/farm_manager.py post-run --rc <RC>`**：检查当天 `PlannerTarget` 扫描结果，判断材料是否刷完、是否需要开启周本，以及是否推进到队列下一角色或收尾遗器/饰品阶段。
8. 关闭本次新建的模拟器实例/管理器并释放 `/tmp/mumu_daily.lock`。

---

## 六、运行与验收标准

### 6.1 后台启动命令

```bash
nohup "$HOME/StarRailCopilot/run_daily.sh" >/dev/null 2>&1 < /dev/null &
```

- 强制重跑测试：
  ```bash
  FORCE_RUN=1 nohup "$HOME/StarRailCopilot/run_daily.sh" >/dev/null 2>&1 < /dev/null &
  ```
- 紧急跳过培养目标扫描（例如大版本刚改 UI 尚未修完，先保当天体力不溢出）：
  ```bash
  FARM_PLAN_DISABLE=1 FORCE_RUN=1 nohup "$HOME/StarRailCopilot/run_daily.sh" >/dev/null 2>&1 < /dev/null &
  ```

### 6.2 验收命令（跑完后必须全部核对通过）

```bash
TODAY="$(date +%Y-%m-%d)"
echo "=== 1. daily_done.log ==="
grep "^${TODAY}" "$HOME/StarRailCopilot/log/daily_done.log" || echo "NOT DONE"

echo "=== 2. jades.csv (date,time,before,after,delta) ==="
grep "^${TODAY}" "$HOME/StarRailCopilot/log/jades.csv" || echo "NO JADE RECORD"

echo "=== 3. 核对实际刷的副本、farm_plan 状态与最终结果 ==="
grep -E "Running task: dungeon|DungeonList\(|SUMMARY |JADES |FARM_PLAN" "$HOME/StarRailCopilot/log/daily_${TODAY}.log" | tail -n 25
"$HOME/StarRailCopilot/.venv/bin/python" "$HOME/StarRailCopilot/farm_plan/farm_manager.py" status
```

**同时满足以下 4 条才算真正成功：**
1. `daily_done.log` 包含当天 `YYYY-MM-DD OK HH:MM:SS`；
2. 日志出现 `Running task: dungeon (bound Dungeon)` 且实际副本符合当天养成计划（不是默认的信用点花萼）；
3. 日志末尾是 `SUMMARY ALL_OK`，且未出现未恢复的 `Game not running`；
4. `jades.csv` 记录了当天的星琼增量（日常满 500 活跃度通常为 `+60`；若当天更早已被玩家手动领满 500 活跃度，日志可见 `All daily reward got` 且 `delta=0` 属正常）。

---

## 七、定时调度与日报约定

1. **与 1999 串行调度**：推荐每天 **7:00 AM 起** 与其他 MuMu 游戏串行运行（先星铁后 1999），每 30 分钟重试一次、最多重试两次（7:00、7:30、8:00），8:00 做静默验收与自愈。
2. **Mac 网络抖动容错**：远程连接 Mac 首次失败或显示离线时，先等 **1 分钟** 再重试一次，两次都不通才判为离线。
3. **日报格式**：正常跑完只发一行极简汇报：`星铁 星琼增加 X（每日）`，有无法自动解决的阻断异常时才展开说明。

---

## 八、常见坑与排错速查

| 现象 | 真正原因 | 解决办法 |
| --- | --- | --- |
| 配置了遗器本，却刷了信用点花萼（`Calyx_Golden_Treasures_Jarilo_VI`） | 调 `bot.run("dungeon")` 前没有 `bot.config.bind("Dungeon")` | 使用带 `TASK_BIND` 显式绑定的运行脚本 |
| 双倍遗器活动期间没吃双倍次数 | `Dungeon.Dungeon.NameAtDoubleRelic` 仍是 `"do_not_use"` | 把 `NameAtDoubleRelic` 同步改为目标遗器本英文 ID |
| 冷启动报 `invalidPort` / `invalidLaunch` | `MuMuPlayer Pro` 管理器未启动或刚启动未就绪 | 先 `open -g -j -a "MuMuPlayer Pro"` 等 `mumutool port` 就绪，再循环重试 `mumutool open 0` |
| 日志显示 `ALL_OK` 但游戏根本没打开 | 没先跑 `restart`，SRC 报 `Game not running` 后提前返回 | 先跑 `restart`，并用 logging sink 拦截 `Game not running` 判失败 |
| 游戏大版本改 UI 导致培养目标卡住 | 新命途/新滚动条/新弹窗使 SRC 模板失效 | 参见下方 **9.4 SRC 培养目标 UI 适配要点**；紧急时先用 `FARM_PLAN_DISABLE=1` 保体力再修补 |

---

## 九、角色养成自动化方案（法拉拉攻略 + 游戏内培养目标 + `farm_plan`）

当用户指定要养成的角色（或角色队列 + 收尾遗器/位面饰品目标）时，按以下三段式闭环执行：

### 9.1 架构与数据流

```
用户指定角色/队列
   ↓
[1] falala_lookup.py  —— 查法拉拉攻略 JSON（本地缓存 3 天，断网回退）
   ↓ 解析出：SRC 角色英文 ID、推荐外圈遗器本、推荐内圈位面饰品本
[2] farm_manager.py   —— 管理 state.json（当前角色、phase、queue、post_queue_relic_override）
   ↓ pre-run 写入 config/mumu_test.json
[3] SRC PlannerTarget —— 进游戏内「培养目标」自动扫描缺口（等级/光锥/行迹/周本/信用点）
   ↓ 自动清材料本；材料刷完后 post-run 自动切队列下一角色或进入指定遗器/饰品刷取
```

### 9.2 数据源与常用命令

- **法拉拉角色养成推荐数据源**：
  - 网页：`https://www.bilibili.com/toy/HDvatbl2RdJhTitq/index.html`
  - 实际 JSON 接口：`https://www.bilibilitoy.com/toy/HDvatbl2RdJhTitq/61767644354560-v124173/guide/archive.json`（缓存于 `~/StarRailCopilot/farm_plan/cache/archive.json`）。
  - 遗器套装名到副本名映射由 `falala_lookup.py` 内置表转换，再映射到 SRC `dungeon.py` 英文 ID。
- **常用命令（在 `~/StarRailCopilot` 下执行）**：
  ```bash
  # 1) 查某个角色的法拉拉推荐（先汇报给用户，确认后再写配置）
  .venv/bin/python farm_plan/falala_lookup.py "角色名"

  # 2) 设置当前养成目标（会自动切回 materials 阶段）
  .venv/bin/python farm_plan/farm_manager.py set-target "角色名" [--build N] [--inner-index N] [--cone SRC_CONE_ID]

  # 3) 查看当前状态与今日计划（不改配置）
  .venv/bin/python farm_plan/farm_manager.py status
  .venv/bin/python farm_plan/farm_manager.py show-plan
  ```

### 9.3 阶段流转与队列规则（`farm_plan/state.json`）

1. **角色材料阶段（`phase: "materials"`）**：
   - `PlannerTarget.Enable = True`，自动设置角色 80 级、普攻 6 / 战技 10 / 终结技 10 / 天赋 10（记忆命途含忆灵技能 6 / 天赋 6）。
   - `Dungeon.Name` 与 `NameAtDoubleRelic` 设为该角色推荐外圈，作为材料清完后的安全兜底。
   - **周本（`Weekly`）按需开关**：仅当 `state.json` 中 `weekly_needed: true`（由培养目标扫描出周本材料缺口触发）时开启，不跑固定周常；模拟宇宙（`Rogue`）保持关闭。
2. **多角色队列（`queue`）与收尾目标（`post_queue_relic_override`）**：
   - 当当前角色材料清零后，`post-run` 自动弹出 `queue` 中的下一个角色并切入其 `materials` 阶段（不会在材料刚刷完就强行自动切去交替刷该角色的遗器）。
   - 当 `queue` 也全部清空后，若配置了 `post_queue_relic_override`（例如持续刷某套位面饰品 `mode: "inner"`, `src_id: "Divergent_Universe_Smelted_Heart"` 浴火钢心 / 生命的翁瓦克），自动切到该阶段持续刷取，直到用户指定新目标。
   - 如需调整顺序或添加收尾目标，直接更新 `farm_plan/state.json` 的 `queue` 和 `post_queue_relic_override` 并用 `farm_manager.py show-plan` 校验。

### 9.4 SRC 新版「培养目标」UI 适配要点（重要排错经验）

游戏大版本改版（如新增命途图标导致左侧命途列从 8 个变成 10 个、或结果页改版）常会让 SRC 原生 Planner 报错，排查顺序如下：
1. **命途选择（`tasks/planner/ui.py` & `assets_planner_selectpath.py`）**：
   - 左侧命途列新增图标后坐标会整体上移/重排；识别当前选中命途优先用**白色高亮圆环**而不是旧静态模板，并更新各命途点击槽位及 `All_CHECK.png`。
2. **结果页滚动（`tasks/planner/scan.py`）**：
   - 新版结果页**不响应直接拖动右侧滚动条**（`RESULT_SCROLL` 会一直卡在 `0.02` 直到 `GameTooManyClickError`）。应改为拖动内容区左侧空白边，验证滚动值能从 `0.00` 走到 `1.00`（`Reached scroll end`）。
3. **`LastScan` 未写入（`tasks/planner/target.py`）**：
   - 写完规划结果后配置会被切回 `Alas` 任务，`PlannerTarget_LastScan` 在 `Alas` 下不可写会被静默丢弃。写入 `LastScan` 前**必须重新绑定 `Dungeon`**。
4. **菜单进入偶发卡住（`tasks/planner/ui.py`）**：
   - 菜单滑动未停稳就点容易误进「攻略指南/新角色」页；点完「游戏工具」后若出现变暗加载遮罩，脚本 3 秒重点一次会打断加载并退回主界面。处理方式：滑动后等菜单停稳再点、点击后 15 秒冷却防重击、掉回主界面自动重进菜单、落到攻略指南页自动关闭。
5. **验收培养目标修复**：单跑培养目标扫描后，必须确认 `config/mumu_test.json` 里 `Dungeon.PlannerTarget.LastScan` 更新为当天时间，且 `Dungeon.Planner` 已写入该角色的实际缺口材料。

---

## 十、官方版本更新与活动监测源（免登录、实测稳定）

定期检查游戏大版本维护、限时手打活动与 SRC 更新，以便在维护结束后第一时间更新游戏客户端 + SRC 并清掉更新后弹窗：
- **主源（HoYoLAB 官方公告 JSON API）**：
  - 公告/维护/双倍掉落：`https://bbs-api-os.hoyolab.com/community/post/wapi/getNewsList?gids=6&page_size=15&type=1`
  - 版本前瞻与活动汇总：`...&type=3`
  - 公告全文：`https://bbs-api-os.hoyolab.com/community/post/wapi/getPostFull?post_id=<id>`（正文在 `data.post.post.structured_content`）
- **备源**：官方 X `@honkaistarrail`（与公告同步发布）。
- **SRC 更新源**：`https://api.github.com/repos/LmeSzinc/StarRailCopilot/commits?sha=master&per_page=5`（SRC 按 `master` 提交滚动更新，不看 `/releases`）。
- **更新后处理**：大版本维护结束后，在后台更新 MuMu 内游戏客户端与 SRC（注意保留本地 Planner 补丁或合并冲突），启动一次清掉更新后的额外弹窗/协议页，再做一次完整验证；若公告含需要用户手打的限时活动或剧情，及时汇总截止时间提醒用户。

- 三个日常连续跑时，MuMu 只打开一次，中间不要关。星铁结束后如果绝区零或 1999 今天还没跑完，就保持 MuMu 开着。绝区零结束后如果 1999 今天还没跑完，也保持开着。最后一个还需要跑的游戏结束后，自己关闭 MuMuPlayer Pro，包括管理进程。不要每个游戏结束都关一次再打开。收尾由我自己做，不留给 Haotian 关（2026-12-26 14:08 PT：「以后跑完游戏你就把他关掉」「但是你自己没有做收尾工作」）。
