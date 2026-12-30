"""Plaid: re-linking never duplicates accounts, investment-only Items never get /transactions/sync, repair tool.

Covers the Robinhood bugs: (1) every re-link made new Plaid rows + new local accounts, links were lost and never
healed, (2) an Item linked for investments only was asked for /transactions/sync and failed with
"client does not have user consent to access the PRODUCT_TRANSACTIONS product".

Run:  cd finance_manager && python3 -m unittest discover -s tests -v
Throwaway data dir, fake Plaid (no network), stdlib only. Every name, id and number is made up.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_TMP = tempfile.TemporaryDirectory()
os.environ["LIFELEDGER_DATA_DIR"] = _TMP.name  # must be set before backend.db is imported
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend import db  # noqa: E402
from backend import plaid_rules as R  # noqa: E402
from backend import plaid_sync as PS  # noqa: E402
from backend.plaid_repair import run_repair  # noqa: E402

db.init_db(False)

FUTURE = "2099-01-01T00:00:00Z"  # a link stamped later than anything made while the tests run
PAST = "2000-01-01T00:00:00Z"
TX_CONSENT_MSG = "client does not have user consent to access the PRODUCT_TRANSACTIONS product. Request consent with additional_consented_products when creating a Link token, or in update mode for an existing Item."


class FakePlaid:
    """Scripted Plaid. `items` maps access_token -> item/account data; every call is recorded."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []
        self.items: dict[str, dict] = {}
        self.exchange: dict[str, tuple[str, str]] = {}  # public_token -> (access_token, item_id)
        self.tx_error_code = "ADDITIONAL_CONSENT_REQUIRED"

    def add_item(self, token: str, item_id: str, accounts: list[dict], products: list[str], available: list[str] | None = None,
                 tx: list[dict] | None = None, tx_next: list[dict] | None = None, inv_tx: list[dict] | None = None) -> None:
        """tx = what the first /transactions/sync (no cursor) returns, tx_next = what later syncs return."""
        self.items[token] = {"item_id": item_id, "accounts": accounts, "products": products, "available": available or [],
                             "tx": tx or [], "tx_next": tx_next or [], "inv_tx": inv_tx or []}

    def post(self, _client, path: str, payload: dict, access_token: str = "") -> dict:
        self.calls.append((path, access_token))
        if path == "/item/public_token/exchange":
            tok, iid = self.exchange[payload["public_token"]]
            return {"access_token": tok, "item_id": iid}
        it = self.items[access_token]
        item = {"item_id": it["item_id"], "products": it["products"], "billed_products": it["products"],
                "consented_products": it["products"], "available_products": it["available"], "institution_id": "ins_test"}
        if path in ("/accounts/get", "/accounts/balance/get"):
            return {"accounts": it["accounts"], "item": item}
        if path == "/transactions/sync":
            if "transactions" not in it["products"]:
                raise PS.PlaidError(TX_CONSENT_MSG, 400, self.tx_error_code)
            added = it["tx"] if not payload.get("cursor") else it["tx_next"]
            return {"added": added, "modified": [], "removed": [], "next_cursor": "c1", "has_more": False}
        if path == "/investments/holdings/get":
            return {
                "accounts": [{"account_id": a["account_id"], "balances": {"current": 100.0}} for a in it["accounts"]],
                "securities": [{"security_id": "s1", "ticker_symbol": "TEST", "name": "Test Fund", "type": "etf"}],
                "holdings": [{"account_id": it["accounts"][0]["account_id"], "security_id": "s1", "quantity": 2, "institution_price": 50.0, "institution_value": 100.0}],
                "item": item,
            }
        if path == "/investments/transactions/get":
            return {"investment_transactions": it["inv_tx"], "securities": [{"security_id": "s1", "ticker_symbol": "TEST", "name": "Test Fund", "type": "etf"}]}
        raise AssertionError(f"unexpected Plaid call {path}")

    def called(self, path: str) -> int:
        return sum(1 for p, _ in self.calls if p == path)


def acct(aid: str, name: str, mask: str, typ: str = "investment", sub: str = "brokerage") -> dict:
    return {"account_id": aid, "name": name, "mask": mask, "type": typ, "subtype": sub, "balances": {"current": 10.0}}


def wipe(conn) -> None:
    for t in ("transactions", "holdings", "ira_contributions", "balance_snapshots", "plaid_accounts", "plaid_enrollments", "accounts"):
        conn.execute(f"DELETE FROM {t}")
    conn.commit()


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.conn = db.get_conn()
        wipe(self.conn)
        self.fake = FakePlaid()
        patcher = mock.patch.object(PS.PlaidClient, "post", lambda client, path, payload, access_token="": self.fake.post(client, path, payload, access_token))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.conn.close)
        # Test modules share one throwaway DB: leave nothing behind (a leftover "Fee" row would feed the fee-alert tests).
        self.addCleanup(lambda: wipe(self.conn))

    def link(self, public: str, inst: str = "Test Brokerage", **kw) -> dict:
        return PS.exchange_and_create_enrollment(self.conn, public_token=public, institution_name=inst, **kw)

    def n(self, sql: str, *a) -> int:
        return int(self.conn.execute(sql, a).fetchone()[0])


class RulesTests(unittest.TestCase):
    def test_has_product(self):
        self.assertTrue(R.has_product("transactions"))  # nothing known yet: try once
        self.assertTrue(R.has_product("transactions", ["transactions"], []))
        self.assertFalse(R.has_product("transactions", ["investments"], ["investments"]))
        self.assertTrue(R.has_product("investments", ["investments"], []))
        self.assertFalse(R.has_product("transactions", ["transactions"], [], 0))  # Plaid already refused
        self.assertTrue(R.has_product("transactions", [], ["Transactions"]))  # consent alone is enough, case-insensitive

    def test_consent_error_is_not_a_broken_connection(self):
        self.assertTrue(R.is_product_unavailable("ADDITIONAL_CONSENT_REQUIRED"))
        self.assertTrue(R.is_product_unavailable("", TX_CONSENT_MSG))
        self.assertTrue(R.is_product_unavailable("PRODUCTS_NOT_SUPPORTED"))
        self.assertFalse(R.is_product_unavailable("ITEM_LOGIN_REQUIRED", "the login details changed"))

    def test_match_plaid_row(self):
        rows = [
            {"key": 1, "account_id": "old1", "persistent_account_id": "", "name": "Roth", "type": "investment", "subtype": "roth", "mask": "1111", "inst_name": "Test Brokerage", "inst_id": ""},
            {"key": 2, "account_id": "old2", "persistent_account_id": "", "name": "Taxable", "type": "investment", "subtype": "brokerage", "mask": "2222", "inst_name": "Test Brokerage", "inst_id": ""},
        ]
        roth = {"account_id": "new1", "name": "Roth", "type": "investment", "subtype": "roth", "mask": "1111"}
        self.assertEqual(R.match_plaid_row({**roth, "account_id": "old2"}, "Test Brokerage", "", rows), 2)  # same account_id wins
        self.assertEqual(R.match_plaid_row(roth, "test brokerage", "", rows), 1)  # rotated id, same bank/mask/type
        self.assertIsNone(R.match_plaid_row(roth, "Other Bank", "", rows))
        self.assertIsNone(R.match_plaid_row({**roth, "mask": "9999"}, "Test Brokerage", "", rows))
        self.assertEqual(R.match_plaid_row({**roth, "account_id": "x", "persistent_account_id": "P"}, "Elsewhere", "", [{**rows[0], "persistent_account_id": "P"}]), 1)

    def test_match_plaid_row_ambiguous_needs_name(self):
        twin = {"type": "credit", "subtype": "credit card", "mask": "3333", "inst_name": "Test CU", "inst_id": ""}
        rows = [{"key": 1, "account_id": "a", "persistent_account_id": "", "name": "Old Card", **twin}, {"key": 2, "account_id": "b", "persistent_account_id": "", "name": "Travel Card", **twin}]
        new = {"account_id": "z", "name": "Travel Card", "type": "credit", "subtype": "credit card", "mask": "3333"}
        self.assertEqual(R.match_plaid_row(new, "Test CU", "", rows), 2)
        self.assertIsNone(R.match_plaid_row({**new, "name": "Mystery Card"}, "Test CU", "", rows))

    def test_match_local_account(self):
        locs = [
            {"id": 10, "name": "Roth (••1111)", "institution": "Test Brokerage", "type": "roth_ira", "mask": "1111", "is_active": 1},
            {"id": 11, "name": "Roth copy", "institution": "Test Brokerage", "type": "roth_ira", "mask": "1111", "is_active": 1},
            {"id": 12, "name": "Taxable (••2222)", "institution": "Test Brokerage", "type": "brokerage", "mask": "2222", "is_active": 1},
        ]
        roth = {"name": "Roth", "type": "investment", "subtype": "roth", "mask": "1111"}
        self.assertEqual(R.match_local_account(roth, "Test Brokerage", locs), 10)  # two candidates, the name breaks the tie
        self.assertIsNone(R.match_local_account({**roth, "name": "Other"}, "Test Brokerage", locs))  # two candidates, no name match: don't guess
        self.assertEqual(R.match_local_account({"name": "Taxable", "type": "investment", "subtype": "brokerage", "mask": "2222"}, "Test Brokerage", locs), 12)
        self.assertIsNone(R.match_local_account({"name": "Taxable", "type": "investment", "subtype": "brokerage", "mask": "2222"}, "Test Brokerage", locs, taken=[12]))


