"""Share button (card + lesson) and the free-text hypothesis note per stock (gap 4, SiT 15 Dec 2569)."""
import re
import unittest

import app

WEB = app.WEB_ROOT


def block(source, start, end="\n}\n"):
    i = source.index(start)
    return source[i:source.index(end, i)]


class ShareButtonTest(unittest.TestCase):
    def setUp(self):
        self.app = (WEB / "app.js").read_text(encoding="utf-8")

    def test_card_and_lesson_pages_have_a_share_button(self):
        self.assertIn("shareButton(`#/card/${companyId}`", block(self.app, "async function cardPage"))
        self.assertIn("shareButton(`#/learn/${id}`", block(self.app, "async function lessonPage"))

    def test_uses_web_share_then_falls_back_to_copying_the_link(self):
        share = block(self.app, "function shareButton")
        self.assertIn("navigator.share", share)
        self.assertIn("navigator.clipboard.writeText", share)
        self.assertIn("AbortError", share)  # closing the share sheet is not an error
        self.assertIn("copyFallback(url)", share)

    def test_link_is_only_the_page_address(self):
        # opens straight on that page, no login, and nothing about the reader in the URL
        link = block(self.app, "function shareLink")
        self.assertIn("location.origin", link)
        for private in ("session()", "hkt-", "localStorage", "readProfile", "?"):
            self.assertNotIn(private, link)

    def test_shared_card_link_skips_the_first_visit_screens(self):
        # the intro and the two Welcome questions only run on the home page, so a shared card opens directly
        self.assertIn("introNeeded()", block(self.app, "function home()"))
        self.assertNotIn("introNeeded", block(self.app, "async function cardPage"))
        self.assertNotIn("welcomeNeeded", block(self.app, "async function lessonPage"))


class HypothesisNoteTest(unittest.TestCase):
    def setUp(self):
        self.app = (WEB / "app.js").read_text(encoding="utf-8")
        self.guide = (WEB / "ui" / "guide.js").read_text(encoding="utf-8")

    def test_notes_stay_in_this_browser(self):
        notes = self.app[self.app.index("const NOTES_KEY"):self.app.index("function noteBox")]
        notes += block(self.app, "function noteBox")
        self.assertIn('"hkt-notes"', self.app)
        self.assertIn("localStorage.setItem(NOTES_KEY", notes)
        for sent in ("fetch(", "track(", "postJSON", "getJSON"):
            self.assertNotIn(sent, notes)

    def test_note_is_free_text_per_company_and_capped(self):
        self.assertRegex(self.app, r"const NOTE_MAX = \d+;")
        self.assertIn("COMPANY_LIST.some(c => c.id === id)", block(self.app, "function readNotes"))
        self.assertIn('el("textarea"', block(self.app, "function noteBox"))

    def test_note_editable_on_card_workspace_and_evolution(self):
        self.assertIn("noteBox(companyId)", block(self.app, "async function cardPage"))
        self.assertIn("noteBox(id", block(self.app, "async function workspacePage"))
        evo = block(self.app, "async function evolutionPage")
        self.assertIn("ทบทวนสิ่งที่คุณจดไว้", block(self.app, "function noteReview"))
        self.assertIn('noteReview("cpall")', evo)

    def test_delete_all_also_clears_notes(self):
        ws = block(self.app, "async function workspacePage")
        wipe = ws[ws.index("ลบข้อมูลทั้งหมดในเครื่องนี้") - 600:ws.index("ลบข้อมูลทั้งหมดในเครื่องนี้")]
        self.assertIn("NOTES_KEY", wipe)

    def test_no_new_numbers_in_the_new_copy(self):
        # the project rule: these features add no figures of their own
        for start in ("function shareButton", "function copyFallback", "function noteBox", "function noteReview"):
            body = block(self.app, start)
            text = " ".join(re.findall(r'"([^"]*[฀-๿][^"]*)"', body) + re.findall(r"`([^`]*[฀-๿][^`]*)`", body))
            self.assertIsNone(re.search(r"\d", text.replace("${", "")), (start, text))

    def test_tours_and_guide_cover_the_new_features(self):
        tours = self.guide[self.guide.index("const TOURS"):self.guide.index("function tourKeyFor")]
        for sel in (".share-btn", ".hypo"):
            self.assertIn(sel, tours)
        features = self.guide[self.guide.index("const GUIDE_FEATURES"):self.guide.index("const GUIDE_SIGNS")]
        self.assertIn('["share", ', features)
        self.assertIn('["note", ', features)


if __name__ == "__main__":
    unittest.main()
