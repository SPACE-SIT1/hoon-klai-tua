"""Parent-company overview: revenue share per business, quoted from One Report 1.2.1 (SiT feedback 14 Dec 2569).

Every number and every brand example must be found on the cited pages, so the box can never show an invented figure.
"""
import json
import re
import unittest

import app
from poc import qa


def flat(text):
    return " ".join(str(text).split())


class RevenueMixDataTest(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(qa.REVENUE_MIX_FILE.read_text(encoding="utf-8"))

    def test_covers_all_five_companies_and_stays_draft_until_checked(self):
        self.assertEqual(set(self.data["companies"]), {"cpall", "advanc", "bjc", "osp", "mint"})
        self.assertEqual(self.data["status"], "draft")

    def test_every_number_and_label_is_on_the_cited_pages(self):
        for company, row in self.data["companies"].items():
            records = {r["id"]: r for r in qa.load_records(company)}
            missing = [cid for cid in row["citationIds"] if cid not in records]
            self.assertFalse(missing, company)
            text = flat(" ".join(records[cid]["text"] for cid in row["citationIds"]))
            self.assertIn(row["total"]["reportValue"], text, company)
            for part in row["parts"]:
                self.assertIn(flat(part["reportLabel"]), text, (company, part["label"]))
                self.assertIn(part["reportValue"], text, (company, part["label"]))
                self.assertIn(part["pctText"], text, (company, part["label"]))

    def test_brand_examples_appear_in_the_company_report(self):
        for company, row in self.data["companies"].items():
            text = flat(" ".join(r["text"] for r in qa.load_records(company))).lower()
            for part in row["parts"]:
                for brand in part["examples"]:
                    self.assertIn(brand.lower(), text, (company, brand))

    def test_parts_add_up_to_the_total(self):
        for company, row in self.data["companies"].items():
            num = lambda s: float(s.replace(",", ""))
            parts = sum(num(p["reportValue"]) for p in row["parts"])
            self.assertAlmostEqual(parts, num(row["total"]["reportValue"]) + (1942 if company == "bjc" else 0), delta=1, msg=company)


class RevenueMixApiTest(unittest.TestCase):
    def test_bjc_starts_with_retail_and_is_not_only_big_c(self):
        mix = qa.revenue_mix("bjc")
        self.assertEqual(mix["page"], 12)
        self.assertEqual(mix["printedPage"], 10)
        self.assertTrue(mix["url"].startswith("http"))
        self.assertEqual(len(mix["parts"]), 4)
        self.assertEqual(mix["parts"][0]["examples"], ["Big C"])
        self.assertEqual(mix["totalMillion"], 154020)
        self.assertIn("101.26%", mix["pctNote"])

    def test_amounts_are_shown_in_million_baht_and_shares_as_numbers(self):
        mix = qa.revenue_mix("mint")
        food = mix["parts"][1]
        self.assertEqual((food["amountMillion"], food["pct"]), (30813, 18.58))
        osp = qa.revenue_mix("osp")
        self.assertEqual(osp["totalMillion"], 26101)
        self.assertEqual(osp["parts"][0]["pct"], 82.08)
        self.assertEqual(qa.revenue_mix("cpall")["parts"][0]["amountMillion"], 520706)

    def test_unknown_company_has_none(self):
        self.assertIsNone(qa.revenue_mix("nope"))

    def test_card_api_carries_the_mix(self):
        status, body = app.get_card({"QUERY_STRING": "company=bjc"})
        self.assertEqual(status, 200)
        self.assertEqual(body["revenue_mix"]["parts"][0]["label"], "ห้างค้าปลีก")
        self.assertEqual(body["revenue_mix"]["status"], "draft")



class SummaryAgreesWithTheMixTest(unittest.TestCase):
    def test_summary_shares_are_the_ones_in_the_box(self):
        # QA 14 Dec: MINT's first line said hotels 66.56% while the box below it said 78.29%
        import json, re
        from pathlib import Path
        plain = json.loads((Path(__file__).resolve().parent.parent / "poc" / "data" / "card_plain.json").read_text(encoding="utf-8"))
        for company, body in plain["companies"].items():
            mix = qa.revenue_mix(company)
            if not mix:
                continue
            shown = {p["pctText"].rstrip("%") for p in mix["parts"]}
            for pct in re.findall(r"(\d+\.\d+)%", body["summary"]["biz"]):
                self.assertIn(pct, shown, company)


class PageUsesTheMixTest(unittest.TestCase):
    def test_company_page_shows_the_mix_and_answers_show_the_headline(self):
        from pathlib import Path
        js = (Path(__file__).resolve().parent.parent / "poc" / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("revenueMix(c.revenue_mix", js)
        self.assertIn('class: "ans-key"', js)


if __name__ == "__main__":
    unittest.main()