class RelinkTests(Base):
    def setUp(self) -> None:
        super().setUp()
        self.fake.add_item("tokA", "itemA", [acct("a1", "Roth IRA", "1111", sub="roth"), acct("a2", "Individual", "2222")], ["investments"], ["investments", "transactions"])
        self.fake.exchange["pubA"] = ("tokA", "itemA")

    def first_link(self) -> dict:
        res = self.link("pubA")
        PS.create_missing_plaid_local_accounts(self.conn, res["id"])
        return res

    def test_first_link_creates_two_local_accounts(self):
        res = self.first_link()
        self.assertEqual(self.n("SELECT COUNT(*) FROM accounts"), 2)
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_accounts WHERE local_account_id IS NOT NULL"), 2)
        self.assertEqual(res["relinked"], 0)

    def test_relink_with_rotated_account_ids_updates_instead_of_duplicating(self):
        first = self.first_link()
        local_ids = sorted(r[0] for r in self.conn.execute("SELECT id FROM accounts"))
        lid = local_ids[0]
        self.conn.execute("INSERT INTO transactions (date, account_id, description, type, amount, source, external_id) VALUES ('2026-12-01', ?, 'Dividend', 'income', 1.5, 'plaid_inv', 'plaid_inv:t1')", (lid,))
        self.conn.execute("INSERT INTO holdings (account_id, symbol, shares) VALUES (?, 'TEST', 2)", (lid,))
        self.conn.commit()
        # The user links the same brokerage again: a NEW Item with new account_ids.
        self.fake.add_item("tokB", "itemB", [acct("b1", "Roth IRA", "1111", sub="roth"), acct("b2", "Individual", "2222")], ["investments"])
        self.fake.exchange["pubB"] = ("tokB", "itemB")
        second = self.link("pubB")
        self.assertEqual(second["relinked"], 2)
        self.assertEqual(second["replaced_enrollments"], [first["id"]])
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_accounts"), 2)  # no second set of rows
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_accounts WHERE enrollment_id = ?", second["id"]), 2)
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_accounts WHERE plaid_account_id IN ('b1','b2')"), 2)
        res = PS.create_missing_plaid_local_accounts(self.conn, second["id"])
        self.assertEqual((res["created_count"], res["linked_count"]), (0, 0))  # nothing left to create
        self.assertEqual(self.n("SELECT COUNT(*) FROM accounts"), 2)  # still the same two local accounts
        self.assertEqual(sorted(r[0] for r in self.conn.execute("SELECT local_account_id FROM plaid_accounts")), local_ids)
        self.assertEqual(self.n("SELECT COUNT(*) FROM transactions WHERE account_id = ?", lid), 1)  # history untouched
        self.assertEqual(self.n("SELECT COUNT(*) FROM holdings WHERE account_id = ?", lid), 1)
        self.assertEqual(self.conn.execute("SELECT status FROM plaid_enrollments WHERE id = ?", (first["id"],)).fetchone()[0], "replaced")

    def test_relink_with_same_account_ids_keeps_rows(self):
        first = self.first_link()
        self.fake.exchange["pubA2"] = ("tokA2", "itemA2")
        self.fake.add_item("tokA2", "itemA2", [acct("a1", "Roth IRA", "1111", sub="roth"), acct("a2", "Individual", "2222")], ["investments"])
        second = self.link("pubA2")
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_accounts"), 2)
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_accounts WHERE enrollment_id = ?", second["id"]), 2)
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_accounts WHERE local_account_id IS NULL"), 0)
        self.assertEqual(self.conn.execute("SELECT status FROM plaid_enrollments WHERE id = ?", (first["id"],)).fetchone()[0], "replaced")

    def test_same_item_pasted_twice_is_one_enrollment(self):
        self.link("pubA")
        PS.exchange_and_create_enrollment(self.conn, access_token="tokA", institution_name="Test Brokerage")
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_enrollments"), 1)
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_accounts"), 2)

    def test_missing_locals_attach_to_existing_account_not_duplicate(self):
        self.conn.execute("INSERT INTO accounts (name, institution, type, balance, mask, is_active, is_demo) VALUES ('Roth (••1111)', 'Test Brokerage', 'roth_ira', 0, '1111', 1, 0)")
        self.conn.commit()
        res = self.link("pubA")
        out = PS.create_missing_plaid_local_accounts(self.conn, res["id"])
        self.assertEqual((out["linked_count"], out["created_count"]), (1, 1))  # Roth attached, Individual created
        self.assertEqual(self.n("SELECT COUNT(*) FROM accounts"), 2)

    def test_refresh_after_update_mode_keeps_enrollment(self):
        res = self.first_link()
        self.conn.execute("UPDATE plaid_enrollments SET status = 'needs_relink', last_error = 'login' WHERE id = ?", (res["id"],))
        self.conn.commit()
        self.fake.items["tokA"]["products"] = ["investments", "transactions"]
        out = PS.refresh_plaid_enrollment(self.conn, res["id"])
        self.assertTrue(out["ok"])
        row = self.conn.execute("SELECT status, last_error, tx_supported FROM plaid_enrollments WHERE id = ?", (res["id"],)).fetchone()
        self.assertEqual((row["status"], row["last_error"], row["tx_supported"]), ("active", "", None))
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_enrollments"), 1)
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_accounts"), 2)


class ProductAwareSyncTests(Base):
    def setUp(self) -> None:
        super().setUp()
        self.fake.add_item("tokR", "itemR", [acct("r1", "Roth IRA", "1111", sub="roth"), acct("r2", "Individual", "2222")], ["investments"], ["investments", "transactions"])
        self.fake.exchange["pubR"] = ("tokR", "itemR")
        self.enr = self.link("pubR", "Test Brokerage")["id"]
        PS.create_missing_plaid_local_accounts(self.conn, self.enr)
        self.fake.calls.clear()

    def test_investment_only_item_never_gets_transactions_sync(self):
        res = PS.sync_all_plaid(self.conn)
        self.assertEqual(self.fake.called("/transactions/sync"), 0)
        self.assertEqual(res["errors"], [])
        row = self.conn.execute("SELECT status, last_error FROM plaid_enrollments WHERE id = ?", (self.enr,)).fetchone()
        self.assertEqual((row["status"], row["last_error"]), ("active", ""))
        self.assertGreaterEqual(self.fake.called("/investments/holdings/get"), 1)
        self.assertEqual(self.n("SELECT COUNT(*) FROM holdings"), 1)

    def test_unknown_products_consent_error_is_learned_not_an_error(self):
        # An Item linked before products were tracked, whose accounts/get gives no product lists at all.
        self.conn.execute("UPDATE plaid_enrollments SET products_json = '', consented_products_json = '', tx_supported = NULL")
        self.conn.commit()
        real = self.fake.post

        def blind(client, path, payload, access_token=""):
            out = real(client, path, payload, access_token)
            if isinstance(out.get("item"), dict):
                out["item"] = {"item_id": "itemR"}
            return out

        self.fake.post = blind  # type: ignore[method-assign]
        res = PS.sync_all_plaid(self.conn)
        self.assertEqual(res["errors"], [])
        row = self.conn.execute("SELECT status, last_error, tx_supported FROM plaid_enrollments WHERE id = ?", (self.enr,)).fetchone()
        self.assertEqual((row["status"], row["last_error"], row["tx_supported"]), ("active", "", 0))
        self.assertEqual(self.fake.called("/transactions/sync"), 1)
        self.fake.calls.clear()
        PS.sync_all_plaid(self.conn)
        self.assertEqual(self.fake.called("/transactions/sync"), 0)  # learned: not asked again

    def test_consent_error_recognised_by_message_alone(self):
        self.fake.tx_error_code = "SOMETHING_NEW"
        self.conn.execute("UPDATE plaid_enrollments SET products_json = '', consented_products_json = ''")
        self.conn.commit()
        real = self.fake.post
        self.fake.post = lambda c, p, b, t="": {**real(c, p, b, t), **({"item": {}} if p.startswith("/accounts") else {})}  # type: ignore[method-assign]
        res = PS.sync_all_plaid(self.conn)
        self.assertEqual(res["errors"], [])

    def test_transactions_item_still_syncs_transactions(self):
        self.fake.add_item("tokT", "itemT", [acct("t1", "Checking", "1111", "depository", "checking")], ["transactions"])
        self.fake.exchange["pubT"] = ("tokT", "itemT")
        tid = self.link("pubT", "Test Bank")["id"]
        PS.create_missing_plaid_local_accounts(self.conn, tid)
        self.fake.calls.clear()
        PS.sync_all_plaid(self.conn, enrollment_id=tid)
        self.assertEqual(self.fake.called("/transactions/sync"), 1)

    def test_enrollment_list_reports_holdings_only(self):
        PS.sync_all_plaid(self.conn)
        e = next(x for x in PS.list_plaid_enrollments(self.conn) if x["id"] == self.enr)
        self.assertFalse(e["can_sync_transactions"])
        self.assertTrue(e["holdings_only"])
        self.assertTrue(e["can_add_transactions"])  # Plaid offers transactions here, the user never consented


class HealTests(Base):
    def setUp(self) -> None:
        super().setUp()
        self.fake.add_item("tokH", "itemH", [acct("h1", "Roth IRA", "1111", sub="roth")], ["investments"])
        self.fake.exchange["pubH"] = ("tokH", "itemH")
        self.enr = self.link("pubH")["id"]
        PS.create_missing_plaid_local_accounts(self.conn, self.enr)
        PS.sync_all_plaid(self.conn)  # gives the row a last_synced_at, like a real, used link
        self.pa = self.conn.execute("SELECT id, local_account_id FROM plaid_accounts").fetchone()

    def test_lost_link_is_restored_on_next_sync(self):
        self.conn.execute("UPDATE plaid_accounts SET local_account_id = NULL")  # what ON DELETE SET NULL left behind
        self.conn.commit()
        PS.sync_all_plaid(self.conn)
        self.assertEqual(self.conn.execute("SELECT local_account_id FROM plaid_accounts").fetchone()[0], self.pa["local_account_id"])
        self.assertEqual(self.n("SELECT COUNT(*) FROM accounts"), 1)  # healed, nothing created

    def test_deliberately_unmapped_account_stays_unmapped(self):
        PS.update_plaid_account(self.conn, int(self.pa["id"]), {"local_account_id": None})
        PS.sync_all_plaid(self.conn)
        self.assertIsNone(self.conn.execute("SELECT local_account_id FROM plaid_accounts").fetchone()[0])

    def test_dangling_link_cleared(self):
        self.conn.execute("PRAGMA foreign_keys = OFF")
        self.conn.execute("DELETE FROM accounts")  # e.g. a restore that replaced the accounts table
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.commit()
        out = PS.heal_plaid_links(self.conn)
        self.assertEqual(out["dangling_cleared"], 1)


class BundleTests(Base):
    def test_import_accepts_phone_account_id_key_and_does_not_duplicate(self):
        bundle = {"enrollments": [{
            "access_token": "tokPhone1234", "item_id": "itemPhone", "institution_name": "Test Brokerage", "status": "active",
            "accounts": [{"account_id": "p1", "name": "Roth IRA", "type": "investment", "subtype": "roth", "last_four": "1111", "sync_enabled": True, "local_account_id": ""}],
        }]}
        PS.import_plaid_bundle(self.conn, bundle)
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_accounts WHERE plaid_account_id = 'p1'"), 1)
        PS.import_plaid_bundle(self.conn, bundle)  # again: still one
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_accounts"), 1)
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_enrollments"), 1)

    def test_phone_relink_arrives_as_takeover_not_duplicate(self):
        self.fake.add_item("tokD", "itemD", [acct("d1", "Roth IRA", "1111", sub="roth")], ["investments"])
        self.fake.exchange["pubD"] = ("tokD", "itemD")
        old = self.link("pubD")["id"]
        PS.create_missing_plaid_local_accounts(self.conn, old)
        PS.import_plaid_bundle(self.conn, {"enrollments": [{
            "access_token": "tokPhoneNew1", "item_id": "itemNew", "institution_name": "Test Brokerage", "linked_at": FUTURE,
            "accounts": [{"account_id": "n1", "name": "Roth IRA", "type": "investment", "subtype": "roth", "last_four": "1111"}],
        }]})
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_accounts"), 1)
        self.assertEqual(self.conn.execute("SELECT status FROM plaid_enrollments WHERE id = ?", (old,)).fetchone()[0], "replaced")
        # a stale bundle that still lists the replaced Item must not drag the account back
        PS.import_plaid_bundle(self.conn, {"enrollments": [{
            "access_token": "tokD", "item_id": "itemD", "institution_name": "Test Brokerage",
            "accounts": [{"id": "d1", "name": "Roth IRA", "type": "investment", "subtype": "roth", "last_four": "1111"}],
        }]})
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_accounts WHERE plaid_account_id = 'n1'"), 1)

    def test_export_writes_both_id_spellings(self):
        self.fake.add_item("tokE", "itemE", [acct("e1", "Roth IRA", "1111", sub="roth")], ["investments"])
        self.fake.exchange["pubE"] = ("tokE", "itemE")
        self.link("pubE")
        acc = PS.export_plaid_bundle(self.conn)["enrollments"][0]["accounts"][0]
        self.assertEqual((acc["id"], acc["account_id"]), ("e1", "e1"))


