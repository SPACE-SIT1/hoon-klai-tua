"""First-time guide (SiT 15 Dec 2569): intro, tour of the main buttons, first-visit page tips, #/guide page."""
import re
import unittest

import app

WEB = app.WEB_ROOT


class FirstTimeGuideTest(unittest.TestCase):
    def setUp(self):
        self.shell = (WEB / "index.html").read_text(encoding="utf-8")
        self.guide = (WEB / "ui" / "guide.js").read_text(encoding="utf-8")
        self.app = (WEB / "app.js").read_text(encoding="utf-8")

    def test_served_and_loaded_before_app(self):
        for path in ("/ui/guide.js", "/ui/guide.css"):
            self.assertIsNotNone(app.static_file(path), path)
        self.assertLess(self.shell.index("/ui/guide.js"), self.shell.index("/app.js"))
        self.assertIn("/ui/guide.css", self.shell)

    def test_help_button_and_menu_reach_the_guide(self):
        self.assertIn('class="help-btn" href="#/guide"', self.shell)
        self.assertIn('href="#/ask" data-nav="#/ask">ถาม AI</a>', self.shell)  # desktop menu had no Ask AI
        self.assertIn("guide: () =>", self.app)

    def test_intro_runs_before_the_welcome_questions(self):
        home = self.app[self.app.index("function home()"):]
        self.assertLess(home.index("introNeeded()"), home.index("welcomeNeeded()"))
        self.assertIn("startTour()", home[:home.index("\n}\n")])

    def test_every_tour_target_exists_in_the_page(self):
        sources = self.shell + (WEB / "ui" / "home.js").read_text(encoding="utf-8")
        block = self.guide[self.guide.index("const TOUR_STEPS"):self.guide.index("function visibleTarget")]
        for line in [l for l in block.splitlines() if "at: [" in l]:
            group = line.split("at: [", 1)[1].split("], t:", 1)[0]
            selectors = re.findall(r'"([^"]+)"', group)
            found = False
            for sel in selectors:
                last = sel.split()[-1]
                token = last.split("[")[0].lstrip(".#") or last
                attr = re.search(r"\[data-nav='([^']+)'\]", sel)
                if attr:
                    found = found or f'data-nav="{attr.group(1)}"' in sources
                else:
                    found = found or token in sources
            self.assertTrue(found, group)

    def test_page_tips_cover_the_main_pages(self):
        for key in ("card", "ask", "practice", "learn", "workspace"):
            self.assertRegex(self.guide, rf"\n  {key}: {{ t: ")

    def test_every_feature_has_how_to_steps_and_tips_link_to_them(self):
        block = self.guide[self.guide.index("const GUIDE_FEATURES"):self.guide.index("const GUIDE_SIGNS")]
        ids = re.findall(r'\n    \["([a-z]+)", "', block)
        self.assertGreaterEqual(len(ids), 14)
        self.assertEqual(block.count("\n    [\""), len(ids))
        for key in ("card", "ask", "practice", "learn", "workspace"):
            self.assertIn(key, ids)  # page tips open #/guide/<key>
        self.assertIn("guidePage(parts[1])", self.app)

    def test_guide_keeps_the_no_advice_rule_and_stays_local(self):
        self.assertIn("ไม่บอกว่าคุณควรซื้อตัวไหน", self.guide)
        self.assertNotIn("fetch(", self.guide)  # what was seen stays in this browser (only anonymous track events)


if __name__ == "__main__":
    unittest.main()
