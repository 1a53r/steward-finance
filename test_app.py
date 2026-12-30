"""Streamlit smoke checks; the test database is isolated from any user ledger."""
import shutil
import tempfile
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


class AppTests(unittest.TestCase):
    def test_navigation_and_synthetic_transaction(self):
        root = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            for name in ("app.py", "core.py", "schema.sql"):
                shutil.copyfile(root / name, temp / name)
            app = AppTest.from_file(str(temp / "app.py"), default_timeout=30).run()
            self.assertFalse(app.exception)
            for section in ("Accounts", "Transactions", "Bills", "Debts & Payoff", "Settings"):
                app.sidebar.selectbox[0].set_value(section).run()
                self.assertFalse(app.exception, section)
            app.sidebar.selectbox[0].set_value("Accounts").run()
            app.text_input[0].set_value("Synthetic checking")
            app.number_input[0].set_value(100)
            app.button[0].click().run()
            self.assertFalse(app.exception)
            app.sidebar.selectbox[0].set_value("Transactions").run()
            self.assertFalse(app.exception)
            app.number_input[0].set_value(-20)
            app.text_input[0].set_value("Groceries")
            app.text_input[1].set_value("Synthetic purchase")
            app.button[0].click().run()
            self.assertFalse(app.exception)
            app.sidebar.selectbox[0].set_value("Overview").run()
            self.assertFalse(app.exception)
            import sqlite3
            with sqlite3.connect(temp / "data" / "steward_finance.db") as conn:
                self.assertEqual(conn.execute("SELECT sum(amount) FROM transactions").fetchone()[0], -20)

if __name__ == "__main__":
    unittest.main()
