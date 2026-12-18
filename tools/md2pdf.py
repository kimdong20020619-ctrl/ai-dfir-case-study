# -*- coding: utf-8 -*-
"""Markdown → PDF (보고서 제작 보조 도구, 면접 설명 범위 아님). 새 라이브러리 없이 Edge/Chrome 헤드리스 인쇄를 쓴다.
사용: python -m tools.md2pdf report/report.md  →  report/report.pdf"""
import html
import os
import re
import subprocess
import sys
from pathlib import Path

CSS = """@page { size: A4; margin: 18mm 16mm; }
body { font-family: "Malgun Gothic", sans-serif; font-size: 10.5pt; line-height: 1.55; }
h1 { font-size: 18pt; border-bottom: 2px solid #333; } h2 { font-size: 14pt; margin-top: 1.4em; } h3 { font-size: 12pt; }
table { border-collapse: collapse; width: 100%; margin: .6em 0; font-size: 9.5pt; }
th, td { border: 1px solid #999; padding: 3px 6px; vertical-align: top; } th { background: #eee; }
code { font-family: Consolas, monospace; font-size: 9pt; background: #f3f3f3; }
pre { background: #f3f3f3; padding: 6px; white-space: pre-wrap; }
blockquote { border-left: 3px solid #999; margin: .5em 0; padding-left: 8px; color: #444; }"""
BROWSERS = (Path("Microsoft") / "Edge" / "Application" / "msedge.exe",
            Path("Google") / "Chrome" / "Application" / "chrome.exe")


def _inline(text: str) -> str:
    """먼저 HTML을 이스케이프해 로그 속 <...>가 태그가 되지 않게 한 뒤 `코드`·**굵게**를 바꾼다."""
    parts = re.split(r"(`[^`]+`)", text)
    out = []
    for p in parts:
        if p.startswith("`") and p.endswith("`") and len(p) > 1:
            out.append(f"<code>{html.escape(p[1:-1])}</code>")
        else:
            out.append(re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html.escape(p)))
    return "".join(out)


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def to_html(md_text: str) -> str:
    """보고서에 쓰는 문법만 지원한다: 제목, 문단, 목록, 인용, 표, 코드 블록."""
    lines = md_text.splitlines()
    body: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            body.append("<pre>" + html.escape("\n".join(lines[i + 1:j])) + "</pre>")
            i = j + 1
        elif m := re.match(r"^(#{1,4}) (.*)$", line):
            n = len(m.group(1))
            body.append(f"<h{n}>{_inline(m.group(2))}</h{n}>")
            i += 1
        elif line.startswith("|") and i + 1 < len(lines) and re.match(r"^\|?\s*:?-{3}", lines[i + 1]):
            rows = ["<table><tr>" + "".join(f"<th>{_inline(c)}</th>" for c in _cells(line)) + "</tr>"]
            i += 2
            while i < len(lines) and lines[i].startswith("|"):
                rows.append("<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in _cells(lines[i])) + "</tr>")
                i += 1
            body.append("".join(rows) + "</table>")
        elif re.match(r"^\s*([-*]|\d+\.) ", line):
            tag = "ol" if re.match(r"^\s*\d+\.", line) else "ul"
            items = []
            while i < len(lines) and re.match(r"^\s*([-*]|\d+\.) ", lines[i]):
                items.append("<li>" + _inline(re.sub(r"^\s*([-*]|\d+\.) ", "", lines[i])) + "</li>")
                i += 1
            body.append(f"<{tag}>{''.join(items)}</{tag}>")
        elif line.startswith(">"):
            quote = []
            while i < len(lines) and lines[i].startswith(">"):
                quote.append(_inline(lines[i].lstrip("> ")))
                i += 1
            body.append("<blockquote>" + "<br>".join(quote) + "</blockquote>")
        elif not line.strip():
            i += 1
        else:
            para = []
            while i < len(lines) and lines[i].strip() and not re.match(r"^(#|\||>|```|\s*([-*]|\d+\.) )", lines[i]):
                para.append(_inline(lines[i]))
                i += 1
            body.append("<p>" + "<br>".join(para) + "</p>")
    return ('<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><style>' + CSS +
            "</style></head><body>" + "\n".join(body) + "</body></html>")


def find_browser() -> Path | None:
    """Program Files 아래 Edge → Chrome 순서로 찾는다."""
    for env in ("ProgramFiles(x86)", "ProgramFiles"):
        base = os.environ.get(env)
        for rel in BROWSERS:
            if base and (Path(base) / rel).is_file():
                return Path(base) / rel
    return None


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("사용: python -m tools.md2pdf <파일.md>")
        return 2
    src = Path(argv[0]).resolve()
    out_html, out_pdf = src.with_suffix(".html"), src.with_suffix(".pdf")
    out_html.write_text(to_html(src.read_text(encoding="utf-8")), encoding="utf-8")
    browser = find_browser()
    if browser is None:
        print(f"Edge·Chrome을 찾지 못했습니다. HTML만 만들었습니다: {out_html}")
        return 4
    subprocess.run([str(browser), "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={out_pdf}", out_html.as_uri()], check=True, capture_output=True, timeout=120)
    print(f"PDF: {out_pdf}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
