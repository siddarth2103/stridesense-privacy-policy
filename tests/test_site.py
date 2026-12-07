"""Buildless regression checks; run with python3 -m unittest discover -s tests."""
from html.parser import HTMLParser
from pathlib import Path
import subprocess
import unittest
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
BASELINE = "2f6d3c3945ad04d9efd4ea4282f23c0a2487902b"


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.ids, self.links, self.blocks, self.stack = [], [], [], []
        self.scripts = 0
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag == "a":
            self.links.append(attrs.get("href", ""))
        if tag == "script":
            self.scripts += 1
        if tag in {"h1", "h2", "h3", "p", "li"}:
            self.stack.append([tag, []])

    def handle_data(self, text):
        for _, parts in self.stack:
            parts.append(text)

    def handle_endtag(self, tag):
        if self.stack and self.stack[-1][0] == tag:
            kind, parts = self.stack.pop()
            self.blocks.append((kind, " ".join("".join(parts).split())))


class SiteTests(unittest.TestCase):
    def test_original_content_and_links_preserved(self):
        for name in ("index.html", "delete-account.html"):
            with self.subTest(page=name):
                original = subprocess.check_output(
                    ["git", "show", f"{BASELINE}:{name}"], cwd=ROOT, text=True)
                # Explicitly approved contact correction; all other prose stays intact.
                old = Page(original.replace("siddarth.syal@gmail.com", "stridesense.support@gmail.com"))
                new = Page((ROOT / name).read_text())
                remaining = iter(new.blocks)
                for block in old.blocks:
                    self.assertTrue(any(candidate == block for candidate in remaining), block)
                self.assertTrue(set(old.ids) <= set(new.ids))
                self.assertTrue(set(old.links) <= set(new.links))

    def test_local_links_and_unique_anchors(self):
        for name in ("index.html", "delete-account.html"):
            page = Page((ROOT / name).read_text())
            self.assertEqual(len(page.ids), len(set(page.ids)))
            self.assertEqual(page.scripts, 0)
            for href in page.links:
                url = urlsplit(href)
                if url.scheme or url.netloc:
                    continue
                target = ROOT / (url.path or name)
                if target.is_dir():
                    target /= "index.html"
                self.assertTrue(target.is_file(), href)
                if url.fragment:
                    self.assertIn(unquote(url.fragment), Page(target.read_text()).ids)

    def test_local_styles_and_accessibility_hooks(self):
        for name in ("index.html", "delete-account.html"):
            html = (ROOT / name).read_text()
            self.assertIn('lang="en"', html)
            self.assertIn('class="skip-link"', html)
            self.assertIn('href="assets/site.css"', html)
            self.assertIn('aria-current="page"', html)
        css = (ROOT / "assets/site.css").read_text()
        self.assertIn(":focus-visible", css)
        self.assertIn("prefers-reduced-motion", css)
        self.assertNotIn("@import", css)

    def test_support_contact(self):
        for name in ("index.html", "delete-account.html"):
            html = (ROOT / name).read_text()
            self.assertNotIn("siddarth.syal@gmail.com", html)
            self.assertIn("mailto:stridesense.support@gmail.com", html)


if __name__ == "__main__":
    unittest.main()
