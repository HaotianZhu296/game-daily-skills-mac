---
name: r1999-auto-daily-mac
description: "Use when setting up, running, debugging, or scheduling fully unattended background Reverse:1999 (重返未来：1999) daily farming and character material farming on macOS with MuMuPlayer Pro, M9A (MFAAvalonia), and Kornblume farm_plan, including noactivate.dylib background injection, Vision OCR raindrop tracking, WarehouseInventory, BalancedFarming inventory targets, Dust/Sharpodonty rotation, candy 24h config, resume-on-failure, and official update monitoring."
license: MIT
compatibility: "macOS on Apple Silicon; MuMuPlayer Pro; Python 3"
---
# 重返未来：1999 macOS 后台无感自动每日与角色刷材（MuMuPlayer Pro + M9A）

本指南面向**完全零基础的执行者或 AI**：只要严格按顺序执行每一节的命令与检查项，就能在一台 Apple Silicon macOS 电脑上稳定跑通《重返未来：1999》（国际服/官服）后台自动清每日与**按角色队列自动刷齐养成材料**，实现：
- **全程后台无感、不抢焦点**（MuMuPlayer Pro 后台启动 + `mumutool hide` + 焦点恢复；M9A 注入 `noactivate.dylib` 以 `NSApplicationActivationPolicyProhibited` 启动，绝不弹窗）；
- **全程静音且不动 Mac 系统音量**（通过 ADB 将模拟器 Android 音频流 `0–5` 设为 `0`）；
- **与同机其他 MuMu 自动化共用互斥锁 `/tmp/mumu_daily.lock`**，串行不冲突；
- **角色自动刷材（`farm_plan`）**：结合 Kornblume 开源材料数据 + M9A 仓库识别 + 智能均衡刷材料（库存保持），按角色队列自动刷齐材料并在攒够满级后通知用户手点升级；队列清空后自动恢复**按日奇偶轮换刷微尘 / 利齿子**；
- **吃 24h 内临期糖果，绝不花雨滴买体力**；
- **运行前后 macOS Vision OCR 自动截屏记录雨滴增量**；中途单个任务失败自动回主界面跳过失败项续跑剩余任务。

---

## 一、核心原则与安全红线（执行前必读）

1. **绝不使用 `sudo` 或 `rm`**：清理临时文件或旧副本一律用 `mv` 移到 `~/.Trash`；修改脚本或实例配置前先留 `.bak-...` 备份。
2. **只使用正确客户端 `~/M9A/m9a`**：不要打开错误打包的 `~/Applications/M9A.app`；运行前必须导出 `DOTNET_ROOT="$HOME/.dotnet"`。
3. **禁止用 `/usr/bin/nohup` 或 `/usr/bin/env` 包裹 `DYLD_INSERT_LIBRARIES`**：macOS SIP 会在执行 `/usr/bin/*` 系统二进制时剥离 `DYLD_*` 环境变量，导致 `noactivate.dylib` 失效、M9A 弹窗抢焦点！必须由 bash 直接 `DYLD_INSERT_LIBRARIES="$NOACT" "$MFAA_BIN" ... &` 启动。
4. **只做每日清体力和材料刷取，不自动推主线/活动图**；绝不花雨滴或纯雨滴买体力；开启 `吃糖` 且 `糖果有效期` 固定 `24h`。
5. **遇到登录/风控页（退出码 `5`）立刻停手**：保留现场截图并通知用户手动处理，绝不尝试自动输密码或绕过风控，绝不打印任何密码。

---

## 二、环境自检（先跑这一步，确认缺什么）

在目标 Mac 上执行：

```bash
echo "=== 1. MuMuPlayer Pro & ADB ==="
ls -ld "/Applications/MuMuPlayer Pro.app" \
       "/Applications/MuMuPlayer Pro.app/Contents/MacOS/mumutool" \
       "/Applications/MuMuPlayer Pro.app/Contents/MacOS/MuMu Android Device.app/Contents/MacOS/tools/adb" 2>&1 || true

echo "=== 2. M9A (MFAAvalonia) & .NET ==="
ls -ld "$HOME/M9A/m9a" "$HOME/.dotnet" "$HOME/M9A/farm_plan" 2>&1 || true

echo "=== 3. 无感核心组件 (noactivate.dylib / ocr / 脚本) ==="
ls -l "$HOME/M9A/noactivate/noactivate.dylib" "$HOME/M9A/ocr" \
      "$HOME/M9A/run_daily.sh" "$HOME/M9A/common.sh" \
      "$HOME/M9A/instance_tasks.py" "$HOME/M9A/remaining_tasks.py" 2>&1 || true

echo "=== 4. 实例配置 ==="
ls -l "$HOME/M9A/config/instances/" 2>&1 || true
```