class RepairTests(Base):
    """The Robinhood aftermath: unlinked rows, duplicate local accounts, transactions whose account was deleted."""

    def setUp(self) -> None:
        super().setUp()
        self.bdir = Path(tempfile.mkdtemp(prefix="plaid-repair-bk-"))
        self.addCleanup(shutil.rmtree, self.bdir, True)
        self.fake.add_item("tokRH", "itemRH", [acct("k1", "Roth IRA", "1111", sub="roth"), acct("k2", "Individual", "2222")], ["investments"])
        self.fake.exchange["pubRH"] = ("tokRH", "itemRH")
        self.enr = self.link("pubRH", "Test Brokerage")["id"]
        PS.create_missing_plaid_local_accounts(self.conn, self.enr)
        PS.sync_all_plaid(self.conn)
        rows = self.conn.execute("SELECT pa.plaid_account_id AS pid, pa.local_account_id AS lid FROM plaid_accounts pa").fetchall()
        self.roth = next(r["lid"] for r in rows if r["pid"] == "k1")
        self.ind = next(r["lid"] for r in rows if r["pid"] == "k2")
        # live history
        self._tx(self.roth, "plaid_inv:live1")
        self._tx(self.ind, "plaid_inv:live2")
        # orphans: one is a copy of live1, two are old history that only a backup knows the owner of, one is unknowable
        self._tx(None, "plaid_inv:live1")
        self._tx(None, "plaid_inv:old1")
        self._tx(None, "plaid_inv:old2")
        self._tx(None, "plaid_inv:ghost")
        self.conn.execute("INSERT INTO ira_contributions (account_id, tax_year, date, amount, contribution_type, notes) VALUES (NULL, 2026, '2026-03-01', 100, 'roth', 'Auto-synced from Plaid [plaid_inv:old1]')")
        self.conn.execute("INSERT INTO ira_contributions (account_id, tax_year, date, amount, contribution_type, notes) VALUES (NULL, 2026, '2026-03-02', 100, 'roth', 'Auto-synced from Plaid [plaid_inv:live1]')")
        self.conn.execute("INSERT INTO ira_contributions (account_id, tax_year, date, amount, contribution_type, notes) VALUES (?, 2026, '2026-03-02', 100, 'roth', 'Auto-synced from Plaid [plaid_inv:live1]')", (self.roth,))
        self.conn.commit()
        accounts = [
            {"id": 74, "name": "Roth IRA (••1111)", "institution": "Test Brokerage", "type": "roth_ira", "mask": "1111"},
            {"id": 75, "name": "Individual (••2222)", "institution": "Test Brokerage", "type": "brokerage", "mask": "2222"},
        ]
        txs = [
            {"id": 1, "account_id": 74, "external_id": "plaid_inv:old1"},
            {"id": 2, "account_id": 75, "external_id": "plaid_inv:old2"},
            {"id": 3, "account_id": 74, "external_id": "plaid_inv:live1"},
        ]
        (self.bdir / "lifeledger-backup-pre-sync-20261229-190000.json").write_text(json.dumps({"tables": {"accounts": accounts, "transactions": txs}}), encoding="utf-8")

    def _tx(self, acc, ext) -> None:
        self.conn.execute(
            "INSERT INTO transactions (date, account_id, description, type, amount, source, external_id) VALUES ('2026-12-01', ?, 'x', 'income', 1, 'plaid_inv', ?)", (acc, ext)
        )

    def snapshot(self) -> tuple:
        return tuple(self.n(f"SELECT COUNT(*) FROM {t}") for t in ("transactions", "accounts", "plaid_accounts", "holdings", "ira_contributions")) + (
            self.n("SELECT COUNT(*) FROM transactions WHERE account_id IS NULL"),
        )

    def test_dry_run_changes_nothing(self):
        before = self.snapshot()
        res = run_repair(self.conn, dry_run=True, extra_backup_dir=str(self.bdir))
        self.assertTrue(res["dry_run"])
        self.assertEqual(res["orphans"]["found"], 4)
        self.assertEqual(res["orphans"]["rehomed"], 2)
        self.assertEqual(self.snapshot(), before)

    def test_apply_rehomes_history_and_drops_only_true_duplicates(self):
        with mock.patch("backend.auto_backup.run_auto_backup", return_value={"filename": "x.json"}):
            res = run_repair(self.conn, dry_run=False, extra_backup_dir=str(self.bdir))
        o = res["orphans"]
        self.assertEqual((o["duplicates_removed"], o["rehomed"], o["unresolved"]), (1, 2, 1))
        self.assertEqual((o["ira_rehomed"], o["ira_duplicates_removed"]), (1, 1))
        self.assertEqual(self.n("SELECT COUNT(*) FROM transactions WHERE account_id = ? AND external_id = 'plaid_inv:old1'", self.roth), 1)
        self.assertEqual(self.n("SELECT COUNT(*) FROM transactions WHERE account_id = ? AND external_id = 'plaid_inv:old2'", self.ind), 1)
        self.assertEqual(self.n("SELECT COUNT(*) FROM transactions WHERE external_id = 'plaid_inv:live1'"), 1)
        self.assertEqual(self.n("SELECT COUNT(*) FROM transactions WHERE account_id IS NULL"), 1)  # the ghost is left untouched
        self.assertEqual(self.n("SELECT COUNT(*) FROM ira_contributions WHERE account_id IS NULL"), 0)
        self.assertEqual(self.n("SELECT COUNT(*) FROM ira_contributions WHERE account_id = ?", self.roth), 2)
        again = run_repair(self.conn, dry_run=True, extra_backup_dir=str(self.bdir))
        self.assertEqual((again["orphans"]["rehomed"], again["orphans"]["duplicates_removed"]), (0, 0))  # idempotent

    def test_merge_duplicate_local_account_keeps_every_row(self):
        dup = self.conn.execute(
            "INSERT INTO accounts (name, institution, type, balance, mask, is_active, is_demo) VALUES ('Roth IRA copy', 'Test Brokerage', 'roth_ira', 0, '1111', 1, 0)"
        ).lastrowid
        self._tx(dup, "plaid_inv:live1")  # also on the kept account: a true duplicate
        self._tx(dup, "plaid_inv:only-on-dup")
        self.conn.execute("INSERT INTO holdings (account_id, symbol, shares) VALUES (?, 'ZZZ', 3)", (dup,))
        self.conn.execute("INSERT INTO balance_snapshots (account_id, date, balance) VALUES (?, '2026-12-01', 5)", (dup,))
        self.conn.commit()
        res = run_repair(self.conn, dry_run=False)
        self.assertEqual([m["removed_id"] for m in res["merged_accounts"]], [dup])
        self.assertEqual(self.n("SELECT COUNT(*) FROM accounts WHERE id = ?", dup), 0)
        self.assertEqual(self.n("SELECT COUNT(*) FROM transactions WHERE account_id = ? AND external_id = 'plaid_inv:only-on-dup'", self.roth), 1)
        self.assertEqual(self.n("SELECT COUNT(*) FROM transactions WHERE account_id = ? AND external_id = 'plaid_inv:live1'", self.roth), 1)
        self.assertEqual(self.n("SELECT COUNT(*) FROM holdings WHERE account_id = ? AND symbol = 'ZZZ'", self.roth), 1)
        self.assertEqual(self.n("SELECT COUNT(*) FROM balance_snapshots WHERE account_id = ? AND date = '2026-12-01'", self.roth), 1)  # the duplicate's snapshot moved over

    def test_lists_leftover_connections_for_removal_but_never_removes(self):
        self.conn.execute("INSERT INTO plaid_enrollments (institution_name, access_token, item_id, status) VALUES ('Leftover Bank', 'tokLeft1234', 'itemLeft', 'active')")
        self.conn.commit()
        res = run_repair(self.conn, dry_run=False)
        self.assertEqual([e["institution_name"] for e in res["removable_enrollments"]], ["Leftover Bank"])
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_enrollments WHERE institution_name = 'Leftover Bank'"), 1)

    def test_repeated_links_collapse_to_the_linked_row(self):
        """The live Robinhood case: each extra Link added another Item with unlinked copies of the same accounts."""
        for i in (1, 2):
            eid = self.conn.execute("INSERT INTO plaid_enrollments (institution_name, access_token, item_id, status) VALUES ('Test Brokerage', ?, ?, 'active')", (f"tokExtra{i}abcd", f"itemExtra{i}")).lastrowid
            for aid, name, mask, sub in ((f"x{i}a", "Roth IRA", "1111", "roth"), (f"x{i}b", "Individual", "2222", "brokerage")):
                self.conn.execute(
                    "INSERT INTO plaid_accounts (enrollment_id, plaid_account_id, name, type, subtype, last_four, sync_enabled) VALUES (?, ?, ?, 'investment', ?, ?, 1)",
                    (eid, aid, name, sub, mask),
                )
        self.conn.commit()
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_accounts"), 6)
        res = run_repair(self.conn, dry_run=False)
        self.assertEqual(len(res["collapsed_connections"]), 2)
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_accounts"), 2)
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_accounts WHERE enrollment_id = ? AND local_account_id IS NOT NULL", self.enr), 2)
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_enrollments WHERE status = 'replaced'"), 2)
        self.assertEqual(sorted(e["id"] for e in res["removable_enrollments"]), sorted(r[0] for r in self.conn.execute("SELECT id FROM plaid_enrollments WHERE status = 'replaced'")))
        # nothing syncs from or creates accounts for the replaced connections
        before = self.n("SELECT COUNT(*) FROM accounts")
        for e in self.conn.execute("SELECT id FROM plaid_enrollments").fetchall():
            PS.create_missing_plaid_local_accounts(self.conn, e["id"])
        self.assertEqual(self.n("SELECT COUNT(*) FROM accounts"), before)

    def test_two_different_cards_with_the_same_last_four_are_not_collapsed(self):
        eid = self.conn.execute("INSERT INTO plaid_enrollments (institution_name, access_token, item_id, status) VALUES ('Test CU', 'tokCards1234', 'itemCards', 'active')").lastrowid
        for aid, name in (("c1", "Old Card"), ("c2", "Travel Card")):
            self.conn.execute(
                "INSERT INTO plaid_accounts (enrollment_id, plaid_account_id, name, type, subtype, last_four, sync_enabled) VALUES (?, ?, ?, 'credit', 'credit card', '3333', 1)",
                (eid, aid, name),
            )
        self.conn.commit()
        res = run_repair(self.conn, dry_run=False)
        self.assertEqual(res["collapsed_connections"], [])
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_accounts WHERE enrollment_id = ?", eid), 2)

    def test_unlinked_rows_are_relinked_by_repair(self):
        self.conn.execute("UPDATE plaid_accounts SET local_account_id = NULL")
        self.conn.commit()
        res = run_repair(self.conn, dry_run=False)
        self.assertEqual(len(res["relinked"]), 2)
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_accounts WHERE local_account_id IS NULL"), 0)


def raw_tx(tid: str, acc: str, amount: float = 12.5, date: str = "2026-12-01", name: str = "Coffee Shop") -> dict:
    return {"transaction_id": tid, "account_id": acc, "amount": amount, "date": date, "name": name}


def inv_tx(tid: str, acc: str, amount: float, typ: str, sub: str, name: str, date: str = "2026-12-02") -> dict:
    return {"investment_transaction_id": tid, "account_id": acc, "amount": amount, "type": typ, "subtype": sub, "name": name, "date": date, "security_id": "s1"}


def bank_accts(prefix: str) -> list[dict]:
    return [acct(f"{prefix}1", "Checking", "1234", "depository", "checking"), acct(f"{prefix}2", "Savings", "5678", "depository", "savings")]


