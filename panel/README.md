# panel/ — 游戏养成面板模板

这是一个三游戏养成面板的静态网页模板，覆盖《崩坏：星穹铁道》《重返未来：1999》《绝区零》。它展示每日任务结果、每日截图、养成规划和活动日历，并带一个用于保存任务和规划的 Cloudflare Pages worker。

**这里只有模板。** 账号数据被有意去掉了：每日游戏截图、每日任务完成细节、抽卡资源数量（星琼、雨滴、菲林等）、电量、活跃度、角色养成百分比、等级、洞悉、共鸣，以及和账号相关的预计完成日期，都换成了占位内容（「—」、`YYYY-MM-DD`、`img/screenshot-placeholder.svg`）。规划里的角色名保留，作为示例。

实际运行的面板部署在 Cloudflare Pages 上，并由 Cloudflare Access 限制访问。本仓库不托管那个面板，也不要把它公开部署或开启 GitHub Pages。

## 文件

| 文件 | 作用 |
| --- | --- |
| `index.html` | 首页：三张游戏卡片（点击进入对应详情页）、今日汇报、每日截图、3 天内即将结束的活动 |
| `hsr.html` / `r1999.html` / `zzz.html` | 各游戏详情页：顶部是该游戏的活动日历，下面是「当前规划」、可拖动的养成规划槽、角色搜索、发布任务、每日截图 |
| `calendar-embed.js` | 详情页顶部的活动日历：每个活动一条横条，只标注开始、结束和今天等关键日期，每个游戏一条时间轴 |
| `calendar.html` | 旧的独立日历地址，现在跳回首页 |
| `characters.js` | 角色名单，含拼音和首字母，用于模糊搜索（例如 `yjy` → 耀嘉音）。星穹铁道和绝区零来自 nanoka 的角色数据，`ROSTER_SOURCE` 记录了来源地址 |
| `events.js` | 三个游戏的活动日期（`EVENTS`），首页和日历都读它 |
| `_worker.js` | Cloudflare Pages advanced-mode worker：`/api/tasks` 把发布的任务和规划存进 KV（绑定名 `TASKS`），其余请求交给静态资源 |
| `img/card-*-pixiv.jpg` | 首页三张卡片的背景图（使用者选定的同人图，版权归原作者） |
| `img/screenshot-placeholder.svg` | 每日截图的占位图 |
| `PANEL_FOR_AI.md` | 给 AI 的维护说明 |

## 本地预览

```bash
cd panel
python3 -m http.server 8000
# 打开 http://localhost:8000/index.html
```

本地预览时没有 KV，`/api/tasks` 不可用，发布任务和规划同步会显示失败；规划仍会保存在浏览器的 localStorage 里。

## 部署（私有）

把本目录作为 Cloudflare Pages 项目的静态资源，`_worker.js` 放在部署目录根部，并绑定 KV 命名空间 `TASKS`。项目必须继续由 Cloudflare Access 保护，保持原来的链接，不要改成公开访问。部署所需的账号 ID、token 等不要写进仓库。
