# get_page_text.py
"""
用 Prowl MCP 获取当前页面（或指定 URL）的全部文字
依赖: pip install fastmcp
用法:
  python get_page_text.py                           # 抓当前页面
  python get_page_text.py https://xxx.gov.cn/...    # 先导航再抓
  python get_page_text.py https://xxx.gov.cn/... output.txt  # 存文件
"""
import asyncio, json, sys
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


async def main():
    url = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].startswith("http") else None
    out_file = None
    for arg in sys.argv[1:]:
        if not arg.startswith("http"):
            out_file = arg
            break

    async with Client(PROWL) as c:
        if url:
            print(f"→ navigate {url}")
            await c.call_tool("navigate", {"url": url})
            await asyncio.sleep(5)

        # execute_js 拿 innerText
        print("→ execute_js: document.body.innerText")
        r = await c.call_tool("execute_js", {"code": "return document.body.innerText;"})
        raw = unwrap(r)
        content_text = ""
        if isinstance(raw, dict):
            content_text = str(raw.get("result", "")).strip()
        elif isinstance(raw, str):
            content_text = raw.strip()

        # 兜底 get_content
        if not content_text:
            print("→ execute_js 为空，试 get_content")
            r2 = await c.call_tool("get_content", {})
            raw2 = unwrap(r2)
            if isinstance(raw2, list):
                content_text = "\n".join(
                    x.get("text", "") if isinstance(x, dict) else str(x)
                    for x in raw2
                ).strip()
            elif isinstance(raw2, dict):
                items = raw2.get("content", raw2.get("text", ""))
                if isinstance(items, list):
                    content_text = "\n".join(
                        x.get("text", "") if isinstance(x, dict) else str(x)
                        for x in items
                    ).strip()
                else:
                    content_text = str(items).strip()

        if not content_text:
            print("✗ 没拿到文字")
            return

        title_r = unwrap(await c.call_tool("get_title", {}))
        title = title_r.get("title", "") if isinstance(title_r, dict) else str(title_r)
        url_r = unwrap(await c.call_tool("get_url", {}))
        cur_url = url_r.get("url", "") if isinstance(url_r, dict) else str(url_r)

        print(f"\n标题: {title}")
        print(f"URL:  {cur_url}")
        print(f"字数: {len(content_text)}\n")
        print("--- 前 500 字 ---")
        print(content_text[:500])
        if len(content_text) > 500:
            print(f"... 还有 {len(content_text) - 500} 字")

        fp = Path(out_file) if out_file else Path("page_text.txt")
        fp.write_text(
            f"{title}\n{'=' * 40}\n\n来源: {cur_url}\n\n{content_text}\n",
            encoding="utf-8",
        )
        print(f"\n✓ 保存到: {fp.absolute()}")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n用户中断")
