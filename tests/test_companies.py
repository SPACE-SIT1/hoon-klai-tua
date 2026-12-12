import unittest

from poc import companies


class FindCompanyTest(unittest.TestCase):
    def test_aliases_find_cpall(self):
        for query in ("CPALL", " cpall ", "ซีพี ออลล์", "CP ALL", "7-Eleven", "7-11", "เซเว่น",
                      "แม็คโคร", "Makro", "lotus's", "โลตัส"):
            with self.subTest(query=query):
                found = companies.find(query)
                self.assertEqual(found["companyId"], "cpall")
                self.assertEqual(found["ticker"], "CPALL")

    def test_brand_is_reported(self):
        self.assertEqual(companies.find("เซเว่น")["matchedBrand"], "7-Eleven")
        self.assertIsNone(companies.find("CPALL")["matchedBrand"])

    def test_unknown_or_bad_queries_return_none(self):
        for query in ("PTT", "", "   ", "a" * 200, None, 123):
            with self.subTest(query=query):
                self.assertIsNone(companies.find(query))


if __name__ == "__main__":
    unittest.main()