class ResyncAndRotationTests(Base):
    """Re-syncing the same Item, and a new Item that re-issues every account and transaction id (no persistent id)."""

    def bank(self, token: str, item: str, prefix: str, tx: list[dict] | None = None, tx_next: list[dict] | None = None) -> int:
        self.fake.add_item(token, item, bank_accts(prefix), ["transactions"], tx=tx, tx_next=tx_next)
        self.fake.exchange[f"pub{token}"] = (token, item)
        res = self.link(f"pub{token}", "Test Bank")
        PS.create_missing_plaid_local_accounts(self.conn, res["id"])
        return res["id"]

    def counts(self) -> tuple:
        return tuple(self.n(f"SELECT COUNT(*) FROM {t}") for t in ("accounts", "plaid_accounts", "transactions"))

    def test_resyncing_the_same_item_twice_adds_nothing(self):
        self.bank("tokA", "itemA", "a", tx=[raw_tx("t1", "a1")])
        PS.sync_all_plaid(self.conn)
        first = self.counts()
        PS.sync_all_plaid(self.conn)
        PS.sync_all_plaid(self.conn)
        self.assertEqual(first, (2, 2, 1))
        self.assertEqual(self.counts(), first)

    def test_new_item_with_rotated_ids_adopts_history_and_adds_no_account(self):
        self.bank("tokA", "itemA", "a", tx=[raw_tx("t1", "a1")])
        PS.sync_all_plaid(self.conn)
        before = self.counts()
        new = self.bank("tokB", "itemB", "b", tx=[raw_tx("t9", "b1")])
        out = PS.sync_all_plaid(self.conn)
        self.assertEqual(self.counts(), before)  # same two local accounts, same two Plaid rows, still one transaction
        self.assertEqual(out["imported"], 0)
        self.assertEqual(out["adopted"], 1)
        self.assertEqual(self.conn.execute("SELECT external_id FROM transactions").fetchone()[0], "plaid:t9")
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_accounts WHERE enrollment_id = ?", new), 2)

    def test_two_real_identical_charges_on_one_day_keep_their_count(self):
        self.bank("tokA", "itemA", "a", tx=[raw_tx("t1", "a1"), raw_tx("t2", "a1")])
        PS.sync_all_plaid(self.conn)
        self.assertEqual(self.n("SELECT COUNT(*) FROM transactions"), 2)
        # the re-linked Item reports three identical charges: two are the old ones, one is genuinely new
        self.bank("tokB", "itemB", "b", tx=[raw_tx("t7", "b1"), raw_tx("t8", "b1"), raw_tx("t9", "b1")])
        PS.sync_all_plaid(self.conn)
        self.assertEqual(sorted(r[0] for r in self.conn.execute("SELECT external_id FROM transactions")), ["plaid:t7", "plaid:t8", "plaid:t9"])

    def test_later_identical_charge_in_the_same_item_is_a_new_charge(self):
        self.bank("tokA", "itemA", "a", tx=[raw_tx("t1", "a1")], tx_next=[raw_tx("t2", "a1")])
        PS.sync_all_plaid(self.conn)  # first sync, cursor empty
        PS.sync_all_plaid(self.conn)  # a second identical charge arrives later: not a re-issued id
        self.assertEqual(self.n("SELECT COUNT(*) FROM transactions"), 2)

    def test_rotating_persistent_id_matches_even_when_name_and_mask_change(self):
        a = [{**acct("a1", "Everyday", "1234", "depository", "checking"), "persistent_account_id": "PERS1"},
             {**acct("a2", "Reserve", "5678", "depository", "savings"), "persistent_account_id": "PERS2"}]
        b = [{**acct("b1", "Everyday Checking", "", "depository", "checking"), "persistent_account_id": "PERS1"},
             {**acct("b2", "Reserve Savings", "", "depository", "savings"), "persistent_account_id": "PERS2"}]
        self.fake.add_item("tokA", "itemA", a, ["transactions"])
        self.fake.add_item("tokB", "itemB", b, ["transactions"])
        self.fake.exchange.update({"pubA": ("tokA", "itemA"), "pubB": ("tokB", "itemB")})
        first = self.link("pubA", "Test Bank")
        PS.create_missing_plaid_local_accounts(self.conn, first["id"])
        second = self.link("pubB", "Test Bank")
        self.assertEqual(second["relinked"], 2)
        out = PS.create_missing_plaid_local_accounts(self.conn, second["id"])
        self.assertEqual((out["created_count"], out["linked_count"]), (0, 0))
        self.assertEqual((self.n("SELECT COUNT(*) FROM accounts"), self.n("SELECT COUNT(*) FROM plaid_accounts")), (2, 2))

    def test_stale_connections_to_the_same_accounts_never_make_more_local_accounts(self):
        """The Robinhood aftermath: three Items for the same two accounts, "+ Add Missing" run on each."""
        first = self.bank("tokA", "itemA", "a")
        for i in (2, 3):
            eid = self.conn.execute("INSERT INTO plaid_enrollments (institution_name, access_token, item_id, status) VALUES ('Test Bank', ?, ?, 'active')", (f"tokX{i}abcd", f"itemX{i}")).lastrowid
            for aid, name, mask, sub in ((f"x{i}a", "Checking", "1234", "checking"), (f"x{i}b", "Savings", "5678", "savings")):
                self.conn.execute("INSERT INTO plaid_accounts (enrollment_id, plaid_account_id, name, type, subtype, last_four, sync_enabled) VALUES (?, ?, ?, 'depository', ?, ?, 1)", (eid, aid, name, sub, mask))
        self.conn.commit()
        for e in self.conn.execute("SELECT id FROM plaid_enrollments ORDER BY id DESC").fetchall():
            PS.create_missing_plaid_local_accounts(self.conn, e["id"])
        self.assertEqual(self.n("SELECT COUNT(*) FROM accounts"), 2)
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_accounts"), 2)
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_accounts WHERE enrollment_id = ?", first), 2)
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_enrollments WHERE status = 'replaced'"), 2)

    def test_two_alike_accounts_inside_one_item_are_never_folded(self):
        """A credit union can list two accounts with the same name and member number in ONE Item. They are different accounts."""
        eid = self.conn.execute("INSERT INTO plaid_enrollments (institution_name, access_token, item_id, status) VALUES ('Test CU', 'tokTwin1234ab', 'itemTwin', 'active')").lastrowid
        for aid in ("w1", "w2"):
            self.conn.execute("INSERT INTO plaid_accounts (enrollment_id, plaid_account_id, name, type, subtype, last_four, sync_enabled) VALUES (?, ?, 'Share Savings', 'depository', 'savings', '7777', 1)", (eid, aid))
        self.conn.commit()
        out = PS.collapse_twin_plaid_rows(self.conn, allow_linked_twins=True)
        self.assertEqual((out["collapsed"], self.n("SELECT COUNT(*) FROM plaid_accounts WHERE enrollment_id = ?", eid)), ([], 2))

    def test_creating_one_account_from_a_stale_copy_returns_the_existing_one(self):
        first = self.bank("tokA", "itemA", "a")
        stale = self.conn.execute("INSERT INTO plaid_enrollments (institution_name, access_token, item_id, status) VALUES ('Test Bank', 'tokS1234abcd', 'itemS', 'active')").lastrowid
        row = self.conn.execute("INSERT INTO plaid_accounts (enrollment_id, plaid_account_id, name, type, subtype, last_four, sync_enabled) VALUES (?, 's1', 'Checking', 'depository', 'checking', '1234', 1)", (stale,)).lastrowid
        self.conn.commit()
        res = PS.update_plaid_account(self.conn, row, {"create_local": True})
        self.assertTrue(res["ok"])
        self.assertEqual(self.n("SELECT COUNT(*) FROM accounts"), 2)  # nothing created
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_accounts WHERE enrollment_id = ?", stale), 0)
        self.assertEqual(res["local_account_id"], self.conn.execute("SELECT local_account_id FROM plaid_accounts WHERE enrollment_id = ? AND plaid_account_id = 'a1'", (first,)).fetchone()[0])


class InvestmentAdoptionTests(Base):
    def item(self, token: str, item: str, prefix: str, i_id: str, c_id: str) -> int:
        accounts = [acct(f"{prefix}1", "Roth IRA", "1111", sub="roth")]
        txs = [inv_tx(i_id, f"{prefix}1", 50.0, "buy", "buy", "Buy TEST"), inv_tx(c_id, f"{prefix}1", -100.0, "cash", "contribution", "Contribution", "2026-12-03")]
        self.fake.add_item(token, item, accounts, ["investments"], inv_tx=txs)
        self.fake.exchange[f"pub{token}"] = (token, item)
        res = self.link(f"pub{token}", "Test Brokerage")
        PS.create_missing_plaid_local_accounts(self.conn, res["id"])
        return res["id"]

    def test_relink_keeps_one_row_per_trade_and_one_ira_contribution(self):
        self.item("tokA", "itemA", "a", "i1", "c1")
        PS.sync_plaid_investments(self.conn)
        self.assertEqual((self.n("SELECT COUNT(*) FROM transactions"), self.n("SELECT COUNT(*) FROM ira_contributions")), (2, 1))
        self.item("tokB", "itemB", "b", "i9", "c9")  # new Item: every id is new
        out = PS.sync_plaid_investments(self.conn)
        self.assertEqual((self.n("SELECT COUNT(*) FROM transactions"), self.n("SELECT COUNT(*) FROM ira_contributions"), self.n("SELECT COUNT(*) FROM accounts")), (2, 1, 1))
        self.assertEqual(out["adopted"], 3)
        self.assertEqual(sorted(r[0] for r in self.conn.execute("SELECT external_id FROM transactions")), ["plaid_inv:c9", "plaid_inv:i9"])
        self.assertIn("[plaid_inv:c9]", self.conn.execute("SELECT notes FROM ira_contributions").fetchone()[0])

    def test_old_items_are_never_adopted_from(self):
        """Adoption is for the weeks after a Link: an Item with no known link time keeps its rows as they are."""
        eid = self.item("tokA", "itemA", "a", "i1", "c1")
        PS.sync_plaid_investments(self.conn)
        self.conn.execute("UPDATE plaid_enrollments SET linked_at = '' WHERE id = ?", (eid,))
        self.fake.items["tokA"]["inv_tx"] = [inv_tx("i2", "a1", 50.0, "buy", "buy", "Buy TEST")]  # same content, new id
        self.conn.commit()
        PS.sync_plaid_investments(self.conn)
        self.assertEqual(self.n("SELECT COUNT(*) FROM transactions WHERE external_id IN ('plaid_inv:i1', 'plaid_inv:i2')"), 2)


