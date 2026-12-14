"""Answers to narrowly scoped questions whose figures need their original labels."""

import re
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class SourceAnswer:
    pattern: str
    headline: str
    detail: str
    evidence: tuple


MINT = r"(?:mint|ไมเนอร์(?:อินเตอร์เนชั่นแนล)?)"
FULL_YEAR = r"(?:ปี?(?:2568|2025))"
REVENUE_PERIOD = rf"(?:{FULL_YEAR}|ปีที่แล้ว)?"
MINT_REPORTED_REVENUE = (
    "mint-onereport-2568-p143-highlight3", "รายได้ตามที่รายงาน", "167,241 ล้านบาท",
)
MINT_REVENUE_HEADLINE = "MINT ปี 2568 มีรายได้รวมตามที่รายงาน 167,241 ล้านบาท"

ANSWERS = {
    "mint": (
        SourceAnswer(
            rf"(?:{MINT}(?:มี)?รายได้(?:รวม)?ตามที่รายงาน|รายได้(?:รวม)?ตามที่รายงาน(?:ของ)?(?:{MINT})?)"
            rf"{REVENUE_PERIOD}(?:เท่า(?:ไร|ไหร่)|กี่ล้านบาท)",
            MINT_REVENUE_HEADLINE,
            "ตัวเลขนี้อยู่ในตารางผลการดำเนินงานส่วนตามที่รายงานของ One Report",
            (MINT_REPORTED_REVENUE,),
        ),
        SourceAnswer(
            rf"(?:{MINT}(?:มี)?รายได้รวม|รายได้รวม(?:ของ)?(?:{MINT})?)"
            rf"{REVENUE_PERIOD}(?:เท่า(?:ไร|ไหร่)|กี่ล้านบาท)",
            MINT_REVENUE_HEADLINE,
            "ตารางโครงสร้างรายได้ในเอกสารฉบับเดียวกันแสดงยอดรวม 165,804.71 ล้านบาท "
            "ซึ่งเป็นคนละฐานกับรายได้รวมตามที่รายงานในตารางผลการดำเนินงาน",
            (MINT_REPORTED_REVENUE, ("mint-onereport-2568-p68-3", "รวมรายได้", "165,804.71")),
        ),
        SourceAnswer(
            rf"(?:{MINT}(?:มี)?กำไร(?:สุทธิ)?|กำไร(?:สุทธิ)?(?:ของ)?(?:{MINT})?)"
            rf"{REVENUE_PERIOD}(?:เท่า(?:ไร|ไหร่)|กี่ล้านบาท)",
            "MINT ปี 2568 มีกำไรสุทธิตามที่รายงาน 9,009 ล้านบาท",
            "กำไรสุทธิจากการดำเนินงาน 9,700 ล้านบาท เป็นฐานที่ไม่รวมรายการที่เกิดขึ้นเพียงครั้งเดียว",
            (
                ("mint-onereport-2568-p143-3", "กำไรสุทธิรวม 9,009", "ไม่นับรวมรายการที่เกิดขึ้นเพียงครั้งเดียว"),
                ("mint-onereport-2568-p24-highlight1", "กำไรสุทธิหลัก", "9,700 ล้านบาท"),
            ),
        ),
    ),
    "bjc": (
        SourceAnswer(
            r"(?:bigc|บิ๊กซี)?(?:มี)?(?:กี่สาขา|สาขากี่(?:แห่ง|สาขา)|จำนวนสาขาเท่า(?:ไร|ไหร่))"
            r"(?:ในไทย|ในประเทศไทย)?(?:ณวันที่?31ธันวาคม2568)?",
            "Big C มีร้านค้าขนาดใหญ่ 206 สาขาในไทย ณ วันที่ 31 ธันวาคม 2568",
            "ในจำนวนนี้ บิ๊กซี ซูเปอร์เซ็นเตอร์มี 140 สาขา เอ็กซ์ตร้า 13 สาขา มาร์เก็ต 36 สาขา "
            "และฟู้ดเพลส 17 สาขา ส่วนบิ๊กซี มินิเป็นร้านขนาดเล็ก มี 1,490 สาขาในไทย",
            (
                ("bjc-onereport-2568-p16-highlight1", "206 สาขาในประเทศไทย", "140 สาขาทั่วประเทศไทย"),
                ("bjc-onereport-2568-p17-highlight3", "13 สาขา", "36 สาขา", "17 สาขา", "1,490 สาขา"),
            ),
        ),
    ),
    "cpall": (
        SourceAnswer(
            r"(?:อัตรา)?ค่าใช้จ่าย(?:ในการ)?ขายและบริหาร(?:ต่อยอดขาย(?:\(sg&a/sales\))?)?"
            r"(?:ของ)?(?:cpall|ซีพีออลล์)?(?:ใน)?(?:ไตรมาส1ปี(?:2569|2026)|1q/?26)"
            r"ลดลง(?:เพราะอะไร|ทำไม|จากอะไร)",
            "สัดส่วนค่าใช้จ่ายขายและบริหารต่อยอดขายของ CPALL ในไตรมาส 1 ปี 2569 อยู่ที่ 19.8%",
            "บทวิเคราะห์ Trinity ระบุว่าสัดส่วนลดลง 82 bps จากไตรมาสก่อน เพราะควบคุมค่าใช้จ่ายอย่างระมัดระวัง "
            "และยืดอายุการตัดค่าเสื่อมของระบบ IT และซอฟต์แวร์ ตัวเลขนี้วัดค่าใช้จ่ายเทียบกับยอดขาย",
            (("trinity-cpall-2026-05-14-p1-5", "SG&A ต่อยอดขาย", "19.8%", "82 bps", "ยืดอายุการตัดค่าเสื่อม"),),
        ),
    ),
}


def match(question, company):
    text = "".join(unicodedata.normalize("NFC", question).lower().split()).rstrip("?？")
    return next((answer for answer in ANSWERS.get(company, ()) if re.fullmatch(answer.pattern, text)), None)


def cited_records(answer, rows, company):
    """Require the exact passages and facts to be present in the active knowledge base."""
    newer_report = f"{company}-onereport-"
    if company in ("mint", "bjc") and any(
        re.fullmatch(rf"{newer_report}\d{{4}}", row.get("docId", "")) and row["docId"] > f"{newer_report}2568"
        for row in rows
    ):
        return []
    by_id = {row["id"]: row for row in rows}
    cited = []
    for cid, *phrases in answer.evidence:
        row = by_id.get(cid)
        if not row or row.get("companyId") != company or not all(phrase in row["text"] for phrase in phrases):
            return []
        cited.append(row)
    return cited
