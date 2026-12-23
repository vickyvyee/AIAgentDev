import unittest

import accounts


class AccountsTests(unittest.TestCase):
    def unique(self, name: str) -> str:
        return f"{name}_{len(accounts.list_accounts())}"

    def test_create_account_success(self) -> None:
        username = self.unique("alice")
        result = accounts.create_account(username)
        self.assertEqual(result["username"], username)
        self.assertIn(username, accounts.list_accounts())

    def test_create_account_duplicate(self) -> None:
        username = self.unique("bob")
        accounts.create_account(username)
        with self.assertRaises(ValueError) as cm:
            accounts.create_account(username)
        self.assertIn("already exists", str(cm.exception))

    def test_deposit_updates_balance(self) -> None:
        username = self.unique("carol")
        accounts.create_account(username)
        result = accounts.deposit(username, 1000)
        self.assertEqual(result["cash"], 1000)
        summary = accounts.get_asset_summary(username)
        self.assertEqual(summary["cash_balance"], 1000)

    def test_withdraw_reduces_balance(self) -> None:
        username = self.unique("dave")
        accounts.create_account(username)
        accounts.deposit(username, 1000)
        result = accounts.withdraw(username, 250)
        self.assertEqual(result["cash"], 750)
        summary = accounts.get_asset_summary(username)
        self.assertEqual(summary["cash_balance"], 750)

    def test_buy_stock_records_position_and_transaction(self) -> None:
        username = self.unique("erin")
        accounts.create_account(username)
        accounts.deposit(username, 1000)
        accounts.buy_stock(username, "AAPL", 2, 100)
        positions = accounts.get_positions(username)
        self.assertEqual(len(positions), 1)
        pos = positions[0]
        self.assertEqual(pos["symbol"], "AAPL")
        self.assertEqual(pos["quantity"], 2)
        txs = accounts.get_transactions(username)
        self.assertEqual(len(txs), 2)
        self.assertEqual(txs[-1]["type"], "buy")

    def test_sell_stock_updates_position_and_transaction(self) -> None:
        username = self.unique("frank")
        accounts.create_account(username)
        accounts.deposit(username, 1000)
        accounts.buy_stock(username, "AAPL", 4, 100)
        accounts.sell_stock(username, "AAPL", 1, 110)
        positions = accounts.get_positions(username)
        self.assertEqual(len(positions), 1)
        self.assertEqual(positions[0]["quantity"], 3)
        txs = accounts.get_transactions(username)
        self.assertEqual(txs[-1]["type"], "sell")

    def test_get_asset_summary_schema(self) -> None:
        username = self.unique("gina")
        accounts.create_account(username)
        accounts.deposit(username, 500)
        summary = accounts.get_asset_summary(username)
        for key in ["username", "total_assets", "cash_balance", "total_pnl", "total_pnl_pct"]:
            self.assertIn(key, summary)

    def test_get_positions_schema(self) -> None:
        username = self.unique("henry")
        accounts.create_account(username)
        accounts.deposit(username, 1000)
        accounts.buy_stock(username, "MSFT", 1, 200)
        positions = accounts.get_positions(username)
        self.assertIsInstance(positions, list)
        self.assertTrue(positions)
        row = positions[0]
        for key in ["symbol", "quantity", "avg_cost", "market_price", "market_value", "unrealized_pnl", "unrealized_pnl_pct"]:
            self.assertIn(key, row)

    def test_get_transactions_schema(self) -> None:
        username = self.unique("ivy")
        accounts.create_account(username)
        accounts.deposit(username, 100)
        txs = accounts.get_transactions(username)
        self.assertIsInstance(txs, list)
        self.assertTrue(txs)
        row = txs[0]
        for key in ["time", "type", "symbol", "quantity", "price", "amount", "balance_change", "note"]:
            self.assertIn(key, row)

    def test_invalid_withdraw_fails(self) -> None:
        username = self.unique("jack")
        accounts.create_account(username)
        accounts.deposit(username, 10)
        with self.assertRaises(ValueError) as cm:
            accounts.withdraw(username, 20)
        self.assertIn("insufficient", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