- 全部存在 → 直接跳到 **第四节（配置核对）** 或 **第九节（角色刷材方案）**。
- 缺失某项 → 按 **第三节（从零搭建）** 补齐。

---

## 三、从零搭建（仅在自检缺失时执行）

### 3.1 基础软件准备
1. 安装 **MuMuPlayer Pro** 到 `/Applications/MuMuPlayer Pro.app`，在默认安卓实例（编号 `0`）中通过 Google Play 安装《重返未来：1999》（国际服 EN 包名 `com.bluepoch.m.en.reverse1999`；官服按对应包名），分辨率设为 **1920×1080**，手动登录一次账号并进到游戏主界面（能看到「邮件」「仓库」）。
2. 下载 macOS ARM64 版 **M9A（MFAAvalonia）** 解压到 `~/M9A/`，运行自带依赖脚本 `~/M9A/DependencySetup_依赖库安装_mac.sh`（确保 `~/.dotnet` 就绪）。
3. **动态 ADB 端口**：MuMuPlayer Pro 每次启动的 ADB 端口由 `mumutool info 0` / `mumutool port` 给出（如 `127.0.0.1:26625`），`common.sh` 会在启动后自动探测并同步到 M9A 实例配置。

### 3.2 编译 `noactivate.dylib`（M9A 真正无弹窗、不抢焦点的核心）

将 `noactivate.m` 保存到 `~/M9A/noactivate/noactivate.m`（Hook `NSApplication` 为 `NSApplicationActivationPolicyProhibited` 并将所有 `NSWindow` 设为透明不抢焦点），用以下命令编译：

```bash
mkdir -p "$HOME/M9A/noactivate"
clang -dynamiclib -framework AppKit -framework Foundation -fobjc-arc \
  -o "$HOME/M9A/noactivate/noactivate.dylib" "$HOME/M9A/noactivate/noactivate.m"
```

### 3.3 编译 macOS 原生 Vision OCR 小工具（`~/M9A/ocr.swift`）

用于截屏识别主界面（「邮件」「仓库」）、登录/风控页以及右上角雨滴数字：

```swift
import Vision
import AppKit
let path = CommandLine.arguments[1]
guard let img = NSImage(contentsOfFile: path), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { print("cannot load"); exit(1) }
let req = VNRecognizeTextRequest()
req.recognitionLevel = .accurate
req.recognitionLanguages = ["zh-Hans","en-US"]
req.usesLanguageCorrection = false
try VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
for o in req.results ?? [] {
    if let t = o.topCandidates(1).first {
        let b = o.boundingBox
        print(String(format:"%.3f %.3f %.3f %.3f %@", b.minX, 1-b.maxY, b.width, b.height, t.string))
    }
}
```
```bash
swiftc -O -o "$HOME/M9A/ocr" "$HOME/M9A/ocr.swift"
```

---

## 四、M9A 实例配置核对（`~/M9A/config/instances/<id>.json`）

在 M9A 中建好日常实例（名称可用环境变量 M9A_INSTANCE_NAME 指定，默认「日常」），核对以下关键设置：
1. **资源 / 区服**：`Resource = "国际服（EN）"`（对应包名 `com.bluepoch.m.en.reverse1999`）。
2. **ADB 连接**：由 `common.sh` 每次启动自动把 MuMuPlayer Pro 的动态端口和自带 `adb` 路径同步写入实例 JSON。
3. **每日任务列表**：勾选日常所需任务（荒原、意志解析/每日心相、常规作战、任务领取等），**不勾选推主线/推活动图**。
4. **吃糖设置**：在 `每日心相（意志解析）`、`常规作战`、`智能均衡刷材料` 中开启 `吃糖` 且将 `糖果有效期` 设为 **`24h`**（绝不花雨滴买体力）。
5. **刷材与轮换**：
   - 当 `~/M9A/farm_plan/state.json` 存在未完成的角色队列时，`pre-run` 自动临时关闭普通 `Combat` 并开启 `BalancedFarming`（`库存保持`）按目标刷齐角色材料，跑完 `post-run` 自动还原实例配置；
   - 当角色队列为空时，按日期序数奇偶轮换 `Combat` 资源关（奇数日 `尘埃运动 06` 微尘，偶数日 `铸币美学 06` 利齿子）。

---

## 五、核心运行脚本架构

1. `~/M9A/common.sh`：
   - 共享互斥锁 `acquire_mumu_lock`（`/tmp/mumu_daily.lock`）；
   - `start_mumu`（`open -g -j -a "MuMuPlayer Pro"` + `mumutool hide` 守护 + 焦点恢复 + 动态 ADB 端口同步 + `silence_android` 静音流 `0..5`）；
   - `ensure_game`、`prepare_game`（遇到登录/风控返回退出码 `5`）、`ensure_main`、`capture_raindrops`（Vision OCR 写 `raindrops.csv`）、`choose_stage`、`cleanup_all`。
