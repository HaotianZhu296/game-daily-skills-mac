---
name: zzz-auto-daily-mac
description: "Use when setting up, running, debugging, or scheduling fully unattended background Zenless Zone Zero (绝区零 / ZZZ, Global America) daily errands on macOS with MuMuPlayer Pro and the self-contained ADB + macOS Vision OCR script zzz_daily.py, including background/muted MuMu launch, shared MuMu lock, Inter-Knot Membership and video store popup handling, engagement milestone verification, polychrome tracking, safety guards against spending Polychrome/Monochrome, and official update monitoring."
license: MIT
compatibility: "macOS on Apple Silicon; MuMuPlayer Pro; Python 3 (Pillow optional)"
---
# 绝区零（Zenless Zone Zero）macOS 后台无感自动每日（MuMuPlayer Pro + ADB + Vision OCR）

本指南面向**完全零基础的执行者或 AI**：只要严格按顺序执行每一节的命令与检查项，就能在一台 Apple Silicon macOS 电脑上稳定跑通《绝区零》（国际服美服，包名 `com.HoYoverse.Nap`）后台自动清每日，实现：
- **全程后台无感、不抢焦点**（MuMuPlayer Pro 后台启动 + 守护循环持续 `mumutool hide`）；
- **全程静音且不动 Mac 系统音量**（通过 ADB 将模拟器 Android 音频流 `0–5` 设为 `0`）；
- **与同机其他 MuMu 自动化（星铁、1999）共用互斥锁 `/tmp/mumu_daily.lock`**，串行不冲突；
- **每日事项**：录像店营业、咖啡店免费咖啡、刮刮卡 / 惊喜盒、领取每日活跃度奖励（100/200/300/400）与丽都周纪、领取邮件与新艾利都城市基金**免费**奖励；
- **运行前后在「信号搜寻」界面顶部读取菲林（Polychrome）数量**，算出当日增量；
- **绝不花菲林 / 原装菲林（Polychrome / Monochrome）买电量、等级或抽卡**。

