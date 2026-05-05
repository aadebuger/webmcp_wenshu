# wenshu_titles.py
"""
裁判文书网：逐页抓标题 → 存 JSON
依赖: pip install fastmcp
用法: 先在 Agent Browser 打开文书列表页，然后
  python wenshu_titles.py [输出文件] [最大页数]
  例: python wenshu_titles.py titles.json 10
"""
import asyncio, json, re, sys
from pathlib import Path
from fastmcp import Client

PROWL = "http://127.0.0.1:9315/mcp"
INTERVAL = 10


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


# heading level=4 + 内嵌 link = 文书标题
CASE_PATTERN = re.compile(
    r'- heading "([^"]+)" \[ref=e\d+\] \[level=4\]\s*\n'
    r'\s*- link "[^"]+" \[ref=(e\d+)\]'
)

NEXT_PATTERN = re.compile(r'link "下一页" \[ref=(e\d+)\]')


def extract_titles(tree: str):
    titles = []
    seen = set()
    for m in CASE_PATTERN.finditer(tree):
        title = m.group(1).strip()
        ref = m.group(2)
        if title.startswith("[") or title in seen:
            continue
        seen.add(title)
        titles.append({"title": title, "ref": ref})
    return titles


async def main():
    out_path = Path(sys.argv[1] if len(sys.argv) > 1 else "wenshu_titles.json")
    max_pages = int(sys.argv[2]) if len(sys.argv) > 2 else 100

    async with Client(PROWL) as c:
        print(f"→ 输出: {out_path}")
        print(f"→ 最大页数: {max_pages}\n")

        all_titles = []
        seen = set()

        for page in range(1, max_pages + 1):
            print(f"========== 第 {page} 页 ==========")
            await asyncio.sleep(3)

            s = await snap(c)
            tree = tree_of(s)
            titles = extract_titles(tree)

            if not titles:
                print("  ✗ 本页无标题，停止")
                break

            new_count = 0
            for t in titles:
                if t["title"] in seen:
                    continue
                seen.add(t["title"])
                all_titles.append({"title": t["title"], "page": page})
                new_count += 1

            print(f"  ✓ {len(titles)} 条 (新增 {new_count})")
            for t in titles:
                print(f"    · {t['title']}")

            if new_count == 0 and page > 1:
                print("  ! 全部重复，停止")
                break

            # 增量保存
            out_path.write_text(
                json.dumps(all_titles, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

            if page >= max_pages:
                print(f"  达到最大页数 {max_pages}")
                break

            # 翻页
            m = NEXT_PATTERN.search(tree)
            if not m:
                print("  ✗ 没找到「下一页」，停止")
                break

            print(f"  → click 下一页 {m.group(1)}")
            await c.call_tool("click", {"ref": m.group(1)})
            await asyncio.sleep(INTERVAL)

        print(f"\n✓ 总计 {len(all_titles)} 条 → {out_path.absolute()}")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n用户中断")