2. `~/M9A/remaining_tasks.py` & `~/M9A/instance_tasks.py`：单个子任务失败时计算剩余任务、临时仅勾选剩余项续跑（最多 2 次），并在结束时还原实例 JSON。
3. `~/M9A/run_daily.sh`：
   - 获取锁 → 后台启动 MuMu → 进游戏 → 调 `farm_plan/farm_manager.py pre-run`（支持 `FARM_PLAN_DISABLE=1` 跳过）→ 启动 M9A（注入 `noactivate.dylib`）→ 失败续跑 → 截屏记录运行前后雨滴 → `EXIT` trap 中还原实例配置、调用 `farm_manager.py post-run --rc "$DONE"`、优雅关闭 M9A 与本次新建的 MuMu 并释放互斥锁。

---

## 六、运行与验收标准

### 6.1 后台启动命令

```bash
nohup "$HOME/M9A/run_daily.sh" 10800 >/dev/null 2>&1 < /dev/null &
```
> 注意：`nohup` 只包裹外层 `run_daily.sh`，`m9a` 内部仍由 bash 直接注入 `noactivate.dylib`，不受 SIP 影响。

### 6.2 验收命令（跑完后核对）

```bash
TODAY="$(date +%Y-%m-%d)"
echo "=== 1. raindrops.csv (before / after) ==="
grep "^${TODAY}" "$HOME/M9A/logs/raindrops.csv" || echo "NO RECORD"

echo "=== 2. farm_plan 状态 ==="
python3 "$HOME/M9A/farm_plan/farm_manager.py" status 2>/dev/null || true

echo "=== 3. 主日志关键行 ==="
grep -E "noactivate|all tasks completed|LOGIN/RISK|ERROR|raindrops\(|farm_plan" \
  "$HOME/M9A/logs/daily-$(date +%Y%m%d).log" | tail -n 25
```

**同时满足以下 4 条才算真正成功：**
1. `mfaa-*.log` 顶部出现 `[noactivate] v2 loaded`（全程无弹窗、未抢焦点）；
2. 主日志出现 `M9A: all tasks completed` 且无 `LOGIN/RISK`；
3. `raindrops.csv` 有当天的 `before` 与 `after` 记录，可算出增量；
4. `farm_plan/state.json` 已刷新当日库存与缺口（若 `ready_to_notify` 非空，立即通知用户该角色材料已够满级），且结束后 `m9a` 已退出、`/tmp/mumu_daily.lock` 已释放。

---

## 七、定时调度与日报约定

1. **与星铁串行调度**：每天 **7:00 AM 起** 与星铁串行运行（先星铁后 1999），每 30 分钟重试一次、最多重试两次（7:00、7:30、8:00），8:00 做静默验收与自愈。
2. **Mac 网络抖动容错**：远程连 Mac 首次失败或显示离线时，先等 **1 分钟** 再重试一次，两次都不通才判为离线。
3. **日报格式**：正常跑完只发一行极简汇报：`1999 雨滴增加 X（每日）`（若某角色材料已攒齐满级，附注提醒用户手动点升级）；遇登录/风控（退出码 5）或无法自愈异常时才展开说明。

---

## 八、常见坑与排错速查

| 现象 | 真正原因 | 解决办法 |
| --- | --- | --- |
| M9A 弹窗抢焦点 | 用了 `/usr/bin/nohup` 或 `/usr/bin/env` 包裹 `DYLD_INSERT_LIBRARIES` | 确保由 bash 直接执行 `DYLD_INSERT_LIBRARIES="$NOACT" "$MFAA_BIN" ... &` |
| `m9a` 启动秒退报找不到 .NET | 未设置 `DOTNET_ROOT="$HOME/.dotnet"` | 确保 `common.sh` 导出 `DOTNET_ROOT` |
| M9A 某个子任务失败导致后面全跳过 | M9A 遇 `子任务运行失败` 会中止整轮 | 使用 `remaining_tasks.py` + `instance_tasks.py` 自动跳过失败项续跑 |
| `prepare_game` 返回退出码 `5` | 出现密码登录 / 验证码 / 104090 风控页 | 保留 `logs/blocked-login-*.png`，通知用户手动登录一次 |
| `raindrops.csv` 记成 `NA` | 截图时未回到主界面，右上角资源栏被遮挡 | 先调 `ensure_main` 确认 OCR 识别到「邮件」+「仓库」后再截屏 |
| Kornblume 中文名与 M9A 对不上 | 如 Kornblume 叫「林娑典」、M9A 叫「木娑典」 | 一律按英文名 / M9A 物料数字 ID 映射，不要用中文字符串硬匹配 |

---

