import unittest
from pathlib import Path

from whatsapp_ad_doctor.core import Campaign, Settings, analyze, judge, parse_csv, totals

S = Settings(target_cpa=800)
SAMPLE = Path(__file__).parent.parent / "examples" / "sample-campaigns.csv"


class TestParse(unittest.TestCase):
    def test_sample_csv_parses(self):
        campaigns = parse_csv(SAMPLE.read_text(encoding="utf-8"))
        self.assertEqual(len(campaigns), 5)
        self.assertEqual(campaigns[0].chats, 612)
        self.assertEqual(campaigns[0].orders, 74)

    def test_hand_kept_sheet_aliases_and_money_symbols(self):
        text = "Campaign,Spend,Chats,Orders\nTest,\"Rs 2,400\",40,3\n"
        (c,) = parse_csv(text)
        self.assertEqual(c.spend, 2400)
        self.assertEqual(c.cost_per_chat, 60)

    def test_total_row_is_skipped(self):
        text = "Campaign,Spend,Chats,Orders\nA,100,5,1\nTotal,100,5,1\n"
        self.assertEqual(len(parse_csv(text)), 1)

    def test_missing_spend_column_raises(self):
        with self.assertRaises(ValueError):
            parse_csv("Campaign,Chats\nA,5\n")


class TestVerdicts(unittest.TestCase):
    def test_scale_when_cpa_well_under_target(self):
        c = Campaign("A", spend=18400, chats=612, orders=74)
        self.assertEqual(judge(c, S).decision, "SCALE")

    def test_hold_when_inside_target_but_few_orders(self):
        c = Campaign("A", spend=1400, chats=30, orders=2)
        self.assertEqual(judge(c, S).decision, "HOLD")

    def test_kill_after_3x_target_with_no_orders_and_few_chats(self):
        c = Campaign("A", spend=2600, impressions=1000, clicks=50, chats=4, orders=0)
        self.assertEqual(judge(c, S).decision, "KILL")

    def test_fix_funnel_when_many_chats_no_orders(self):
        c = Campaign("A", spend=5200, chats=96, orders=0)
        self.assertEqual(judge(c, S).decision, "FIX FUNNEL")

    def test_fix_funnel_when_chat_to_order_leaks(self):
        c = Campaign("A", spend=9600, chats=203, orders=9)
        v = judge(c, S)
        self.assertEqual(v.decision, "FIX FUNNEL")
        self.assertIn("41 orders", v.money)

    def test_fix_creative_when_nobody_clicks(self):
        c = Campaign("A", spend=3400, impressions=29100, clicks=118, chats=6, orders=0)
        self.assertEqual(judge(c, S).decision, "FIX CREATIVE")

    def test_need_data_for_small_spend(self):
        c = Campaign("A", spend=450, chats=38, orders=0)
        self.assertEqual(judge(c, S).decision, "NEED DATA")

    def test_kill_when_cpa_far_above_target_and_proven(self):
        c = Campaign("A", spend=8000, chats=100, orders=4)  # CPA 2000, chat->order 4%
        # chat leak is flagged first only when CPA is merely above target;
        # at 2.5x target with 10x spend the campaign itself is the problem.
        self.assertEqual(judge(c, S).decision, "KILL")

    def test_frequency_flag(self):
        c = Campaign("A", spend=3400, impressions=29100, clicks=118,
                      chats=6, orders=0, frequency=3.6)
        self.assertTrue(any("Frequency" in f for f in judge(c, S).flags))

    def test_sample_report_covers_four_decisions(self):
        verdicts = analyze(parse_csv(SAMPLE.read_text(encoding="utf-8")), S)
        self.assertEqual(
            [v.decision for v in verdicts],
            ["SCALE", "FIX FUNNEL", "FIX FUNNEL", "FIX CREATIVE", "NEED DATA"],
        )


class TestTotals(unittest.TestCase):
    def test_totals(self):
        t = totals(parse_csv(SAMPLE.read_text(encoding="utf-8")))
        self.assertEqual(t["orders"], 83)
        self.assertAlmostEqual(t["blended_cpa"], 37050 / 83)


if __name__ == "__main__":
    unittest.main()
