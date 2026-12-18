# -*- coding: utf-8 -*-
"""Markdown → HTML 변환 테스트 — 보고서에 쓰는 표·제목·굵게가 바뀌고, 로그 속 꺾쇠가 태그로 해석되지 않는지."""
import unittest

from tools.md2pdf import to_html


class Md2PdfTest(unittest.TestCase):
    def test_table_converted(self):
        html = to_html("| 시각 | 단계 |\n|---|---|\n| 03:00 | 침투 |\n")
        self.assertIn("<table>", html)
        self.assertIn("<th>시각</th>", html)
        self.assertIn("<td>침투</td>", html)

    def test_heading_and_bold(self):
        html = to_html("# 제목\n\n본문 **굵게** 끝\n")
        self.assertIn("<h1>제목</h1>", html)
        self.assertIn("<strong>굵게</strong>", html)

    def test_html_escaped(self):
        html = to_html("메일 <script>alert(1)</script> 와 `<msg@x.test>`\n")
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>", html)
        self.assertIn("<code>&lt;msg@x.test&gt;</code>", html)

    def test_page_css(self):
        html = to_html("본문\n")
        self.assertIn("@page", html)
        self.assertIn("A4", html)


if __name__ == "__main__":
    unittest.main()