class LinkedLinkTests(Base):
    """Which device's view of a re-link wins (linked_at), and what a stale or old-build device can and cannot undo."""

    def setUp(self) -> None:
        super().setUp()
        self.start()

    def start(self) -> None:
        """This device has one working Item (d1) linked to one local account."""
        self.fake.add_item("tokD", "itemD", [acct("d1", "Roth IRA", "1111", sub="roth")], ["investments"])
        self.fake.exchange["pubD"] = ("tokD", "itemD")
        self.old = self.link("pubD", "Test Brokerage")["id"]
        PS.create_missing_plaid_local_accounts(self.conn, self.old)

    @staticmethod
    def enr(token: str, item: str, aid: str, linked_at: str | None, status: str = "active") -> dict:
        e = {"access_token": token, "item_id": item, "institution_name": "Test Brokerage", "status": status,
             "accounts": [{"account_id": aid, "name": "Roth IRA", "type": "investment", "subtype": "roth", "last_four": "1111"}]}
        if linked_at is not None:
            e["linked_at"] = linked_at
        return e

    def holder(self) -> str:
        return self.conn.execute("SELECT plaid_account_id FROM plaid_accounts").fetchone()[0]

    def test_fresh_link_is_stamped_and_exported(self):
        stamp = self.conn.execute("SELECT linked_at FROM plaid_enrollments WHERE id = ?", (self.old,)).fetchone()[0]
        self.assertEqual(R.clean_ts(stamp), stamp)
        self.assertTrue(stamp)
        self.assertEqual(PS.export_plaid_bundle(self.conn)["enrollments"][0]["linked_at"], stamp)

    def test_newer_bundle_takes_the_row_and_the_old_item_is_replaced(self):
        PS.import_plaid_bundle(self.conn, {"enrollments": [self.enr("tokN1234abcd", "itemN", "n1", FUTURE)]})
        self.assertEqual((self.holder(), self.n("SELECT COUNT(*) FROM plaid_accounts")), ("n1", 1))
        self.assertEqual(self.conn.execute("SELECT status FROM plaid_enrollments WHERE id = ?", (self.old,)).fetchone()[0], "replaced")

    def test_stale_bundle_from_another_device_cannot_pull_the_row_back(self):
        """The old Item was disconnected here, then a device that never heard about the re-link syncs its old view in."""
        PS.import_plaid_bundle(self.conn, {"enrollments": [self.enr("tokN1234abcd", "itemN", "n1", FUTURE)]})
        self.conn.execute("DELETE FROM plaid_enrollments WHERE id = ?", (self.old,))
        self.conn.commit()
        PS.import_plaid_bundle(self.conn, {"enrollments": [self.enr("tokD", "itemD", "d1", PAST)]})
        self.assertEqual((self.holder(), self.n("SELECT COUNT(*) FROM plaid_accounts")), ("n1", 1))
        self.assertEqual(self.n("SELECT COUNT(*) FROM accounts"), 1)

    def test_bundle_order_does_not_matter(self):
        stale = self.enr("tokS1234abcd", "itemS", "s1", PAST)
        fresh = self.enr("tokN1234abcd", "itemN", "n1", FUTURE)
        PS.import_plaid_bundle(self.conn, {"enrollments": [stale, fresh]})
        self.assertEqual((self.holder(), self.n("SELECT COUNT(*) FROM plaid_accounts")), ("n1", 1))
        wipe(self.conn)
        self.start()  # same start, other order
        PS.import_plaid_bundle(self.conn, {"enrollments": [self.enr("tokN1234abcd", "itemN", "n1", FUTURE), self.enr("tokS1234abcd", "itemS", "s1", PAST)]})
        self.assertEqual((self.holder(), self.n("SELECT COUNT(*) FROM plaid_accounts")), ("n1", 1))

    def test_bundle_without_a_link_time_never_steals_from_a_working_item(self):
        PS.import_plaid_bundle(self.conn, {"enrollments": [self.enr("tokL1234abcd", "itemL", "l1", None)]})
        self.assertEqual((self.holder(), self.n("SELECT COUNT(*) FROM plaid_accounts")), ("d1", 1))
        self.assertEqual(self.conn.execute("SELECT status FROM plaid_enrollments WHERE id = ?", (self.old,)).fetchone()[0], "active")

    def test_bundle_without_a_link_time_may_replace_a_broken_item(self):
        self.conn.execute("UPDATE plaid_enrollments SET status = 'needs_relink' WHERE id = ?", (self.old,))
        self.conn.commit()
        PS.import_plaid_bundle(self.conn, {"enrollments": [self.enr("tokL1234abcd", "itemL", "l1", None)]})
        self.assertEqual((self.holder(), self.n("SELECT COUNT(*) FROM plaid_accounts")), ("l1", 1))

    def test_remote_replaced_is_applied_only_to_an_empty_item(self):
        empty = self.conn.execute("INSERT INTO plaid_enrollments (institution_name, access_token, item_id, status) VALUES ('Other Bank', 'tokEmpty1234', 'itemEmpty', 'active')").lastrowid
        self.conn.commit()
        PS.import_plaid_bundle(self.conn, {"enrollments": [
            {"access_token": "tokEmpty1234", "item_id": "itemEmpty", "institution_name": "Other Bank", "status": "replaced", "accounts": []},
            {"access_token": "tokD", "item_id": "itemD", "institution_name": "Test Brokerage", "status": "replaced", "accounts": []},
        ]})
        self.assertEqual(self.conn.execute("SELECT status FROM plaid_enrollments WHERE id = ?", (empty,)).fetchone()[0], "replaced")
        self.assertEqual(self.conn.execute("SELECT status FROM plaid_enrollments WHERE id = ?", (self.old,)).fetchone()[0], "active")  # still holds its account

    def test_new_item_that_the_other_device_already_replaced_takes_no_accounts(self):
        PS.import_plaid_bundle(self.conn, {"enrollments": [self.enr("tokR1234abcd", "itemR", "r1", FUTURE, status="replaced")]})
        self.assertEqual((self.holder(), self.n("SELECT COUNT(*) FROM plaid_accounts")), ("d1", 1))

    def test_a_local_account_id_from_another_device_must_look_like_the_account(self):
        other = self.conn.execute("INSERT INTO accounts (name, institution, type, balance, mask, is_active, is_demo) VALUES ('Gym Card', 'Elsewhere', 'credit_card', 0, '9999', 1, 0)").lastrowid
        mine = self.conn.execute("INSERT INTO accounts (name, institution, type, balance, mask, is_active, is_demo) VALUES ('My Individual', 'Test Brokerage', 'brokerage', 0, '', 1, 0)").lastrowid
        self.conn.commit()
        def acct_row(aid, name, mask, lid):
            return {"account_id": aid, "name": name, "type": "investment", "subtype": "brokerage", "last_four": mask, "local_account_id": str(lid)}
        PS.import_plaid_bundle(self.conn, {"enrollments": [{"access_token": "tokM1234abcd", "item_id": "itemM", "institution_name": "Test Brokerage", "linked_at": FUTURE,
                                                           "accounts": [acct_row("m1", "Individual", "2222", other), acct_row("m2", "Margin", "3333", mine)]}]})
        links = {r["plaid_account_id"]: r["local_account_id"] for r in self.conn.execute("SELECT plaid_account_id, local_account_id FROM plaid_accounts")}
        self.assertIsNone(links["m1"])  # an unrelated account of the same number: ignored
        self.assertEqual(links["m2"], mine)  # same bank: believed


class MaskBackfillTests(Base):
    def test_hand_made_account_gets_its_last_four_and_is_then_found_again(self):
        local = self.conn.execute("INSERT INTO accounts (name, institution, type, balance, mask, is_active, is_demo) VALUES ('My Checking', 'Test Bank', 'checking', 0, '', 1, 0)").lastrowid
        eid = self.conn.execute("INSERT INTO plaid_enrollments (institution_name, access_token, item_id, status) VALUES ('Test Bank', 'tokB1234abcd', 'itemB', 'active')").lastrowid
        self.conn.execute("INSERT INTO plaid_accounts (enrollment_id, plaid_account_id, name, type, subtype, last_four, sync_enabled, local_account_id, last_synced_at) VALUES (?, 'b1', 'Checking', 'depository', 'checking', '4321', 1, ?, '2026-12-01')", (eid, local))
        self.conn.commit()
        self.assertEqual(PS.heal_plaid_links(self.conn)["masks_filled"], 1)
        self.assertEqual(self.conn.execute("SELECT mask FROM accounts WHERE id = ?", (local,)).fetchone()[0], "4321")
        self.conn.execute("UPDATE plaid_accounts SET local_account_id = NULL")  # the link is lost later
        self.conn.commit()
        self.assertEqual(PS.heal_plaid_links(self.conn)["relinked"], 1)
        self.assertEqual((self.conn.execute("SELECT local_account_id FROM plaid_accounts").fetchone()[0], self.n("SELECT COUNT(*) FROM accounts")), (local, 1))

    def test_a_last_four_shared_by_several_accounts_is_not_copied(self):
        """A credit union reports one member number on every account; copying it would make real, different accounts look alike."""
        eid = self.conn.execute("INSERT INTO plaid_enrollments (institution_name, access_token, item_id, status) VALUES ('Test CU', 'tokCU1234abcd', 'itemCU', 'active')").lastrowid
        for aid, name, typ, sub, local_name in (("u1", "Share Savings", "depository", "savings", "My Savings"), ("u2", "Holiday Savings", "depository", "savings", "My Holiday"), ("u3", "Gold Card", "credit", "credit card", "My Card")):
            local = self.conn.execute("INSERT INTO accounts (name, institution, type, balance, mask, is_active, is_demo) VALUES (?, 'Test CU', ?, 0, '', 1, 0)", (local_name, "credit_card" if typ == "credit" else "savings")).lastrowid
            self.conn.execute("INSERT INTO plaid_accounts (enrollment_id, plaid_account_id, name, type, subtype, last_four, sync_enabled, local_account_id) VALUES (?, ?, ?, ?, ?, '7777', 1, ?)", (eid, aid, name, typ, sub, local))
        solo = self.conn.execute("INSERT INTO accounts (name, institution, type, balance, mask, is_active, is_demo) VALUES ('My Checking', 'Test CU', 'checking', 0, '', 1, 0)").lastrowid
        self.conn.execute("INSERT INTO plaid_accounts (enrollment_id, plaid_account_id, name, type, subtype, last_four, sync_enabled, local_account_id) VALUES (?, 'u4', 'Checking', 'depository', 'checking', '8888', 1, ?)", (eid, solo))
        self.conn.commit()
        out = PS.heal_plaid_links(self.conn)
        self.assertEqual(out["masks_filled"], 1)
        self.assertEqual(sorted(r[0] for r in self.conn.execute("SELECT mask FROM accounts WHERE mask != ''")), ["8888"])  # only the unambiguous one
        res = run_repair(self.conn, dry_run=True)
        self.assertEqual((res["merged_accounts"], res["skipped"]), ([], []))  # and no phantom "duplicates" to merge

    def test_a_mask_that_is_already_set_is_never_overwritten(self):
        local = self.conn.execute("INSERT INTO accounts (name, institution, type, balance, mask, is_active, is_demo) VALUES ('My Checking', 'Test Bank', 'checking', 0, '1111', 1, 0)").lastrowid
        eid = self.conn.execute("INSERT INTO plaid_enrollments (institution_name, access_token, item_id, status) VALUES ('Test Bank', 'tokB1234abcd', 'itemB', 'active')").lastrowid
        self.conn.execute("INSERT INTO plaid_accounts (enrollment_id, plaid_account_id, name, type, subtype, last_four, sync_enabled, local_account_id) VALUES (?, 'b1', 'Checking', 'depository', 'checking', '4321', 1, ?)", (eid, local))
        self.conn.commit()
        self.assertEqual(PS.heal_plaid_links(self.conn)["masks_filled"], 0)
        self.assertEqual(self.conn.execute("SELECT mask FROM accounts WHERE id = ?", (local,)).fetchone()[0], "1111")


