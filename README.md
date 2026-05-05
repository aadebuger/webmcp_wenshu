# WebMCP — 基于 Agent Browser 的网页自动化工具集

通过 [ProwlDemoMac](https://github.com/user/ProwlDemoMac)（macOS Agent Browser）的 MCP 接口，用 Python 驱动真实浏览器完成网页搜索、内容提取、文件下载等任务。

## 架构

```
Python 脚本 (MCP Client)
    ↓ Streamable HTTP
ProwlDemoMac (MCP Server, port 9315)
    ↓ 28 tools: navigate / snapshot / click / fill / execute_js ...
WKWebView (真实浏览器)
    ↓
目标网站
```

所有脚本共用同一个 Prowl 实例，无需 Selenium / Playwright，无 ChromeDriver 依赖。

## 环境准备

```bash
# 1. 安装依赖
pip install fastmcp
# 或
uv add fastmcp

# 2. 启动 ProwlDemoMac，点击 MCP 面板的 "Start"
# 确认状态栏显示绿点 + 端口 9315

# 3. 所有脚本默认连接地址
# PROWL = "http://127.0.0.1:9315/mcp"
# 如需远程连接，改为 Mac 的局域网 IP
```

## 工具列表

| 脚本 | 功能 | 用法 |
|---|---|---|
| `get_page_text.py` | 获取当前页面全部文字并存 txt | `python get_page_text.py [url] [output.txt]` |
| `google_search_agent.py` | Google 搜索，返回标题+链接 | `python google_search_agent.py "关键词" [条数]` |
| `npc_click_download.py` | 国家法律法规数据库搜索+下载 | `python npc_click_download.py [关键词]` |
| `gov_titles_crawler.py` | 政府规章库逐页抓标题 | `python gov_titles_crawler.py [output.json] [页数]` |
| `wenshu_titles.py` | 裁判文书网逐页抓标题 | `python wenshu_titles.py [output.json] [页数]` |
| `wenshu_save_all.py` | 裁判文书网逐条保存正文 | `python wenshu_save_all.py [输出目录]` |

---

## 1. get_page_text.py — 网页转文字

获取 Agent Browser 当前页面（或指定 URL）的全部文字，保存为 txt。

```bash
# 抓当前页面
python get_page_text.py

# 导航到指定 URL 再抓
python get_page_text.py https://www.gov.cn/zhengce/202401/content_6927648.htm

# 指定输出文件名
python get_page_text.py https://www.gov.cn/zhengce/202401/content_6927648.htm 行政法规.txt
```

```python
# 核心逻辑
await c.call_tool("navigate", {"url": url})
r = await c.call_tool("execute_js", {"code": "return document.body.innerText;"})
```

---

## 2. google_search_agent.py — Google 搜索

通过 Agent Browser 打开 Google 搜索页，用 snapshot 解析结果列表，返回标题和 ref。

```bash
python google_search_agent.py "code agent" 10
```

输出示例：
```
✓ 共 8 条:

[1] Best AI Coding Agents Summer 2025 | by Martin ter Haak - Med
    ref: e38  ← 用 click 进入

[2] OpenCode | The open source AI coding agent
    ref: e56  ← 用 click 进入
```

结果同时保存到 `google_results.json`。

---

## 3. npc_click_download.py — 法律法规下载

自动在 [国家法律法规数据库](https://flk.npc.gov.cn) 搜索关键词，勾选第一条结果，点击批量下载。

```bash
python npc_click_download.py 民法典
```

流程：
1. 打开首页 → 聚焦搜索框 → 输入关键词 → 回车
2. 轮询等结果页（最多 180s）
3. 勾选第一条 checkbox → 点击「批量下载文件」
4. WebView 触发下载

---

## 4. gov_titles_crawler.py — 政府规章标题采集

手动在 Agent Browser 打开目标列表页（如 [国家规章库](https://www.gov.cn/zhengce/xxgk/gjgzk/index.htm) 的四川省地方政府规章），然后运行脚本逐页采集标题。

```bash
# 先在 Agent Browser 手动导航到列表页，然后
python gov_titles_crawler.py sichuan_rules.json 30
```

输出 JSON 格式：
```json
[
  {"title": "四川省地名管理办法", "page": 1},
  {"title": "四川省道路交通安全责任制规定", "page": 1},
  ...
]
```

从 snapshot 的 `link` 节点提取标题，自动过滤导航和页脚链接。支持自动翻页、增量保存、去重检测。

---

## 5. wenshu_titles.py — 裁判文书标题采集

手动在 Agent Browser 打开 [裁判文书网](https://wenshu.court.gov.cn) 的搜索结果页，逐页采集文书标题。

```bash
python wenshu_titles.py wenshu_titles.json 100
```

每页 5 条，最多 100 页 = 500 条。翻页间隔 10 秒，增量保存。

输出 JSON 格式：
```json
[
  {"title": "江苏龙泉汽车贸易发展有限公司...行政裁定书", "page": 1},
  {"title": "李某琴、长春市二道区人民政府...行政判决书", "page": 1},
  ...
]
```

---

## 6. wenshu_save_all.py — 裁判文书正文保存

在文书列表页逐条点入详情，调用 `get_page_text.py` 抓取正文，保存为 txt 后返回继续。

```bash
# 确保 get_page_text.py 在同一目录
python wenshu_save_all.py wenshu_docs
```

每条文书间隔 10 秒，已存在的文件自动跳过（支持断点续抓）。

---

## Prowl MCP 工具速查

脚本中用到的 Prowl MCP 工具：

| 工具 | 说明 | 示例 |
|---|---|---|
| `navigate` | 打开 URL | `{"url": "https://..."}` |
| `snapshot` | 获取页面可访问性树（含 ref） | `{"interactive_only": true}` |
| `click` | 点击元素 | `{"ref": "e43"}` |
| `fill` | 替换输入框内容 | `{"ref": "e43", "text": "民法典"}` |
| `type` | 追加输入（逐字） | `{"ref": "e43", "text": "民法典"}` |
| `press_key` | 按键 | `{"key": "enter", "ref": "e43"}` |
| `execute_js` | 执行 JS（函数体，需 return） | `{"code": "return document.title;"}` |
| `get_url` | 获取当前 URL | `{}` |
| `get_title` | 获取页面标题 | `{}` |
| `get_content` | 获取页面结构化文本 | `{}` |
| `go_back` | 浏览器后退 | `{}` |
| `screenshot` | 截图（base64 PNG） | `{}` |

完整工具列表见 `prowl_mcp_tools.md`（28 个工具）。

## 注意事项

- **execute_js** 的代码会被 Prowl 包成函数体，必须用 `return` 返回值，不能用 IIFE `(() => {})()`
- **snapshot 的 ref 在页面导航后失效**，需重新 snapshot 获取新 ref
- **翻页/点击后需等待**，目标网站渲染速度不同，通过轮询 snapshot 判断页面就绪比固定 sleep 更稳
- **文书网需要登录**，请先在 Agent Browser 中手动登录后再运行脚本
- **所有脚本共用同一个 Prowl 实例**，不要同时运行多个脚本

## License

MIT
