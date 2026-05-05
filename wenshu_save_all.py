# wenshu_save_all.py
"""
裁判文书网：当前列表页 → 逐条点进去 → 调 get_page_text.py 抓正文 → 存 txt → 返回
依赖: pip install fastmcp
前置: get_page_text.py 在同一目录
用法: 先在 Agent Browser 打开文书列表页，然后
  python wenshu_save_all.py [输出目录]
"""
import asyncio, json, re, sys, subprocess
from pathlib import Path
from fastmcp import Client

PROWL = "http://127.0.0.1:9315/mcp"
INTERVAL = 10
TEMP_TXT = Path("page_text.txt")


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


def safe_name(s: str) -> str:
    return re.sub(r'[\\/:*?"<>|\n\r]', "", s).strip()[:100]


CASE_PATTERN = re.compile(
    r'- heading "([^"]+)" \[ref=e\d+\] \[level=4\]\s*\n'
    r'\s*- link "[^"]+" \[ref=(e\d+)\]'
)


def extract_cases(tree: str):
    cases = []
    seen = set()
    for m in CASE_PATTERN.finditer(tree):
        title = m.group(1).strip()
        ref = m.group(2)
        if title.startswith("[") or title in seen:
            continue
        seen.add(title)
        cases.append({"title": title, "ref": ref})
    return cases


def run_get_page_text():
    """调用 get_page_text.py 抓当前页面文字"""
    if TEMP_TXT.exists():
        TEMP_TXT.unlink()
    result = subprocess.run(
        ["uv", "run", "python", "get_page_text.py"],
        capture_output=True, text=True, timeout=120,
    )
    if result.stdout:
        lines = result.stdout.strip().splitlines()
        for line in lines[-3:]:
            print(f"    {line}")
    if result.returncode != 0:
        print(f"  ✗ get_page_text 失败: {result.stderr[-200:]}")
        return ""
    if TEMP_TXT.exists():
        return TEMP_TXT.read_text(encoding="utf-8")
    return ""


async def main():
    out_dir = Path(sys.argv[1] if len(sys.argv) > 1 else "wenshu_docs")
    out_dir.mkdir(parents=True, exist_ok=True)

    async with Client(PROWL) as c:
        print("→ snapshot 列表页")
        s = await snap(c)
        tree = tree_of(s)
        cases = extract_cases(tree)

        if not cases:
            print("✗ 没找到文书条目")
            print("\n".join(tree.splitlines()[:40]))
            return

        print(f"✓ 找到 {len(cases)} 篇文书:\n")
        for i, cs in enumerate(cases, 1):
            print(f"  [{i}] {cs['title']}")

        for i, cs in enumerate(cases, 1):
            title = cs["title"]
            ref = cs["ref"]
            fp = out_dir / f"{safe_name(title)}.txt"

            if fp.exists():
                print(f"\n[{i}/{len(cases)}] 跳过（已存在）: {title}")
                continue

            print(f"\n[{i}/{len(cases)}] → click {ref}: {title}")
            await c.call_tool("click", {"ref": ref})
            await asyncio.sleep(INTERVAL)

            print(f"  → 调用 get_page_text.py")
            text = run_get_page_text()

            if text and len(text) > 100:
                fp.write_text(text, encoding="utf-8")
                print(f"  ✓ {len(text)} 字 → {fp.name}")
            else:
                print(f"  ✗ 正文太短或为空 ({len(text)}字)")

            print(f"  → go_back")
            await c.call_tool("go_back", {})
            await asyncio.sleep(INTERVAL)

            s2 = await snap(c)
            tree2 = tree_of(s2)
            cases_new = extract_cases(tree2)
            for j in range(i, len(cases)):
                old_title = cases[j]["title"]
                match = next((c2 for c2 in cases_new if c2["title"] == old_title), None)
                if match:
                    cases[j]["ref"] = match["ref"]

        if TEMP_TXT.exists():
            TEMP_TXT.unlink()

        print(f"\n✓ 全部完成，共 {len(cases)} 篇 → {out_dir.absolute()}")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n用户中断")