class RepairAftermathTests(Base):
    """A fixture shaped like the real Robinhood damage: three Items for two accounts, links lost, an Item stuck on the
    old consent error, orphaned copies of history, and the two local accounts that still hold everything."""

    def setUp(self) -> None:
        super().setUp()
        c = self.conn
        self.roth = c.execute("INSERT INTO accounts (name, institution, type, balance, mask, is_active, is_demo) VALUES ('Roth IRA (••1111)', 'Test Brokerage', 'roth_ira', 10, '1111', 1, 0)").lastrowid
        self.ind = c.execute("INSERT INTO accounts (name, institution, type, balance, mask, is_active, is_demo) VALUES ('Individual (••2222)', 'Test Brokerage', 'brokerage', 10, '2222', 1, 0)").lastrowid
        c.execute("INSERT INTO holdings (account_id, symbol, shares) VALUES (?, 'ABC', 3)", (self.roth,))
        c.execute("INSERT INTO holdings (account_id, symbol, shares) VALUES (?, 'TEST', 2)", (self.ind,))
        self.items = []
        for i, (status, err, synced) in enumerate((("error", TX_CONSENT_MSG, "2026-12-30 05:27:00"), ("active", "", ""), ("active", "", "")), start=1):
            eid = c.execute("INSERT INTO plaid_enrollments (institution_name, access_token, item_id, status, last_error) VALUES ('Test Brokerage', ?, ?, ?, ?)", (f"tokR{i}12345", f"itemR{i}", status, err)).lastrowid
            self.items.append(eid)
            for aid, name, sub, mask in ((f"r{i}a", "Roth IRA", "roth", "1111"), (f"r{i}b", "Individual", "brokerage", "2222")):
                c.execute("INSERT INTO plaid_accounts (enrollment_id, plaid_account_id, name, type, subtype, last_four, sync_enabled, last_synced_at) VALUES (?, ?, ?, 'investment', ?, ?, 1, ?)", (eid, aid, name, sub, mask, synced))
        self.live(self.roth, "live-roth", "2026-12-01", 5, "Cash dividend of $5 from ABC")
        self.live(self.ind, "live-ind", "2026-12-02", 7, "Buy TEST")
        self.live(self.ind, "live-shared-a", "2026-12-03", 1, "Fee")
        self.live(self.roth, "live-shared-b", "2026-12-03", 1, "Fee")
        self.orphan("old-roth", "2026-12-01", 5, "Cash dividend of $5 from ABC")        # a copy of live-roth under another id
        self.orphan("old-div", "2026-06-30", 0.09, "Cash dividend of $0.09 from ABC - DIVIDEND", "Brokerage")  # real, only ABC holders can own it
        self.orphan("old-unknown", "2026-06-29", 0.01, "Cash dividend of $0.01 from ZZZ", "Brokerage")  # no account holds ZZZ
        self.orphan("old-fee", "2026-12-03", 1, "Fee")                                  # identical on TWO accounts: don't guess
        c.execute("INSERT INTO ira_contributions (account_id, tax_year, date, amount, contribution_type, notes) VALUES (?, 2026, '2026-09-04', 100, 'roth', 'Auto-synced from Plaid [plaid_inv:c-live]')", (self.roth,))
        c.execute("INSERT INTO ira_contributions (account_id, tax_year, date, amount, contribution_type, notes) VALUES (NULL, 2026, '2026-09-04', 100, 'roth', 'Auto-synced from Plaid [plaid_inv:c-old]')")
        c.commit()

    def live(self, acc, ext, date, amount, desc) -> None:
        self.conn.execute("INSERT INTO transactions (date, account_id, description, merchant, type, amount, source, external_id) VALUES (?, ?, ?, 'Brokerage', 'income', ?, 'plaid_inv', ?)", (date, acc, desc, amount, f"plaid_inv:{ext}"))

    def orphan(self, ext, date, amount, desc, merchant="Brokerage") -> None:
        self.conn.execute("INSERT INTO transactions (date, account_id, description, merchant, type, amount, source, external_id) VALUES (?, NULL, ?, ?, 'income', ?, 'plaid_inv', ?)", (date, desc, merchant, amount, f"plaid_inv:{ext}"))

    def state(self) -> tuple:
        return tuple(self.n(f"SELECT COUNT(*) FROM {t}") for t in ("transactions", "accounts", "plaid_accounts", "holdings", "ira_contributions", "plaid_enrollments")) + (
            self.n("SELECT COUNT(*) FROM transactions WHERE account_id IS NULL"), self.n("SELECT COUNT(*) FROM plaid_accounts WHERE local_account_id IS NULL"))

    def test_preview_changes_nothing(self):
        before = self.state()
        res = run_repair(self.conn, dry_run=True)
        self.assertEqual(self.state(), before)
        self.assertEqual(len(res["collapsed_connections"]), 2)

    def test_apply_repairs_without_losing_history(self):
        with mock.patch("backend.auto_backup.run_auto_backup", return_value={"filename": "x.json"}):
            res = run_repair(self.conn, dry_run=False)
        c = self.conn
        # one Plaid row per real account, linked to the accounts that already hold the history; the two extra Items are listed, not removed
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_accounts"), 2)
        self.assertEqual(sorted(r[0] for r in c.execute("SELECT local_account_id FROM plaid_accounts")), sorted([self.roth, self.ind]))
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_accounts WHERE enrollment_id = ?", self.items[0]), 2)
        self.assertEqual(sorted(e["id"] for e in res["removable_enrollments"]), sorted(self.items[1:]))
        self.assertEqual(self.n("SELECT COUNT(*) FROM plaid_enrollments"), 3)
        self.assertEqual(self.n("SELECT COUNT(*) FROM accounts"), 2)
        # the Item stuck on the old consent error is healthy again and remembers Plaid said no to transactions
        row = c.execute("SELECT status, last_error, tx_supported FROM plaid_enrollments WHERE id = ?", (self.items[0],)).fetchone()
        self.assertEqual((row["status"], row["last_error"], row["tx_supported"]), ("active", "", 0))
        self.assertEqual([e["id"] for e in res["connections_reset"]], [self.items[0]])
        # orphans: the copy goes, the real dividend comes home, the unknown one and the ambiguous one stay
        o = res["orphans"]
        self.assertEqual((o["content_duplicates_removed"], o["rehomed_by_holding"], o["unresolved"]), (1, 1, 2))
        self.assertEqual(self.n("SELECT COUNT(*) FROM transactions WHERE external_id = 'plaid_inv:old-roth'"), 0)
        self.assertEqual(self.n("SELECT COUNT(*) FROM transactions WHERE external_id = 'plaid_inv:old-div' AND account_id = ?", self.roth), 1)
        self.assertEqual(self.n("SELECT COUNT(*) FROM transactions WHERE external_id IN ('plaid_inv:old-unknown', 'plaid_inv:old-fee') AND account_id IS NULL"), 2)
        self.assertEqual((o["ira_found"], o["ira_duplicates_removed"]), (1, 1))
        self.assertEqual(self.n("SELECT COUNT(*) FROM ira_contributions"), 1)
        # every real row is still there
        self.assertEqual(self.n("SELECT COUNT(*) FROM holdings"), 2)
        self.assertEqual(self.n("SELECT COUNT(*) FROM transactions WHERE account_id IS NOT NULL"), 5)

    def test_second_run_finds_nothing_new_to_change(self):
        with mock.patch("backend.auto_backup.run_auto_backup", return_value={"filename": "x.json"}):
            run_repair(self.conn, dry_run=False)
        again = run_repair(self.conn, dry_run=True)
        self.assertEqual((again["collapsed_connections"], again["relinked"], again["connections_reset"], again["merged_accounts"]), ([], [], [], []))
        self.assertEqual((again["orphans"]["content_duplicates_removed"], again["orphans"]["rehomed"]), (0, 0))

    def test_extra_local_accounts_made_for_a_twin_are_merged_into_the_kept_one(self):
        """If the old bug already made a second Roth on a twin row, the twin row folds away and the accounts merge."""
        dup = self.conn.execute("INSERT INTO accounts (name, institution, type, balance, mask, is_active, is_demo) VALUES ('Roth IRA (••1111) 2', 'Test Brokerage', 'roth_ira', 0, '1111', 1, 0)").lastrowid
        self.conn.execute("UPDATE plaid_accounts SET local_account_id = ? WHERE plaid_account_id = 'r1a'", (self.roth,))
        self.conn.execute("UPDATE plaid_accounts SET local_account_id = ? WHERE plaid_account_id = 'r2a'", (dup,))
        self.conn.execute("INSERT INTO holdings (account_id, symbol, shares) VALUES (?, 'MOVED', 1)", (dup,))
        self.conn.commit()
        with mock.patch("backend.auto_backup.run_auto_backup", return_value={"filename": "x.json"}):
            res = run_repair(self.conn, dry_run=False)
        self.assertEqual([m["removed_id"] for m in res["merged_accounts"]], [dup])
        self.assertEqual(self.n("SELECT COUNT(*) FROM holdings WHERE account_id = ? AND symbol = 'MOVED'", self.roth), 1)



NODE = shutil.which("node")


