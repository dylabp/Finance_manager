"""Unit tests for pure-stdlib Excel `.xlsx` budget importer (backend/budget_xlsx.py)."""

from __future__ import annotations

import io
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

_TMP = tempfile.TemporaryDirectory(prefix="ll_xlsx_test_")
os.environ.setdefault("LIFELEDGER_DATA_DIR", _TMP.name)

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend import db as _db
from backend.budget_xlsx import commit_xlsx_import, preview_xlsx_import


def _build_synthetic_xlsx() -> bytes:
    """Create a minimal valid .xlsx matching Budget - Copy.xlsx with filled categories & tracking rows."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(
            "xl/workbook.xml",
            """<?xml version="1.0" encoding="UTF-8"?>
            <workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
                      xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
              <sheets>
                <sheet name="Settings" sheetId="1" r:id="rId1"/>
                <sheet name="Budget Planning" sheetId="2" r:id="rId2"/>
                <sheet name="Budget Tracking" sheetId="3" r:id="rId3"/>
              </sheets>
            </workbook>""",
        )
        z.writestr(
            "xl/_rels/workbook.xml.rels",
            """<?xml version="1.0" encoding="UTF-8"?>
            <Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
              <Relationship Id="rId1" Target="worksheets/sheet1.xml"/>
              <Relationship Id="rId2" Target="worksheets/sheet2.xml"/>
              <Relationship Id="rId3" Target="worksheets/sheet3.xml"/>
            </Relationships>""",
        )
        z.writestr(
            "xl/sharedStrings.xml",
            """<?xml version="1.0" encoding="UTF-8"?>
            <sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
              <si><t>Starting Year:</t></si>
              <si><t>Shift Late Income:</t></si>
              <si><t>Active</t></si>
              <si><t>Starting on day x in month:</t></si>
              <si><t>Savings Rate as % of Income:</t></si>
              <si><t>% Allocated to Savings</t></si>
              <si><t>Income</t></si>
              <si><t>Main Job</t></si>
              <si><t>Enter Income Category...</t></si>
              <si><t>Total</t></si>
              <si><t>Expenses</t></si>
              <si><t>Groceries</t></si>
              <si><t>Savings</t></si>
              <si><t>Emergency Fund</t></si>
              <si><t>Date</t></si>
              <si><t>Type</t></si>
              <si><t>Category</t></si>
              <si><t>Amount</t></si>
              <si><t>Details</t></si>
              <si><t>Corner Store</t></si>
            </sst>""",
        )
        # Settings
        z.writestr(
            "xl/worksheets/sheet1.xml",
            """<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>
              <row r="8"><c r="D8" t="s"><v>0</v></c><c r="E8"><v>2027</v></c></row>
              <row r="16"><c r="D16" t="s"><v>1</v></c><c r="E16" t="s"><v>2</v></c></row>
              <row r="18"><c r="D18" t="s"><v>3</v></c><c r="E18"><v>22</v></c></row>
              <row r="22"><c r="D22" t="s"><v>4</v></c><c r="E22" t="s"><v>5</v></c></row>
            </sheetData></worksheet>""",
        )
        # Budget Planning (46388 = 2027-01-01, 46419 = 2027-02-01)
        z.writestr(
            "xl/worksheets/sheet2.xml",
            """<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>
              <row r="9"><c r="C9" t="s"><v>6</v></c><c r="E9"><v>46388</v></c><c r="F9"><v>46419</v></c></row>
              <row r="10"><c r="C10" t="s"><v>7</v></c><c r="E10"><v>3200</v></c><c r="F10"><v>3400</v></c></row>
              <row r="11"><c r="C11" t="s"><v>8</v></c></row>
              <row r="12"><c r="C12" t="s"><v>9</v></c></row>
              <row r="23"><c r="C23" t="s"><v>10</v></c><c r="E23"><v>46388</v></c><c r="F23"><v>46419</v></c></row>
              <row r="24"><c r="C24" t="s"><v>11</v></c><c r="E24"><v>450</v></c><c r="F24"><v>450</v></c></row>
              <row r="25"><c r="C25" t="s"><v>9</v></c></row>
              <row r="39"><c r="C39" t="s"><v>12</v></c><c r="E39"><v>46388</v></c><c r="F39"><v>46419</v></c></row>
              <row r="40"><c r="C40" t="s"><v>13</v></c><c r="E40"><v>500</v></c><c r="F40"><v>500</v></c></row>
              <row r="41"><c r="C41" t="s"><v>9</v></c></row>
            </sheetData></worksheet>""",
        )
        # Budget Tracking
        z.writestr(
            "xl/worksheets/sheet3.xml",
            """<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>
              <row r="11">
                <c r="C11" t="s"><v>14</v></c>
                <c r="D11" t="s"><v>15</v></c>
                <c r="E11" t="s"><v>16</v></c>
                <c r="F11" t="s"><v>17</v></c>
                <c r="G11" t="s"><v>18</v></c>
              </row>
              <row r="12">
                <c r="C12"><v>46390</v></c>
                <c r="D12" t="s"><v>10</v></c>
                <c r="E12" t="s"><v>11</v></c>
                <c r="F12"><v>62.50</v></c>
                <c r="G12" t="s"><v>19</v></c>
              </row>
            </sheetData></worksheet>""",
        )
    return buf.getvalue()


class BudgetXlsxTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        _db.init_db(seed_demo_if_new=False)

    def setUp(self) -> None:
        self.conn = _db.get_conn()
        self._snaps = {t: [dict(r) for r in self.conn.execute(f"SELECT * FROM {t}").fetchall()] for t in ("budget_lines", "transactions")}

    def tearDown(self) -> None:
        for t in ("budget_lines", "transactions"):
            self.conn.execute(f"DELETE FROM {t}")
            rows = self._snaps[t]
            if rows:
                cols = list(rows[0].keys())
                q = f"INSERT INTO {t} ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})"
                for r in rows:
                    self.conn.execute(q, [r[c] for c in cols])
        self.conn.commit()
        self.conn.close()

    def test_preview_and_commit_synthetic_template(self) -> None:
        raw = _build_synthetic_xlsx()
        prev = preview_xlsx_import(self.conn, raw, "sample.xlsx")
        self.assertEqual(prev["format"], "budget_template_v1")
        self.assertEqual(prev["settings"]["budget_starting_year"], "2027")
        self.assertEqual(prev["settings"]["budget_shift_late_income"], "true")
        self.assertEqual(prev["settings"]["budget_shift_late_income_day"], "22")
        self.assertEqual(prev["settings"]["budget_savings_rate_mode"], "allocated")
        self.assertEqual(len(prev["lines"]), 3)
        self.assertEqual(prev["transaction_count"], 1)

        res = commit_xlsx_import(self.conn, {
            "apply_settings": True,
            "import_transactions": True,
            "settings": prev["settings"],
            "lines": prev["lines"],
            "transactions": prev["transactions"],
        })
        self.assertEqual(res["lines_created"], 3)
        self.assertEqual(res["transactions_imported"], 1)
        # Re-importing same transaction is deduped via import_hash
        res2 = commit_xlsx_import(self.conn, {
            "apply_settings": False,
            "import_transactions": True,
            "lines": prev["lines"],
            "transactions": prev["transactions"],
        })
        self.assertEqual(res2["lines_updated"], 3)
        self.assertEqual(res2["transactions_imported"], 0)

    def test_preview_real_blank_template_if_present(self) -> None:
        real_path = ROOT.parent.parent / "Budget.-.Copy.xlsx"
        if not real_path.is_file():
            self.skipTest("Budget.-.Copy.xlsx not present in workspace root")
        prev = preview_xlsx_import(self.conn, real_path.read_bytes(), real_path.name)
        self.assertEqual(prev["format"], "budget_template_v1")
        self.assertEqual(prev["settings"]["budget_starting_year"], "2025")
        self.assertEqual(prev["settings"]["budget_shift_late_income"], "true")
        self.assertEqual(prev["settings"]["budget_shift_late_income_day"], "21")
        self.assertEqual(prev["lines"], [])
        self.assertTrue(any("blank template" in w.lower() for w in prev["warnings"]))


if __name__ == "__main__":
    unittest.main()
