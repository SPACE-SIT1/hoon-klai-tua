import unittest

import app


class StaticFilesTest(unittest.TestCase):
    def test_serves_vendor_font_and_ui(self):
        for path, kind in (("/vendor/preact.js", "text/javascript"), ("/fonts/NotoSansThai-thai.woff2", "font/woff2"),
                           ("/ui/home.js", "text/javascript"), ("/ui/ui.css", "text/css")):
            body, content_type, _ = app.static_file(path)
            self.assertTrue(body)
            self.assertEqual(content_type, kind)

    def test_refuses_paths_outside_the_static_folders(self):
        for path in ("/vendor/../app.py", "/ui/../../app.py", "/vendor/%2e%2e/app.py", "/ui/", "/ui/missing.js",
                     "/fonts/x.exe", "/app.py", "/vendor//preact.js", "/ui/..\\app.py"):
            self.assertIsNone(app.static_file(path), path)

    def test_shell_has_both_menus(self):
        page = (app.WEB_ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('class="topnav"', page)
        self.assertIn('class="bottomnav"', page)
        self.assertIn("/ui/ui.css", page)
