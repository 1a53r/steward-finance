import sqlite3
import unittest
from pathlib import Path
from core import parse_transactions, import_batch, simulate_payoff, money, safe_csv_text

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.conn=sqlite3.connect(":memory:")
        self.conn.executescript(Path("schema.sql").read_text())
        self.conn.execute("INSERT INTO accounts(name) VALUES ('Demo')")
        self.conn.commit()
    def tearDown(self):
        self.conn.close()
    def test_import_and_replay(self):
        batch=parse_transactions(b"Date,Amount,Merchant,Category\n2026-01-02,-12.30,Market,Groceries\n01/03/2026,125.00,Payday,Income\nbad,1,X,Other\n")
        self.assertEqual((len(batch.rows),batch.skipped),(2,1))
        self.assertEqual(import_batch(self.conn,1,batch),2)
        self.assertEqual(import_batch(self.conn,1,batch),0)
        self.assertAlmostEqual(self.conn.execute("SELECT sum(amount) FROM transactions").fetchone()[0],112.70)
    def test_invalid_and_mixed_csv(self):
        for raw in [b"bad,data\n1,2",b"Date,Amount,Merchant,Account\n2026-01-02,1,X,A\n2026-01-03,2,Y,B\n"]:
            with self.assertRaises(ValueError):
                parse_transactions(raw)
    def test_finite_amounts(self):
        for value in ["NaN","Infinity","1e100","bad"]:
            with self.assertRaises(ValueError):
                money(value)
        self.assertEqual(str(money("(1,000.99)")),"-1000.99")
    def test_invalid_account_atomic(self):
        batch=parse_transactions(b"Date,Amount,Merchant\n2026-01-01,2,X\n")
        with self.assertRaises(ValueError):
            import_batch(self.conn,9,batch)
        self.assertEqual(self.conn.execute("SELECT count(*) FROM imports").fetchone()[0],0)
    def test_debt_payoff_rollover(self):
        ds=[{"balance":100,"rate":0,"min_payment":20},{"balance":300,"rate":0,"min_payment":20}]
        result=simulate_payoff(ds,60,"Snowball")
        self.assertEqual(len(result),4)
        self.assertEqual(result[-1]["remaining_total"],0)
        self.assertEqual(sum(x["total_payment"] for x in result),400)
    def test_horizon_is_not_success(self):
        result=simulate_payoff([{"balance":100,"rate":30,"min_payment":0}],0,"Avalanche")
        self.assertEqual(len(result),600)
        self.assertGreater(result[-1]["remaining_total"],0)
    def test_formula_escape(self):
        self.assertTrue(safe_csv_text(" =HYPERLINK(1)").startswith("'"))
        self.assertEqual(safe_csv_text("Market"),"Market")

if __name__=="__main__":
    unittest.main()
