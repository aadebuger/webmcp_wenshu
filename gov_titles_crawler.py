# gov_titles_crawler.py
"""
政府规章库：当前列表页 → 逐页抓标题 → 存 JSON
依赖: pip install fastmcp
用法:
  1. 在 Agent Browser 手动打开列表页
  2. python gov_titles_crawler.py [输出文件] [最大页数]
     例: python gov_titles_crawler.py sichuan.json 30
"""
import asyncio, json, re, sys, time
from pathlib import Path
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


async def get_url(c):
    return unwrap(await c.call_tool("get_url", {})).get("url", "")


LINK_PATTERN = re.compile(r'- link "([^"]+)" \[ref=(e\d+)\]')

BLACKLIST = {
    "全国人大", "全国政协", "国家监察委员会", "最高人民法院",
    "最高人民检察院", "国务院部门网站", "地方政府网站",
    "驻港澳机构网站", "驻外机构", "电脑版", "客户端", "小程序",
    "微博", "微信", "邮箱", "注册", "登录", "网站纠错",
}


def extract_titles_from_tree(tree: str):
    items = []
    for m in LINK_PATTERN.finditer(tree):
        title = m.group(1).strip()
        ref = m.group(2)
        if len(title) < 6:
            continue
        if re.fullmatch(r'[A-Za-z\s]+', title):
            continue
        if title in BLACKLIST:
            continue
        items.append({"title": title, "ref": ref})
    return items


NEXT_PATTERN = re.compile(r'button "下一页" \[ref=(e\d+)\]')


async def click_next_page(c):
    s = await snap(c)
    tree = tree_of(s)
    m = NEXT_PATTERN.search(tree)
    if not m:
        print("  ✗ 没找到「下一页」按钮")
        return False
    ref = m.group(1)
    print(f"  → click 下一页 ref={ref}")
    r = unwrap(await c.call_tool("click", {"ref": ref}))
    return r.get("success", False) if isinstance(r, dict) else False


async def main():
    out_path = Path(sys.argv[1] if len(sys.argv) > 1 else "titles.json")
    max_pages = int(sys.argv[2]) if len(sys.argv) > 2 else 100

    async with Client(PROWL) as c:
        url = await get_url(c)
        print(f"→ 当前页面: {url}")
        print(f"→ 输出文件: {out_path}")
        print(f"→ 最大页数: {max_pages}\n")

        all_items = []
        seen = set()

        for page in range(1, max_pages + 1):
            print(f"========== 第 {page} 页 ==========")
            await asyncio.sleep(2)

            s = await snap(c)
            tree = tree_of(s)
            items = extract_titles_from_tree(tree)

            if not items:
                print(f"  ✗ 本页无标题，停止")
                break

            new_count = 0
            for it in items:
                if it["title"] in seen:
                    continue
                seen.add(it["title"])
                all_items.append({"title": it["title"], "page": page})
                new_count += 1

            print(f"  ✓ 抓到 {len(items)} 条 (新增 {new_count})")
            for it in items[:5]:
                print(f"    · {it['title']}")
            if len(items) > 5:
                print(f"    … 还有 {len(items) - 5} 条")

            if new_count == 0 and page > 1:
                print(f"  ! 全部重复，可能翻页未生效，停止")
                break

            out_path.write_text(
                json.dumps(all_items, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

            if page >= max_pages:
                print(f"  达到最大页数 {max_pages}")
                break

            print("  → 翻下一页")
            ok = await click_next_page(c)
            if not ok:
                print(f"  ✗ 翻页失败，停止")
                break
            await asyncio.sleep(3)

        print(f"\n✓ 总计 {len(all_items)} 条 → {out_path.absolute()}")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n用户中断")