@unittest.skipUnless(NODE, "node not installed")
class JsParityTests(unittest.TestCase):
    """static/plaid_rules.js (the phone) must decide exactly like backend/plaid_rules.py."""

    CASES = {
        "has_product": [
            ["transactions", [], [], None], ["transactions", ["investments"], ["investments"], None],
            ["investments", ["investments"], [], None], ["transactions", ["transactions"], [], 0], ["transactions", [], ["Transactions"], None],
        ],
        "is_product_unavailable": [
            ["ADDITIONAL_CONSENT_REQUIRED", ""], ["", TX_CONSENT_MSG], ["PRODUCTS_NOT_SUPPORTED", ""], ["ITEM_LOGIN_REQUIRED", "login changed"],
        ],
        "local_type_for": [
            ["investment", "roth"], ["investment", "401k"], ["investment", "ira"], ["investment", "brokerage"], ["credit", "credit card"],
            ["depository", "money market"], ["depository", "checking"], ["loan", "student"], ["loan", "auto"],
        ],
    }
    ROWS = [
        {"key": 1, "account_id": "old1", "persistent_account_id": "", "name": "Roth", "type": "investment", "subtype": "roth", "mask": "1111", "inst_name": "Test Brokerage", "inst_id": ""},
        {"key": 2, "account_id": "old2", "persistent_account_id": "P2", "name": "Taxable", "type": "investment", "subtype": "brokerage", "mask": "2222", "inst_name": "Test Brokerage", "inst_id": ""},
        {"key": 3, "account_id": "old3", "persistent_account_id": "", "name": "Old Card", "type": "credit", "subtype": "credit card", "mask": "3333", "inst_name": "Test CU", "inst_id": ""},
        {"key": 4, "account_id": "old4", "persistent_account_id": "", "name": "Travel Card", "type": "credit", "subtype": "credit card", "mask": "3333", "inst_name": "Test CU", "inst_id": ""},
    ]
    LOCALS = [
        {"id": 10, "name": "Roth (••1111)", "institution": "Test Brokerage", "type": "roth_ira", "mask": "1111", "is_active": 1},
        {"id": 11, "name": "Roth copy", "institution": "Test Brokerage", "type": "roth_ira", "mask": "1111", "is_active": 1},
        {"id": 12, "name": "Taxable (••2222)", "institution": "Test Brokerage", "type": "brokerage", "mask": "2222", "is_active": 1},
        {"id": 13, "name": "Closed", "institution": "Test Brokerage", "type": "brokerage", "mask": "0001", "is_active": 0},
    ]
    ACCS = [
        ({"account_id": "old2", "name": "x", "type": "investment", "subtype": "brokerage", "mask": "1"}, "Test Brokerage", ""),
        ({"account_id": "n1", "name": "Roth", "type": "investment", "subtype": "roth", "mask": "1111"}, "test brokerage", ""),
        ({"account_id": "n2", "name": "Roth", "type": "investment", "subtype": "roth", "mask": "9999"}, "Test Brokerage", ""),
        ({"account_id": "n3", "name": "Travel Card", "type": "credit", "subtype": "credit card", "mask": "3333"}, "Test CU", ""),
        ({"account_id": "n4", "name": "Mystery", "type": "credit", "subtype": "credit card", "mask": "3333"}, "Test CU", ""),
        ({"account_id": "n5", "persistent_account_id": "P2", "name": "Whatever", "type": "x", "subtype": "y", "mask": ""}, "Elsewhere", ""),
    ]
    PAS = [
        ({"name": "Roth", "type": "investment", "subtype": "roth", "mask": "1111"}, "Test Brokerage", []),
        ({"name": "Other", "type": "investment", "subtype": "roth", "mask": "1111"}, "Test Brokerage", []),
        ({"name": "Taxable", "type": "investment", "subtype": "brokerage", "mask": "2222"}, "Test Brokerage", []),
        ({"name": "Taxable", "type": "investment", "subtype": "brokerage", "mask": "2222"}, "Test Brokerage", [12]),
        ({"name": "Closed", "type": "investment", "subtype": "brokerage", "mask": "0001"}, "Test Brokerage", []),
    ]

    def test_python_and_js_agree(self):
        py: dict = {"has_product": [R.has_product(*c) for c in self.CASES["has_product"]],
                    "is_product_unavailable": [R.is_product_unavailable(*c) for c in self.CASES["is_product_unavailable"]],
                    "local_type_for": [R.local_type_for(*c) for c in self.CASES["local_type_for"]],
                    "match_plaid_row": [R.match_plaid_row(a, i, d, self.ROWS) for a, i, d in self.ACCS],
                    "match_local_account": [R.match_local_account(p, i, self.LOCALS, t) for p, i, t in self.PAS]}
        script = """
const R = require(process.argv[1]);
const d = JSON.parse(process.argv[2]);
const out = {
  has_product: d.CASES.has_product.map((c) => R.hasProduct(...c)),
  is_product_unavailable: d.CASES.is_product_unavailable.map((c) => R.isProductUnavailable(...c)),
  local_type_for: d.CASES.local_type_for.map((c) => R.localTypeFor(...c)),
  match_plaid_row: d.ACCS.map(([a, i, id]) => R.matchPlaidRow(a, i, id, d.ROWS)),
  match_local_account: d.PAS.map(([p, i, t]) => R.matchLocalAccount(p, i, d.LOCALS, t)),
};
console.log(JSON.stringify(out));
"""
        payload = json.dumps({"CASES": self.CASES, "ROWS": self.ROWS, "LOCALS": self.LOCALS, "ACCS": self.ACCS, "PAS": self.PAS})
        run = subprocess.run([NODE, "-e", script, str(ROOT / "static" / "plaid_rules.js"), payload], capture_output=True, text=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)
        js = json.loads(run.stdout)
        for k in py:
            self.assertEqual(js[k], py[k], f"{k}: JS and Python disagree")
        self.assertEqual(py["match_plaid_row"], [2, 1, None, 4, None, 2])
        self.assertEqual(py["match_local_account"], [10, None, 12, None, None])


@unittest.skipUnless(NODE, "node not installed")
class JsTwinRulesParityTests(unittest.TestCase):
    """The twin / ordering / adoption rules decide identically on desktop and phone."""

    def desc(self, **kw) -> dict:
        base = {"persistent_account_id": "", "name": "Roth IRA", "type": "investment", "subtype": "roth", "mask": "1111", "inst_name": "Test Brokerage", "inst_id": ""}
        return {**base, **kw}

    def test_python_and_js_agree(self):
        d = self.desc
        ts = [None, "", "2026-12-30T05:26:42Z", "2026-12-30T05:26:42.123Z", "2026-12-30T05:26:42+00:00", "garbage", " 2026-01-01T00:00:00Z "]
        health = [["active", ""], ["", ""], ["error", TX_CONSENT_MSG], ["error", "boom"], ["needs_relink", ""], ["replaced", ""]]
        same = [
            [d(), d()], [d(), d(name="Other")], [d(), d(mask="9999")], [d(mask=""), d(mask="")], [d(), d(inst_name="Elsewhere")],
            [d(), d(subtype="brokerage")], [d(), d(inst_name="TEST brokerage")], [d(persistent_account_id="P"), d(persistent_account_id="P", mask="x", name="y")],
            [d(persistent_account_id="P"), d(persistent_account_id="Q")], [d(inst_id="ins_1"), d(inst_id="ins_2", inst_name="Elsewhere")],
        ]
        keepers = [
            [{"key": 1, "linked": False, "healthy": True, "weight": 0, "synced": True, "linked_at": ""}, {"key": 2, "linked": True, "healthy": False, "weight": 0, "synced": False, "linked_at": ""}],
            [{"key": 1, "linked": True, "healthy": False, "weight": 9, "synced": True, "linked_at": ""}, {"key": 2, "linked": True, "healthy": True, "weight": 0, "synced": False, "linked_at": ""}],
            [{"key": 1, "linked": True, "healthy": True, "weight": 5, "synced": False, "linked_at": ""}, {"key": 2, "linked": True, "healthy": True, "weight": 50, "synced": False, "linked_at": ""}],
            [{"key": 1, "linked": False, "healthy": True, "weight": 0, "synced": True, "linked_at": PAST}, {"key": 2, "linked": False, "healthy": True, "weight": 0, "synced": True, "linked_at": FUTURE}],
            [{"key": 3, "linked": False, "healthy": True, "weight": 0, "synced": False, "linked_at": ""}, {"key": 7, "linked": False, "healthy": True, "weight": 0, "synced": False, "linked_at": ""}],
            [],
        ]
        takes = [
            [{"linked_at": PAST, "status": "active"}, {"linked_at": FUTURE, "status": "active"}, "bundle"],
            [{"linked_at": FUTURE, "status": "active"}, {"linked_at": PAST, "status": "active"}, "bundle"],
            [{"linked_at": "", "status": "active"}, {"linked_at": "", "status": "active"}, "bundle"],
            [{"linked_at": "", "status": "active"}, {"linked_at": FUTURE, "status": "active"}, "bundle"],
            [{"linked_at": FUTURE, "status": "active"}, {"linked_at": "", "status": "active"}, "bundle"],
            [{"linked_at": FUTURE, "status": "needs_relink"}, {"linked_at": "", "status": "active"}, "bundle"],
            [{"linked_at": FUTURE, "status": "needs_relink"}, {"linked_at": "", "status": "error"}, "bundle"],
            [{"linked_at": FUTURE, "status": "active"}, {"linked_at": PAST, "status": "active"}, "link"],
        ]
        tx = lambda i, ext, date="2026-12-01", amt=12.5, typ="expense", desc="Coffee Shop": {"id": i, "external_id": ext, "date": date, "amount": amt, "type": typ, "description": desc}
        adopt = [
            [tx(0, "n"), [tx(1, "o")], [], []],
            [tx(0, "n"), [tx(1, "o")], [1], []],
            [tx(0, "n"), [tx(1, "o")], [], ["o"]],
            [tx(0, "n"), [tx(1, "n")], [], []],
            [tx(0, "n"), [tx(1, "o", date="2026-12-02")], [], []],
            [tx(0, "n"), [tx(1, "o", amt=12.51)], [], []],
            [tx(0, "n"), [tx(1, "o", typ="income")], [], []],
            [tx(0, "n"), [tx(1, "o", desc="COFFEE  shop!")], [], []],
            [tx(0, "n"), [tx(1, "o"), tx(2, "p")], [1], []],
            [tx(0, "n"), [], [], []],
        ]
        py = {
            "clean_ts": [R.clean_ts(t) for t in ts],
            "healthy": [R.enrollment_healthy(*h) for h in health],
            "same": [R.same_real_account(a, b) for a, b in same],
            "keeper": [R.pick_keeper(k) for k in keepers],
            "takes": [R.may_take_over(o, i, v) for o, i, v in takes],
            "adopt": [R.find_adoptable(n, e, c, r) for n, e, c, r in adopt],
        }
        script = """
const R = require(process.argv[1]);
const d = JSON.parse(process.argv[2]);
console.log(JSON.stringify({
  clean_ts: d.ts.map((t) => R.cleanTs(t)),
  healthy: d.health.map((h) => R.enrollmentHealthy(...h)),
  same: d.same.map(([a, b]) => R.sameRealAccount(a, b)),
  keeper: d.keepers.map((k) => R.pickKeeper(k)),
  takes: d.takes.map(([o, i, v]) => R.mayTakeOver(o, i, v)),
  adopt: d.adopt.map(([n, e, c, r]) => R.findAdoptable(n, e, c, r)),
}));
"""
        payload = json.dumps({"ts": ts, "health": health, "same": same, "keepers": keepers, "takes": takes, "adopt": adopt})
        run = subprocess.run([NODE, "-e", script, str(ROOT / "static" / "plaid_rules.js"), payload], capture_output=True, text=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)
        js = json.loads(run.stdout)
        for k in py:
            self.assertEqual(js[k], py[k], f"{k}: JS and Python disagree")
        # and the answers are the ones we mean
        self.assertEqual(py["clean_ts"], ["", "", "2026-12-30T05:26:42Z", "", "", "", "2026-01-01T00:00:00Z"])
        self.assertEqual(py["healthy"], [True, True, True, False, False, False])
        self.assertEqual(py["same"], [True, False, False, False, False, False, True, True, False, False])  # last: two different institution ids are two banks
        self.assertEqual(py["keeper"], [2, 2, 2, 2, 7, None])
        self.assertEqual(py["takes"], [True, False, False, True, False, True, False, True])
        self.assertEqual(py["adopt"], [1, None, None, None, None, None, None, 1, 2, None])


def _js_function(src: str, header: str) -> str:
    """Source of `function <header>(...) { ... }` from app.js, found by brace matching."""
    i = src.index(header)
    j = src.index("{", src.index(")", i))
    depth = 0
    for k in range(j, len(src)):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return src[i:k + 1]
    raise AssertionError(f"unbalanced braces after {header}")


