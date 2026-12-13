"""Find a supported company from a ticker, company name or brand."""
import json
import re
import unicodedata
from pathlib import Path

COMPANIES_FILE = Path(__file__).resolve().parent / "data" / "companies.json"
MAX_QUERY = 100


def _key(text):
    return re.sub(r"[\s\-_.]+", "", unicodedata.normalize("NFC", text).lower())


def find(query):
    if not isinstance(query, str) or not query.strip() or len(query) > MAX_QUERY:
        return None
    wanted = _key(query)
    for company in json.loads(COMPANIES_FILE.read_text(encoding="utf-8")):
        found = {key: company[key] for key in ("companyId", "ticker", "name")}
        if wanted in {_key(name) for name in company["names"]}:
            return {**found, "matchedBrand": None, "operator": None}
        for brand, aliases in company["brands"].items():
            if wanted in {_key(alias) for alias in aliases}:
                # Makro and Lotus's are run by CPAXT, a separately listed subsidiary.
                operator = next((op for op in company.get("operators", {}).values()
                                 if brand in op["brands"]), None)
                return {**found, "matchedBrand": brand, "operator": operator}
    return None


def directory():
    """Every supported company with its names, brands (and their aliases) and separately listed operators."""
    out = []
    for company in json.loads(COMPANIES_FILE.read_text(encoding="utf-8")):
        out.append({
            "companyId": company["companyId"], "ticker": company["ticker"], "name": company["name"],
            "names": company["names"], "brands": company["brands"],
            "operators": [{"ticker": op["ticker"], "name": op["name"], "brands": op["brands"]}
                          for op in company.get("operators", {}).values()],
        })
    return out
