# npc_click_download.py
"""
国家法律法规数据库：搜索 → 勾第一条 → 批量下载
依赖: pip install fastmcp
用法: python npc_click_download.py [关键词]
"""
import asyncio, json, re, sys, time
from fastmcp import Client

PROWL = "http://127.0.0.1:9315/mcp"


def unwrap(r):
    if isinstance(r, (str, dict, list)):
        if isinstance(r, list) and len(r) > 0:
            first = r[0]
            if hasattr(first, "text"):
                try:
                    return json.loads(first.text)
                except (json.JSONDecodeError, TypeError):
                    return first.text
            return r
        return r
    if hasattr(r, "content") and r.content:
        text = r.content[0].text
        try:
            return json.loads(text)
        except (json.JSONDecodeError, TypeError):
            return text
    return {}


async def snap(c):
    return unwrap(await c.call_tool("snapshot", {"interactive_only": True}))


def tree_of(s):
    return s.get("tree", "") if isinstance(s, dict) else ""


def show(s):
    if isinstance(s, dict) and "tree" in s:
        print(f"[{s.get('title')}] {s.get('refs_count')} refs")
        print(s["tree"])
    else:
        print(s)


async def wait_for(c, predicate, timeout=180, interval=2, label="条件"):
    start = time.time()
    s = None
    while time.time() - start < timeout:
        s = await snap(c)
        tree = tree_of(s)
        if predicate(tree):
            elapsed = int(time.time() - start)
            print(f"  ✓ {label}就绪 ({elapsed}s)")
            return s
        elapsed = int(time.time() - start)
        print(f"  ⏳ 等{label}… {elapsed}s/{timeout}s", end="\r", flush=True)
        await asyncio.sleep(interval)
    print()
    print(f"  ✗ {label}超时 ({timeout}s)")
    return s


async def main():
    query = sys.argv[1] if len(sys.argv) > 1 else "民法典"

    async with Client(PROWL) as c:
        # 1. 首页
        print("→ 打开首页")
        await c.call_tool("navigate", {"url": "https://flk.npc.gov.cn/index.html"})
        await asyncio.sleep(10)

        # 2. 聚焦 + type 搜索词
        print("→ 聚焦搜索框 e43")
        await c.call_tool("click", {"ref": "e43"})
        await asyncio.sleep(1)

        print(f"→ type {query}")
        await c.call_tool("type", {"ref": "e43", "text": query})
        await asyncio.sleep(5)

        # 3. 回车
        print("→ 回车触发搜索")
        await c.call_tool("press_key", {"key": "enter", "ref": "e43"})

        # 4. 轮询等结果页（最多 180s）
        s = await wait_for(
            c,
            lambda t: "批量下载文件" in t or 'group "checkbox-group"' in t,
            timeout=180,
            interval=2,
            label="结果页",
        )
        if not s:
            return
        tree = tree_of(s)
        print("\n--- 结果页 snapshot ---")
        show(s)

        # 5. 解析第一个 checkbox + 批量下载按钮
        m1 = re.search(
            r'group "checkbox-group".*?\n\s*-\s*checkbox \[ref=(e\d+)\]', tree, re.S
        )
        m2 = re.search(r'button "批量下载文件" \[ref=(e\d+)\]', tree)
        first_cb = m1.group(1) if m1 else None
        dl_btn = m2.group(1) if m2 else None
        print(f"\n第一条 checkbox: {first_cb}")
        print(f"批量下载按钮:   {dl_btn}")
        if not first_cb or not dl_btn:
            print("✗ 解析失败，停止")
            return

        # 6. 勾选第一条
        print(f"\n→ 勾选 {first_cb}")
        print(f"  {unwrap(await c.call_tool('click', {'ref': first_cb}))}")
        await asyncio.sleep(2)

        # 确认勾上了
        s2 = await snap(c)
        tree2 = tree_of(s2)
        checked = re.search(
            rf'checkbox \[ref={first_cb}\] \[checked=(\w+)\]', tree2
        )
        if checked:
            print(f"  勾选状态: {checked.group(1)}")

        # 7. 点批量下载
        print(f"\n→ 点击批量下载 {dl_btn}")
        print(f"  {unwrap(await c.call_tool('click', {'ref': dl_btn}))}")

        # 8. 等下载反应
        print("\n→ 等下载响应…")
        await asyncio.sleep(10)
        print("\n--- 下载后 snapshot ---")
        show(await snap(c))

        print("\n✓ 流程结束。检查 ProwlDemoMac 的下载目录。")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n用户中断")
