# google_search_agent.py
"""
用 Prowl snapshot 解析 Google 搜索结果，返回 [{title, ref}]
依赖: pip install fastmcp
用法: python google_search_agent.py "关键词" [条数]
"""
import asyncio, json, re, sys, urllib.parse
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
    return unwrap(await c.call_tool("snapshot", {"interactive_only": False}))


def tree_of(s):
    return s.get("tree", "") if isinstance(s, dict) else ""


# Google 结果特征: link "标题" 内嵌 heading level=3
RESULT_PATTERN = re.compile(
    r'- link "([^"]+)" \[ref=(e\d+)\](?:[^\n]*\n(?:\s+- (?!link|heading)[^\n]*\n)*?)\s+- heading "[^"]*" \[ref=e\d+\] \[level=3\]'
)

BLACKLIST = {
    "Sign in", "登录", "Images", "图片", "Videos", "News", "Maps",
    "地图", "Shopping", "More", "Settings", "Tools", "About",
    "Privacy", "Terms", "Help",
}


def extract_results(tree: str, limit: int):
    items = []
    seen = set()
    for m in RESULT_PATTERN.finditer(tree):
        title = m.group(1).strip()
        ref = m.group(2)
        if title in BLACKLIST or title in seen or len(title) < 4:
            continue
        seen.add(title)
        items.append({"title": title, "ref": ref})
        if len(items) >= limit:
            break
    return items


async def google_search(c, query: str, limit: int = 10):
    q = urllib.parse.quote(query)
    url = f"https://www.google.com/search?q={q}&hl=en&num={max(limit, 10)}"
    print(f"→ navigate {url}")
    await c.call_tool("navigate", {"url": url})
    await asyncio.sleep(5)

    s = await snap(c)
    tree = tree_of(s)
    results = extract_results(tree, limit)

    if not results:
        print("\n✗ snapshot 没解析出结果，前 80 行：\n")
        print("\n".join(tree.splitlines()[:80]))

    return results, tree


async def main():
    if len(sys.argv) < 2:
        print('用法: python google_search_agent.py "关键词" [条数]')
        return
    query = sys.argv[1]
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 10

    async with Client(PROWL) as c:
        results, tree = await google_search(c, query, limit)

        if not results:
            return

        print(f"\n✓ 共 {len(results)} 条:\n")
        for i, r in enumerate(results, 1):
            print(f"[{i}] {r['title']}")
            print(f"    ref: {r['ref']}  ← 用 click 进入\n")

        with open("google_results.json", "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        print("→ google_results.json")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n用户中断")
