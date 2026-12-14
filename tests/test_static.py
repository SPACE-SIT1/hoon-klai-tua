import unittest

import app


class StaticFilesTest(unittest.TestCase):
    def test_serves_vendor_font_and_ui(self):
        for path, kind in (("/vendor/preact.js", "text/javascript"), ("/fonts/NotoSansThai-thai.woff2", "font/woff2"),
                           ("/ui/home.js", "text/javascript"), ("/ui/ui.css", "text/css")):
            body, content_type, _ = app.static_file(path)
            self.assertTrue(body)
            self.assertEqual(content_type, kind)

    def test_serves_discovery_hero(self):
        body, content_type, _ = app.static_file("/img/discover-brands.png")
        self.assertTrue(body.startswith(b"\x89PNG"))
        self.assertEqual(content_type, "image/png")

    def test_refuses_paths_outside_the_static_folders(self):
        for path in ("/vendor/../app.py", "/ui/../../app.py", "/vendor/%2e%2e/app.py", "/ui/", "/ui/missing.js",
                     "/fonts/x.exe", "/app.py", "/vendor//preact.js", "/ui/..\\app.py"):
            self.assertIsNone(app.static_file(path), path)

    def test_shell_has_both_menus(self):
        page = (app.WEB_ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('class="topnav"', page)
        self.assertIn('class="bottomnav"', page)
        self.assertIn("/ui/ui.css", page)


class BrandsApiTest(unittest.TestCase):
    def test_brands_lists_every_company_with_a_logo_and_a_cited_figure(self):
        import app
        from pathlib import Path
        status, body = app.brands({"QUERY_STRING": ""})
        self.assertEqual(status, 200)
        self.assertEqual({c["companyId"] for c in body}, {"cpall", "advanc", "bjc", "osp", "mint"})
        web = Path(app.__file__).resolve().parent / "poc" / "web"
        for company in body:
            self.assertTrue((web / "img" / "brands" / f"{company['companyId']}.png").is_file(), company["companyId"])
            self.assertTrue(company["brands"])
            self.assertIn("page", company["figure"])
