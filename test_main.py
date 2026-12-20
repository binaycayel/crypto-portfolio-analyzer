import unittest
from main import Holding, analyze, rebalance_plan

class TestPortfolio(unittest.TestCase):
    def setUp(self):
        self.holdings=[Holding("BTC",1,40000,60000),Holding("ETH",10,2000,3000)]
    def test_totals_and_pnl(self):
        r=analyze(self.holdings)
        self.assertEqual(r["total_value"],90000)
        self.assertEqual(r["unrealized_pnl"],30000)
        self.assertAlmostEqual(r["unrealized_pnl_pct"],50.0)
    def test_weights_sum_100(self):
        r=analyze(self.holdings)
        self.assertAlmostEqual(sum(p["weight_pct"] for p in r["positions"]),100.0,places=1)
    def test_hhi_single_asset(self):
        r=analyze([Holding("BTC",1,100,100)])
        self.assertEqual(r["concentration"]["hhi"],1.0)
        self.assertEqual(r["concentration"]["level"],"very high")
    def test_rebalance_deltas_sum_zero(self):
        plan=rebalance_plan(self.holdings,{"BTC":0.5,"ETH":0.5},90000)
        self.assertAlmostEqual(sum(p["delta_value"] for p in plan),0.0,places=2)
        btc=[p for p in plan if p["symbol"]=="BTC"][0]
        self.assertEqual(btc["action"],"sell")
    def test_rebalance_new_asset(self):
        plan=rebalance_plan(self.holdings,{"BTC":0.5,"SOL":0.5},90000)
        sol=[p for p in plan if p["symbol"]=="SOL"][0]
        self.assertEqual(sol["action"],"buy")
        self.assertIsNone(sol["delta_quantity"])

if __name__=="__main__":
    unittest.main()
