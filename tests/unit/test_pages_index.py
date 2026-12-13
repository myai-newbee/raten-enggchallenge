import unittest
from pathlib import Path

DOCS = Path(__file__).resolve().parents[2] / "docs"


class PagesIndexTests(unittest.TestCase):
    def test_index_page_exists(self):
        self.assertTrue((DOCS / "index.html").is_file())

    def test_index_redirects_to_framework_page(self):
        text = (DOCS / "index.html").read_text(encoding="utf-8")
        self.assertIn('url=framework.html', text)
        self.assertIn('href="framework.html"', text)

    def test_framework_page_exists_for_redirect_target(self):
        self.assertTrue((DOCS / "framework.html").is_file())


if __name__ == "__main__":
    unittest.main()