参考的开源项目：录像店上架录像带等界面的点击区域参考了 [OneDragon](https://github.com/OneDragon-Anything/ZenlessZoneZero-OneDragon) 的实现思路；MuMu 后台启动、静音和互斥锁复用本仓库 `r1999/common.sh`。

---

## 一、核心原则与安全红线（执行前必读）

1. **绝不使用 `sudo` 或 `rm`**：清理临时文件一律用 `mv` 移到 `~/.Trash`；修改脚本前先在同目录留 `.bak-...` 备份。
2. **绝不消费付费货币**：脚本内置 `guard_no_polychrome_spend`，一旦识别到同时带「Cancel」和「Confirm / Exchange / Purchase」且提到 Polychrome / Monochrome / 电量的确认弹窗，一律点 **Cancel**。
3. **如实判定成功**：不能只看进程退出。必须同时满足：活跃度 ≥ 400、400 档里程碑图标已变绿、录像店委托卡片进度为 `1/1`（若能读到），脚本才会输出 `status: ok` 并返回 `0`。
4. **「Max Engagement Today」旁的数字是上限 400，不是当前活跃度**：当前活跃度要看活跃度里程碑图标是否变绿（脚本用 `milestone_green_ratios` 统计绿色像素比例）。
5. **只做每日事项，不自动推主线 / 活动剧情**；新活动与新剧情留给用户自己玩。
6. **遇到登录页立刻停手**：保留现场并通知用户手动登录，绝不尝试自动输密码，绝不打印任何密码或登录凭据。

---

## 二、环境自检（先跑这一步，确认缺什么）

在目标 Mac 上执行：

```bash
echo "=== 1. MuMuPlayer Pro & ADB ==="
ls -ld "/Applications/MuMuPlayer Pro.app" \
       "/Applications/MuMuPlayer Pro.app/Contents/MacOS/mumutool" \
       "/Applications/MuMuPlayer Pro.app/Contents/MacOS/MuMu Android Device.app/Contents/MacOS/tools/adb" 2>&1 || true

echo "=== 2. ZZZ 脚本与依赖（common.sh / OCR）==="
ls -l "$HOME/ZZZDaily/run_daily.sh" "$HOME/ZZZDaily/zzz_daily.py" "$HOME/ZZZDaily/stop.sh" \
      "$HOME/M9A/common.sh" "$HOME/M9A/ocr" 2>&1 || true

echo "=== 3. 可选：带 Pillow 的 Python（活跃度里程碑颜色判断）==="
ls -l "$HOME/M9A/python/bin/python3" 2>&1 || true

echo "=== 4. 游戏是否已安装 ==="
```

- 游戏安装检查：MuMu 启动后执行 `adb shell pm list packages com.HoYoverse.Nap`，能列出包名即已安装。
- 全部存在 → 直接跳到 **第四节（脚本架构）**。
- 缺失某项 → 按 **第三节（从零搭建）** 补齐。

---

## 三、从零搭建（仅在自检缺失时执行）

### 3.1 基础软件准备
1. 安装 **MuMuPlayer Pro** 到 `/Applications/MuMuPlayer Pro.app`，在默认安卓实例（编号 `0`）中通过 Google Play 安装《绝区零》国际服（美服，包名 `com.HoYoverse.Nap`），分辨率设为 **1280×720**（脚本坐标按此分辨率编写），游戏语言设为 **English**（OCR 匹配的是英文界面文字）。
2. 手动登录一次账号并进入新艾利都（能看到右上角时间与星期）。
3. **动态 ADB 端口**：`run_daily.sh` 启动 MuMu 后用 `adb devices` 自动取当前已连接的 `127.0.0.1:<port>` 串号，并通过 `ADB_SERIAL` 传给 `zzz_daily.py`，无需手写端口。

### 3.2 准备 OCR 与公共函数
- `~/M9A/ocr`：macOS Vision OCR 小工具，编译方法见 `skills/r1999-auto-daily-mac/SKILL.md` 第 3.3 节（源码 `r1999/ocr.swift`）。
- `~/M9A/common.sh`：本仓库 `r1999/common.sh`，提供 `acquire_mumu_lock`、`start_mumu`（后台启动 + 隐藏 + 静音）、`release_mumu_lock` 以及 `ADB`、`MUMU` 路径。

### 3.3 复制脚本

```bash
mkdir -p "$HOME/ZZZDaily/log"
cp zzz/run_daily.sh zzz/zzz_daily.py zzz/stop.sh "$HOME/ZZZDaily/"
chmod +x "$HOME/ZZZDaily/"*.sh "$HOME/ZZZDaily/zzz_daily.py"
```

---

## 四、核心运行脚本架构

1. `~/ZZZDaily/run_daily.sh`：
   - 单实例 PID 文件 `log/run_daily.pid`，已有运行中的实例则直接退出；
   - `source ~/M9A/common.sh` → 获取互斥锁 → `start_mumu` 后台隐藏启动 MuMu → 取 ADB 串号；
   - 启动后台守护循环：每 5 秒 `mumutool hide` 并把 Android 音频流 `0–5` 静音；
   - 调用 `zzz_daily.py`，最多 2 次尝试；解析输出中的 `ZZZ_SUMMARY_JSON:` 行，追加写入 `log/polychromes.csv`；
   - 成功写 `<日期> OK ...` 到 `log/daily_done.log` 并输出 `=== ZZZ Daily Run COMPLETED OK ===`，失败写 `FAIL`；
   - `EXIT` trap：停守护循环、`am force-stop` 游戏、`mumutool close 0`、释放互斥锁。
2. `~/ZZZDaily/zzz_daily.py`（ADB 截屏 + OCR 状态机，1280×720）：
   - `launch_and_enter_game`：启动游戏，处理加载 / 更新提示、标题页「Press to Play」、登录奖励弹窗、公告，以及**绳网会员（Inter-Knot Membership）每日到账弹窗**（识别 `received today` / `membership N days remaining` 后点弹窗本身关闭，奖励自动发放，不会消费）；
   - `read_polychrome`：进入「信号搜寻」界面，读取顶部菲林数字后返回（**绝不点抽卡按钮**）；
   - `do_video_store`：从委托卡片进入录像店；关闭「Yesterday's Account」收益弹窗（点其右上角 X）、处理店员询问今日业绩的提示（选「View Business Performance」）、选宣传员、用「Recommended Tapes」上架录像带、点 Open，直到出现「prosperous store opening」；最后回到委托卡片核对进度；
   - `do_coffee`、`do_scratch_or_surprise`：咖啡店免费咖啡、刮刮卡 / 惊喜盒；
   - `claim_errands_and_ridu_weekly`：点四个活跃度里程碑并领取丽都周纪；
   - `claim_mail_and_city_fund`：领取邮件，以及城市基金的拓展任务与**免费**等级奖励；
   - 结束后再次读取菲林与活跃度，输出 `ZZZ_SUMMARY_JSON:{...}`。
3. `~/ZZZDaily/stop.sh`：停止运行中的 `run_daily.sh` 与 `zzz_daily.py`，关闭游戏和 MuMu，并在锁的持有进程已不存在时把失效的 `/tmp/mumu_daily.lock` 移到 `~/.Trash`。

可覆盖的环境变量：`ADB`（adb 路径）、`ADB_SERIAL`（默认 `127.0.0.1:26624`，由 `run_daily.sh` 自动传入实际串号）、`OCR_BIN`（默认 `~/M9A/ocr`）。截屏临时文件写在 `~/BotTemp/zzz_daily/`。

---

## 五、运行与验收标准

### 5.1 后台启动命令

```bash
nohup "$HOME/ZZZDaily/run_daily.sh" >/dev/null 2>&1 < /dev/null &
```

停止：`"$HOME/ZZZDaily/stop.sh"`

### 5.2 验收命令（跑完后核对）

```bash
TODAY="$(date +%Y-%m-%d)"
echo "=== 1. 完成记录 ==="
grep "^${TODAY}" "$HOME/ZZZDaily/log/daily_done.log" || echo "NO RECORD"

echo "=== 2. polychromes.csv（当天 before / after / delta / 活跃度）==="
grep "^${TODAY}" "$HOME/ZZZDaily/log/polychromes.csv" || echo "NO RECORD"

echo "=== 3. 主日志关键行 ==="
grep -E "COMPLETED OK|FAILED|INCOMPLETE|SAFETY GUARD|Membership|Video store|Engagement milestones|OCR Polychrome|ERROR" \
  "$HOME/ZZZDaily/log/daily_${TODAY}.log" | tail -n 30
```

**同时满足以下条件才算真正成功：**
1. `daily_done.log` 当天记录为 `OK`，日志出现 `=== ZZZ Daily Run COMPLETED OK ===`；
2. 汇总 JSON 中 `status` 为 `ok`，`errands_pts` ≥ 400 且 `milestones["400"]` 为 `true`；
3. `errand_cards.video_store` 为 `1/1`（能读到时）；
4. 日志中没有 `SAFETY GUARD` 之外被确认的消费，`polychromes.csv` 当天有记录且菲林没有减少；
5. 结束后游戏与 MuMu 已关闭，`/tmp/mumu_daily.lock` 已释放。

---

## 六、定时调度与日报约定

1. **串行调度**：每天 **7:00 AM 起** 与星铁、1999 串行运行（星铁 → 1999 → 绝区零），每 30 分钟重试一次、最多重试两次（7:00、7:30、8:00），8:00 做静默验收与自愈。
2. **日报格式**：正常跑完只发一行极简汇报：`绝区零 菲林增加 X（每日）`，并可附上「信号搜寻」（卡池）界面截图；今天开了新活动或活动快结束时，在资源增量之后各加一行简短提醒。
3. **Mac 网络抖动容错**：远程连 Mac 首次失败或显示离线时，先等 **1 分钟** 再重试一次，两次都不通才判为离线。

---

## 七、常见坑与排错速查

| 现象 | 真正原因 | 解决办法 |
| --- | --- | --- |
| 登录后卡在进游戏途中 | 绳网会员每日到账弹窗盖住界面 | 确认 `dismiss_membership_popup` 能识别 `received today` / `membership` 并点弹窗关闭 |
| 录像店一直打不开 | 「Yesterday's Account」弹窗点中间无效 | 点弹窗右上角 X（`977, 110`）关闭 |
| 提示「Videotape not in stock」 | 货架为空就点了 Open | 先 Confirm，再通过空货架的「+」进入录像带选择，点「Recommended Tapes」上架 |
| 活跃度显示 400 但实际没满 | 读到的是「Max Engagement Today」上限 | 用里程碑图标是否变绿判断活跃度 |
| 活跃度无法判断（返回 `None`） | 缺少带 Pillow 的 `~/M9A/python/bin/python3` | 安装 Pillow 或提供带 Pillow 的 Python |
| `ERROR: No MuMu ADB device connected` | MuMu 尚未启动完成或 ADB 未连上 | 确认 `start_mumu` 成功，`adb devices` 能看到 `device` 状态的串号 |
| OCR 识别不到按钮文字 | 游戏语言不是英文，或分辨率不是 1280×720 | 把游戏语言改为 English，分辨率设为 1280×720 |

---

## 八、官方版本更新与活动监测源（免登录）

定期检查国际服版本维护公告与限时活动，便于维护结束后更新客户端并清掉更新后弹窗，以及在新活动开放或活动快结束时提醒用户：
- **主源（HoYoLAB 官方公告 JSON API）**：
  - 公告/维护：`https://bbs-api-os.hoyolab.com/community/post/wapi/getNewsList?gids=8&page_size=15&type=1`
  - 版本前瞻与活动：`...&type=3`
  - 公告全文：`https://bbs-api-os.hoyolab.com/community/post/wapi/getPostFull?post_id=<id>`
- **备源**：官方 X `@ZZZ_EN`。
- **更新后处理**：大版本维护结束后，在后台更新 MuMu 内游戏客户端，启动一次清掉更新后的额外弹窗，再做一次完整验证；若界面文字或布局变化导致识别失败，对照 OneDragon 等开源项目的处理方式修复。

- 三个日常连续跑时，MuMu 只打开一次，中间不要关。星铁结束后如果绝区零或 1999 今天还没跑完，就保持 MuMu 开着。绝区零结束后如果 1999 今天还没跑完，也保持开着。最后一个还需要跑的游戏结束后，自己关闭 MuMuPlayer Pro，包括管理进程。不要每个游戏结束都关一次再打开。收尾由我自己做，不留给 Haotian 关（2026-12-26 14:08 PT：「以后跑完游戏你就把他关掉」「但是你自己没有做收尾工作」）。