## 九、角色自动刷材方案（Kornblume + M9A 仓库识别 + 库存保持）

1999 没有游戏内「培养目标」页面，因此采用**半自动养成闭环**：系统自动算缺口并每天刷齐材料，攒够升满级后通知用户手动点升级、共鸣摆放、狂想和心相。

### 9.1 数据源与工具
- **材料规划主源（开源 JSON）**：[Kornblume](https://windbow27.github.io/kornblume/)（GitHub `windbow27/kornblume/public/data/` 含 `arcanists.json`、`formulas.json`、`items.json` 及中文映射，缓存于 `~/M9A/farm_plan/cache/`，3 天 TTL + 断网回退）。
- **配装/心相/共鸣摆放码参考**：[Prydwen](https://www.prydwen.gg/re1999/characters/) 与社区节奏榜（供需要手点配装时参考）。
- **核心脚本（`~/M9A/farm_plan/`）**：
  - `kornblume_lookup.py`：解析角色名与常见别名，计算洞悉 I–III + 1→洞3 60级 + 共鸣 2–10（狂想默认单独列出不混入基础目标），并**先扣除仓库已有的高阶金/紫成材再向下拆解合成配方**，避免多刷体力。
  - `farm_manager.py`：管理 `state.json`（当前活跃角色 `active`、待刷队列 `queue`、已完成 `completed`、待通知 `ready_to_notify`）。

### 9.2 常用命令

```bash
# 设置角色刷材队列（按顺序依次刷齐）
python3 ~/M9A/farm_plan/farm_manager.py set-queue 角色A 角色B 角色C

# 查看当前库存快照、各材料缺口与队列状态
python3 ~/M9A/farm_plan/farm_manager.py status
python3 ~/M9A/farm_plan/farm_manager.py show-plan

# 通知用户某角色材料已满后，清空待通知标记
python3 ~/M9A/farm_plan/farm_manager.py ack-notify [角色名]
```

### 9.3 工作流与边界
- **库存扫描**：M9A 的 `WarehouseInventory` 扫描 58 种主线/洞悉材料，`BalancedFarming` 内的 `DepotCurrencyInspect` 扫描微尘（`205`）与利齿子儿（`203`），共同写入 `~/M9A/config/warehouse_inventory.json`。
- **库存保持（26 种可自动刷材料）**：覆盖微尘、利齿子儿、12 种紫主线材料及岩/星/木/兽 12 种洞悉卷轴（灵/智角色混用其中两系洞悉卷轴，同样完整覆盖）。
- **非体力/手动物料**：共鸣专属材（片刻的喧嚣、一瞬的躁动、交错的战栗）来自深眠/商店，少量蓝材随紫材本副产物掉落，均不单独占用日常体力；狂想材料单独列出供用户按需决定。
- **满级通知与队列推进**：`post-run` 检测到当前活跃角色的 `库存保持` 缺口全部归零后，将其移入 `completed` + `ready_to_notify` 并自动推进到 `queue` 下一角色；所有角色完成后自动恢复微尘/利齿子轮换。

---

## 十、官方版本更新与活动监测源（免登录、实测稳定）

定期检查国际服版本维护公告、限时手打活动与 M9A 新版发布，便于维护结束后及时更新客户端与 M9A 并清掉更新后弹窗：
- **主源（深蓝官方 JSON 接口）**：
  - `POST https://re1999.bluepoch.com/activity/official/websites/information/query`
  - 维护与系统公告：`{"current":1,"pageSize":20,"gameId":60001,"informationType":2}`
  - 活动与版本前瞻：`{"current":1,"pageSize":20,"gameId":60001,"informationType":3}`
- **备源**：官方 X `@Reverse1999_GL`。
- **M9A 更新源**：`https://api.github.com/repos/MAA1999/M9A/releases/latest`（macOS ARM64 包名为 `M9A-macos-aarch64-v*-MFAA.tar.gz`）。
- **更新后处理**：大版本维护结束后，在后台更新 MuMu 内客户端与 M9A（保留本地 `common.sh`、`run_daily.sh`、`farm_plan` 与实例配置），启动一次清掉更新弹窗并做完整验证；若公告含需要用户手打的限时活动，汇总截止时间提醒用户。

- 三个日常连续跑时，MuMu 只打开一次，中间不要关。星铁结束后如果绝区零或 1999 今天还没跑完，就保持 MuMu 开着。绝区零结束后如果 1999 今天还没跑完，也保持开着。最后一个还需要跑的游戏结束后，自己关闭 MuMuPlayer Pro，包括管理进程。不要每个游戏结束都关一次再打开。收尾由我自己做，不留给 Haotian 关（2026-12-26 14:08 PT：「以后跑完游戏你就把他关掉」「但是你自己没有做收尾工作」）。