class MobileWiringTests(unittest.TestCase):
    """The phone must use the shared rules, not its own copy of the old behaviour."""

    SRC = (ROOT / "mobile" / "app.js").read_text(encoding="utf-8")

    def test_phone_uses_shared_plaid_rules(self):
        self.assertIn("window.LL_PLAIDRULES", self.SRC)
        self.assertIn("matchPlaidRow", self.SRC)
        self.assertIn("matchLocalAccount", self.SRC)

    def test_phone_transactions_sync_is_product_gated(self):
        body = _js_function(self.SRC, "async function syncMobilePlaidAll")
        self.assertIn('_mobileEnrAllows(enr, "transactions")', body)
        self.assertIn("isProductUnavailable", body)
        self.assertLess(body.index('_mobileEnrAllows(enr, "transactions")'), body.index('"/transactions/sync"'))

    def test_phone_holdings_sync_is_product_gated(self):
        self.assertIn('_mobileEnrAllows(enr, "investments")', _js_function(self.SRC, "async function syncMobilePlaidInvestments"))

    def test_phone_missing_accounts_match_before_creating(self):
        body = _js_function(self.SRC, "async function createMissingMobilePlaidAccounts")
        self.assertLess(body.index("matchLocalAccount"), body.index("nextId(accs)"))

    def test_phone_bundle_merge_goes_through_the_matcher_and_skips_replaced(self):
        body = _js_function(self.SRC, "function mergeMobilePlaidSyncBundle")
        self.assertIn("_mobilePlaceAccounts", body)
        self.assertIn('"replaced"', body)
        self.assertIn("ra.id", _js_function(self.SRC, "function _mobilePlaceAccounts"))  # reads the desktop spelling too

    def test_phone_folds_twin_rows_before_it_creates_accounts(self):
        body = _js_function(self.SRC, "async function createMissingMobilePlaidAccounts")
        self.assertLess(body.index("_mobileCollapseTwins"), body.index("nextId(accs)"))
        self.assertIn("_mobileCollapseTwins", _js_function(self.SRC, "async function syncMobilePlaidAll"))

    def test_phone_bundle_merge_is_age_aware(self):
        body = _js_function(self.SRC, "function mergeMobilePlaidSyncBundle")
        self.assertIn('"bundle"', body)
        self.assertIn("cleanTs", body)
        self.assertIn("mayTakeOver", _js_function(self.SRC, "function _mobilePlaceAccounts"))

    def test_phone_stamps_a_fresh_link(self):
        self.assertIn("linked_at: _mobileNowTs()", _js_function(self.SRC, "async function openMobilePlaidConnect"))

    def test_phone_adopts_history_only_for_a_new_item(self):
        body = _js_function(self.SRC, "async function syncMobilePlaidAll")
        self.assertIn("findAdoptable", body)
        self.assertLess(body.index("const freshItem = !cursor"), body.index("findAdoptable"))
        self.assertIn("_mobileLinkedWithin(enr.linked_at, 14)", _js_function(self.SRC, "async function syncMobilePlaidInvestments"))

    def test_shared_file_is_bundled_for_the_phone(self):
        self.assertIn("plaid_rules.js", (ROOT / "package_pwa.py").read_text(encoding="utf-8"))
        self.assertIn("plaid_rules.js", (ROOT / "mobile" / "index.html").read_text(encoding="utf-8"))
        self.assertIn("plaid_rules.js", (ROOT / "mobile" / "sw.js").read_text(encoding="utf-8"))


@unittest.skipUnless(NODE, "node not installed")
class MobileRelinkBehaviourTests(unittest.TestCase):
    """Run the phone's real _mobilePlaceAccounts (cut out of mobile/app.js) on a re-link."""

    def run_js(self, case: dict) -> dict:
        src = (ROOT / "mobile" / "app.js").read_text(encoding="utf-8")
        fn = _js_function(src, "function _mobilePlaceAccounts")
        script = """
const PLR = () => require(process.argv[1]);
const place = new Function("PLR", process.argv[2] + "; return _mobilePlaceAccounts;")(PLR);
const c = JSON.parse(process.argv[3]);
const relinked = place(c.enrs, c.enrs[c.target], c.plaid, c.via || "link");
console.log(JSON.stringify({ relinked, enrs: c.enrs }));
"""
        run = subprocess.run([NODE, "-e", script, str(ROOT / "static" / "plaid_rules.js"), fn, json.dumps(case)], capture_output=True, text=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)
        return json.loads(run.stdout)

    def old_enrollment(self) -> dict:
        return {"id": "pl_1", "institution_name": "Test Brokerage", "access_token": "tokOld", "item_id": "itemOld", "status": "active", "accounts": [
            {"account_id": "o1", "name": "Roth IRA", "type": "investment", "subtype": "roth", "last_four": "1111", "sync_enabled": True, "local_account_id": "7", "last_synced_at": "x"},
            {"account_id": "o2", "name": "Individual", "type": "investment", "subtype": "brokerage", "last_four": "2222", "sync_enabled": True, "local_account_id": "8", "last_synced_at": "x"},
        ]}

    def test_relink_takes_over_rows_and_keeps_local_accounts(self):
        new = {"id": "pl_2", "institution_name": "Test Brokerage", "access_token": "tokNew", "item_id": "itemNew", "status": "active", "accounts": []}
        plaid = [
            {"account_id": "n1", "name": "Roth IRA", "type": "investment", "subtype": "roth", "mask": "1111"},
            {"account_id": "n2", "name": "Individual", "type": "investment", "subtype": "brokerage", "mask": "2222"},
        ]
        out = self.run_js({"enrs": [self.old_enrollment(), new], "target": 1, "plaid": plaid})
        old, fresh = out["enrs"]
        self.assertEqual(out["relinked"], 2)
        self.assertEqual([(a["account_id"], a["local_account_id"]) for a in fresh["accounts"]], [("n1", "7"), ("n2", "8")])
        self.assertEqual((old["status"], old["accounts"]), ("replaced", []))

    def run_collapse(self, enrs: list) -> dict:
        src = (ROOT / "mobile" / "app.js").read_text(encoding="utf-8")
        fn = _js_function(src, "function _mobileCollapseTwins")
        script = """
const PLR = () => require(process.argv[1]);
const fold = new Function("PLR", process.argv[2] + "; return _mobileCollapseTwins;")(PLR);
const enrs = JSON.parse(process.argv[3]);
const removed = fold(enrs);
console.log(JSON.stringify({ removed, enrs }));
"""
        run = subprocess.run([NODE, "-e", script, str(ROOT / "static" / "plaid_rules.js"), fn, json.dumps(enrs)], capture_output=True, text=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)
        return json.loads(run.stdout)

    def bundle_case(self, linked_at, via: str = "bundle", old_status: str = "active") -> dict:
        old = self.old_enrollment()
        old["status"], old["linked_at"] = old_status, "2026-01-01T00:00:00Z"
        new = {"id": "pl_2", "institution_name": "Test Brokerage", "access_token": "tokNew", "item_id": "itemNew", "status": "active", "accounts": []}
        if linked_at is not None:
            new["linked_at"] = linked_at
        plaid = [{"account_id": "n1", "name": "Roth IRA", "type": "investment", "subtype": "roth", "mask": "1111"}]
        return self.run_js({"enrs": [old, new], "target": 1, "plaid": plaid, "via": via})

    def test_phone_bundle_only_takes_a_row_when_it_is_newer(self):
        newer = self.bundle_case("2026-06-01T00:00:00Z")
        self.assertEqual((newer["relinked"], newer["enrs"][0]["status"]), (1, "active"))  # the Roth row moved; the Individual row keeps the old Item alive
        self.assertEqual([a["account_id"] for a in newer["enrs"][1]["accounts"]], ["n1"])
        for linked_at in ("2025-01-01T00:00:00Z", None):  # older, and unknown (an old build)
            held = self.bundle_case(linked_at)
            self.assertEqual(held["relinked"], 0)
            self.assertEqual(held["enrs"][1]["accounts"], [])  # no twin row added either
            self.assertEqual(len(held["enrs"][0]["accounts"]), 2)
        # a fresh Link on this phone always wins, and an unknown-age bundle may replace a broken Item
        self.assertEqual(self.bundle_case(None, via="link")["relinked"], 1)
        self.assertEqual(self.bundle_case(None, old_status="needs_relink")["relinked"], 1)

    def test_phone_folds_twin_rows_and_marks_the_empty_item_replaced(self):
        def enr(i, status="active", linked=False, accounts=None):
            return {"id": f"pl_{i}", "institution_name": "Test Brokerage", "status": status, "accounts": accounts if accounts is not None else [
                {"account_id": f"a{i}", "name": "Roth IRA", "type": "investment", "subtype": "roth", "last_four": "1111", "local_account_id": "7" if linked else "", "last_synced_at": "x" if linked else ""}]}
        out = self.run_collapse([enr(1), enr(2, linked=True), enr(3)])
        self.assertEqual(out["removed"], 2)
        self.assertEqual([len(e["accounts"]) for e in out["enrs"]], [0, 1, 0])
        self.assertEqual([e["status"] for e in out["enrs"]], ["replaced", "active", "replaced"])
        self.assertEqual(out["enrs"][1]["accounts"][0]["local_account_id"], "7")  # the linked row is the keeper
        # two alike accounts inside one Item are different accounts
        alike = {"id": "pl_9", "institution_name": "Test CU", "status": "active", "accounts": [
            {"account_id": f"s{i}", "name": "Share Savings", "type": "depository", "subtype": "savings", "last_four": "7777"} for i in (1, 2)]}
        self.assertEqual(self.run_collapse([alike])["removed"], 0)
        # two different cards sharing a last four are not the same account
        card = lambda i, name: {"id": f"pl_{i}", "institution_name": "Test CU", "status": "active", "accounts": [{"account_id": f"c{i}", "name": name, "type": "credit", "subtype": "credit card", "last_four": "3333"}]}
        self.assertEqual(self.run_collapse([card(1, "Old Card"), card(2, "Travel Card")])["removed"], 0)

    def test_phone_does_not_copy_a_last_four_that_several_accounts_share(self):
        src = (ROOT / "mobile" / "app.js").read_text(encoding="utf-8")
        fn = _js_function(src, "function _mobileBackfillMasks")
        script = """
const PLR = () => require(process.argv[1]);
const accs = JSON.parse(process.argv[3]);
const fill = new Function("PLR", "tbl", process.argv[2] + "; return _mobileBackfillMasks;")(PLR, () => accs);
const enrs = JSON.parse(process.argv[4]);
console.log(JSON.stringify({ n: fill(enrs), accs }));
"""
        accs = [{"id": 1, "mask": ""}, {"id": 2, "mask": ""}, {"id": 3, "mask": ""}, {"id": 4, "mask": "9999"}]
        row = lambda aid, mask, lid: {"account_id": aid, "last_four": mask, "local_account_id": str(lid)}
        enrs = [{"institution_name": "Test CU", "accounts": [row("a", "7777", 1), row("b", "7777", 2), row("c", "8888", 3), row("d", "1111", 4)]}]
        run = subprocess.run([NODE, "-e", script, str(ROOT / "static" / "plaid_rules.js"), fn, json.dumps(accs), json.dumps(enrs)], capture_output=True, text=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)
        out = json.loads(run.stdout)
        self.assertEqual((out["n"], [a["mask"] for a in out["accs"]]), (1, ["", "", "8888", "9999"]))

    def test_new_bank_is_not_mistaken_for_an_old_one(self):
        new = {"id": "pl_2", "institution_name": "Other Bank", "access_token": "tokNew", "item_id": "itemNew", "status": "active", "accounts": []}
        plaid = [{"account_id": "n1", "name": "Roth IRA", "type": "investment", "subtype": "roth", "mask": "1111"}]
        out = self.run_js({"enrs": [self.old_enrollment(), new], "target": 1, "plaid": plaid})
        self.assertEqual(out["relinked"], 0)
        self.assertEqual(len(out["enrs"][0]["accounts"]), 2)
        self.assertEqual(out["enrs"][0]["status"], "active")

    def test_desktop_bundle_spelling_id_is_understood(self):
        new = {"id": "pl_2", "institution_name": "Test Brokerage", "access_token": "tokNew", "item_id": "itemNew", "status": "active", "accounts": []}
        plaid = [{"id": "d1", "name": "Roth IRA", "type": "investment", "subtype": "roth", "last_four": "1111", "sync_enabled": True}]
        out = self.run_js({"enrs": [self.old_enrollment(), new], "target": 1, "plaid": plaid})
        self.assertEqual([a["account_id"] for a in out["enrs"][1]["accounts"]], ["d1"])
        self.assertEqual(out["enrs"][1]["accounts"][0]["local_account_id"], "7")  # the existing link survives


if __name__ == "__main__":
    unittest.main()
