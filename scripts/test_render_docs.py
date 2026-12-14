import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_docs import render, page


class RenderDocsTests(unittest.TestCase):
    def test_structures(self):
        h = render("# T\n\npara **b** `c<d>` [x](a.html)\n\n- one\n- two\n\n1. a\n2. b\n\n| A | B |\n|---|---|\n| 1 | 2 |\n")
        for part in ("<h1", "<strong>b</strong>", "<code>c&lt;d&gt;</code>", '<a href="a.html">x</a>', "<ul>", "<ol>", "<table>", "<td>2</td>"):
            self.assertIn(part, h)

    def test_html_is_escaped_and_unsafe_links_neutralised(self):
        h = render("<script>alert(1)</script> [bad](javascript:alert(1))")
        self.assertNotIn("<script>", h)
        self.assertNotIn("javascript:", h)

    def test_code_fence_is_literal(self):
        self.assertIn("**not bold**", render("```\n**not bold**\n```"))

    def test_page_has_back_link_and_title(self):
        h = page("# Hello\n\ntext", "../")
        self.assertIn("<title>Hello", h)
        self.assertIn('href="../"', h)

    def test_top_level_docs_link_back_to_the_site_root_not_to_themselves(self):
        h = page("# Licence\n\ntext", "")
        self.assertNotIn('href=""', h)
        self.assertEqual(h.count('href="./"'), 2)
        self.assertIn('href="css/style.css"', h)

    def test_unsafe_or_odd_hrefs_are_neutralised(self):
        for bad in ("javascript:alert(1)", "./x:y", "data:text/html,hi", "//evil.example/x"):
            with self.subTest(url=bad):
                self.assertIn('href="#"', render(f"[t]({bad})"))
        for ok in ("a.html", "../methodology/x.html#sec", "https://example.org/p", "#top"):
            with self.subTest(url=ok):
                self.assertNotIn('href="#">', render(f"[t]({ok})").replace('href="#top">', ""))

    def test_every_real_doc_renders(self):
        root = Path(__file__).resolve().parents[1]
        for md in [*root.glob("methodology/*.md"), root / "README.md", root / "DATA_LICENSE.md"]:
            self.assertIn("<h1", page(md.read_text(encoding="utf-8"), ""), md.name)


if __name__ == "__main__":
    unittest.main()
