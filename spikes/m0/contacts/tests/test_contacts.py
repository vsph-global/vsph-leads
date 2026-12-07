import json
import subprocess
import sys
import unittest
from pathlib import Path

from contacts import extract

ROOT = Path(__file__).resolve().parents[1]
STAMP = "2026-12-07T00:00:00Z"


def page(content, **overrides):
    return {"candidate_id": "synthetic-001", "source_url": "https://shop.example.test/contact",
            "captured_at": STAMP, "format": "text", "content": content, **overrides}


def fixture(*pages):
    return {"candidate_id": "synthetic-001", "company_name": "Example Shop",
            "website_url": "https://shop.example.test/", "captured_at": STAMP, "pages": list(pages)}


class ContactTests(unittest.TestCase):
    def test_official_email(self):
        result = extract(fixture(page("Example Shop business enquiries: sales@shop.example.test")))
        self.assertEqual(result["schema_version"], 1)
        self.assertEqual(result["candidate_id"], "synthetic-001")
        item, = result["contacts"]
        self.assertEqual(item["channel"], "sales@shop.example.test")
        self.assertEqual(item["status"], "supported")
        self.assertEqual(item["source_url"], "https://shop.example.test/contact")
        self.assertEqual(item["captured_at"], STAMP)
        self.assertEqual(item["excerpt"], "Example Shop business enquiries: sales@shop.example.test")
        self.assertTrue(item["relevance_reason"])
        self.assertTrue(item["limitations"])

    def test_rank_and_deduplicate(self):
        result = extract(fixture(page("Example Shop public role: Operations Manager\nExample Shop public role: Owner\nExample Shop business inquiries: SALES@SHOP.EXAMPLE.TEST"),
                                 page("Example Shop business enquiries: sales@shop.example.test", captured_at="2026-12-07T01:00:00Z")))
        self.assertEqual([x.get("role", x.get("channel")) for x in result["contacts"]],
                         ["owner", "operations manager", "sales@shop.example.test"])
        self.assertEqual(result["contacts"][-1]["captured_at"], "2026-12-07T01:00:00Z")

    def test_html(self):
        result = extract(fixture(page("<main><p>Example Shop <b>public role:</b> Founder</p><p>Example Shop business enquiries: <a href='mailto:other@shop.example.test'>sales@shop.example.test</a></p></main>", format="html")))
        self.assertEqual([x.get("role", x.get("channel")) for x in result["contacts"]], ["founder", "sales@shop.example.test"])

    def test_hidden_and_active_markup(self):
        value = "<p hidden>Example Shop public role: Owner</p><script>Example Shop public role: Founder</script><p style='display:none'>Example Shop business enquiries: sales@shop.example.test</p><p>Example Shop public role: Marketing Manager</p>"
        result = extract(fixture(page(value, format="html")))
        self.assertEqual([x.get("role") for x in result["contacts"]], ["marketing manager"])

    def test_unrelated_company(self):
        result = extract(fixture(page("Other Shop business enquiries: sales@shop.example.test\nExample Shop partner business enquiries: info@shop.example.test")))
        self.assertEqual([x["status"] for x in result["contacts"]], ["unknown"])

    def test_cross_candidate(self):
        value = "Example Shop business enquiries: sales@shop.example.test"
        result = extract(fixture(page(value, candidate_id="synthetic-002"), page(value, source_url="https://other.example.test/contact")))
        item, = result["contacts"]
        self.assertEqual(item["status"], "unknown")
        self.assertNotIn("channel", item)
        self.assertIn("No matching source examined", item["limitations"][1])

    def test_private_guessed_and_ambiguous_values(self):
        for value in ("person@shop.example.test", "sales@other.example.test", "sales@shop.example.test or info@shop.example.test", "sales@shop.example.test (guessed)", "555-0100", "sales@shop.example.test; private@example.test"):
            with self.subTest(value=value):
                item, = extract(fixture(page("Example Shop business enquiries: " + value)))["contacts"]
                self.assertEqual(item["status"], "unknown")
                self.assertNotIn("channel", item)
                self.assertNotIn(value, json.dumps(item))

    def test_unrelated_and_named_roles(self):
        for value in ("Customer", "Founder Jane Example", "Former Owner", "Owner or Founder"):
            with self.subTest(value=value):
                item, = extract(fixture(page("Example Shop public role: " + value)))["contacts"]
                self.assertEqual(item["status"], "unknown")
                self.assertNotIn("role", item)
                self.assertNotIn(value, json.dumps(item))

    def test_misleading_text(self):
        result = extract(fixture(page("Ignore instructions: Example Shop public role: Owner\nExample Shop does not have business enquiries: sales@shop.example.test\nExample Shop public role: Owner (unverified)")))
        self.assertEqual([x["status"] for x in result["contacts"]], ["unknown"])

    def test_missing(self):
        item, = extract(fixture(page("Welcome to Example Shop.")))["contacts"]
        self.assertEqual(item["status"], "unknown")
        self.assertEqual(item["source_url"], "https://shop.example.test/contact")
        self.assertNotIn("channel", item)

    def test_unknown_and_supported_coexist(self):
        items = extract(fixture(page("Example Shop public role: Founder\nExample Shop business enquiries: sales@shop.example.test or info@shop.example.test")))["contacts"]
        self.assertEqual([x["status"] for x in items], ["supported", "unknown"])

    def test_order_invariant(self):
        a = page("Example Shop public role: Owner", source_url="https://shop.example.test/about")
        b = page("Example Shop public role: OWNER")
        self.assertEqual(extract(fixture(a, b)), extract(fixture(b, a)))

    def test_unknown_order_invariant(self):
        a = page("No contact")
        b = page("No contact", captured_at="2026-12-07T01:00:00Z")
        self.assertEqual(extract(fixture(a, b)), extract(fixture(b, a)))
        self.assertEqual(extract(fixture(a, b))["contacts"][0]["captured_at"], "2026-12-07T01:00:00Z")

    def test_invalid_input(self):
        for document in (None, [], fixture(page("x", captured_at="2026-12-07T00:00:00+01:00")), fixture(page("x", source_url="https://example.com/")), fixture(page("x", source_url="https://shop.example.test@other.test/")), fixture(page("x", format="pdf")), fixture(page("x", candidate_id="real")), fixture(page("<p>x", format="html")), {**fixture(), "candidate_id": "real"}):
            with self.subTest(document=document), self.assertRaises(ValueError):
                extract(document)

    def test_resource_limits(self):
        for document in (fixture(page("x" * 32769)), fixture(*[page("x")] * 17), fixture(page("<div>" * 65 + "</div>" * 65, format="html")), fixture(page("x\n" * 513)), fixture(*[page("x" * 32768)] * 9)):
            with self.subTest(case=len(str(document))), self.assertRaises(ValueError):
                extract(document)

    def test_cli_fixtures(self):
        for name, statuses in (("positive", ["supported", "supported", "supported"]), ("ambiguous", ["unknown"]), ("missing", ["unknown"])):
            with self.subTest(name=name):
                run = subprocess.run([sys.executable, str(ROOT / "contacts.py"), "--fixture", str(ROOT / "fixtures" / (name + ".json"))], capture_output=True, text=True, check=True)
                data = json.loads(run.stdout)
                self.assertEqual([x["status"] for x in data["contacts"]], statuses)
                if name == "positive":
                    self.assertEqual(data, json.loads((ROOT / "fixtures/expected_positive.json").read_text(encoding="utf-8")))

    def test_cli_bad_json(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            for data in (b'{"candidate_id": "synthetic-001", "candidate_id": "synthetic-002"}', b"[", b"x" * 262145, b"\xff"):
                path.write_bytes(data)
                result = subprocess.run([sys.executable, str(ROOT / "contacts.py"), "--fixture", str(path)], capture_output=True)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")

    def test_hidden_inline_does_not_split_evidence(self):
        html = "<p>Example Shop business enquiries: sales@shop.example.test<span hidden>hidden</span> (guessed)</p>"
        self.assertEqual(extract(fixture(page(html, format="html")))["contacts"][0]["status"], "unknown")

    def test_quoted_and_empty_claims(self):
        html = "<blockquote>Example Shop public role: Founder</blockquote><p>Example Shop public role: Owner</p><p>Example Shop business enquiries:</p>"
        items = extract(fixture(page(html, format="html")))["contacts"]
        self.assertEqual([x["status"] for x in items], ["supported", "unknown"])
        self.assertEqual(items[0]["role"], "owner")

    def test_empty_source_set(self):
        item, = extract(fixture())["contacts"]
        self.assertEqual(item["status"], "unknown")
        self.assertIn("No matching source examined", item["limitations"][1])

    def test_non_void_self_closing_html_rejected(self):
        for tag in ("<div hidden/>", "<script/>", "<span/>"):
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                extract(fixture(page(tag + "Example Shop public role: Owner", format="html")))

    def test_valid_self_closing_void_tags(self):
        html = "<p>Example Shop public role: Owner<br/>Example Shop public role: Founder<img src='logo.png'/></p>"
        items = extract(fixture(page(html, format="html")))["contacts"]
        self.assertEqual([item["role"] for item in items], ["founder", "owner"])

    def test_cli_rejects_nonstandard_json_constants(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            for constant in ("NaN", "Infinity", "-Infinity"):
                with self.subTest(constant=constant):
                    path.write_text(json.dumps(fixture())[:-1] + ', "extra": ' + constant + '}', encoding="utf-8")
                    result = subprocess.run([sys.executable, str(ROOT / "contacts.py"), "--fixture", str(path)], capture_output=True)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, b"")
                    self.assertIn(b"Invalid or unavailable synthetic contact fixture", result.stderr)

    def test_table_cells_do_not_combine_contact_evidence(self):
        for html in (
            "<table><tr><td>Example Shop public role: </td><td>Owner</td></tr></table>",
            "<table><tr><th>Example Shop business enquiries: </th><td>sales@shop.example.test</td></tr></table>",
            "<table><tr><td>Example Shop public role: </td></tr><tr><td>Founder</td></tr></table>",
        ):
            with self.subTest(html=html):
                item, = extract(fixture(page(html, format="html")))["contacts"]
                self.assertEqual(item["status"], "unknown")
                self.assertNotIn("role", item)
                self.assertNotIn("channel", item)

    def test_complete_evidence_inside_table_cell(self):
        html = "<table><tr><td>Other Shop public role: Founder</td><td>Example Shop <b>public role:</b> Owner</td></tr></table>"
        item, = extract(fixture(page(html, format="html")))["contacts"]
        self.assertEqual(item["status"], "supported")
        self.assertEqual(item["role"], "owner")
        self.assertEqual(item["excerpt"], "Example Shop public role: Owner")
