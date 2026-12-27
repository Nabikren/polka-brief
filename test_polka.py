import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from analysis_shop import bold_entities, parse, report, summary
from app import ROOT, analyze, choose, save, telegram

RAW = (ROOT / "data/shop.csv").read_text(encoding="utf-8-sig")
CFG = {"GROQ_MODEL": "test", "GROQ_API_KEY": "test"}
HEADER = "date,sku,orders,revenue,ads,stock\n"


class ShopTests(unittest.TestCase):
    def test_sample(self):
        rep = report(RAW)
        self.assertEqual(len(rep["rows"]), 12)
        self.assertEqual(rep["totals"]["revenue"], 4712000)
        self.assertEqual(rep["totals"]["orders"], 54)
        first, second, third = rep["rows"][:3]
        self.assertEqual(
            (first["gap"], first["risk"], first["cover"]), (19, 1330000, 1.5)
        )
        self.assertEqual(second["excess"], 8400)
        self.assertIn("40%", third["issues"]["drop"])

    def test_telegram_format(self):
        text = summary(report(RAW)).replace("Кухонный секатор", "Секатор ✂️ <A&B> 🧰")
        encoded = text.encode("utf-16-le")
        bold = []
        for entity in bold_entities(text):
            start = entity["offset"] * 2
            bold.append(
                encoded[start : start + entity["length"] * 2].decode("utf-16-le")
            )
        for value in (
            "47 120 ₽",
            "54",
            "10,76%",
            "Секатор ✂️ <A&B> 🧰",
            "19 шт.",
            "13 300 ₽",
            "22%",
            "84 ₽",
            "−40%",
        ):
            self.assertIn(value, bold)

    def test_scenario(self):
        rep = report(RAW, overrides={"KT-001": {"days": 1}, "KT-005": {"goal": 22}})
        self.assertNotIn("секатор", summary(rep))
        self.assertNotIn("Чеснокодавка", summary(rep))
        with self.assertRaises(ValueError):
            save(rep)

    def test_invalid_csv(self):
        for raw in [
            RAW + RAW.splitlines()[1],
            RAW.replace(",4200,", ",-1,"),
            RAW.replace("2026-10-06", "2026-10-09"),
            RAW.replace(",4200,", ",NaN,"),
            "",
        ]:
            with self.assertRaises(ValueError):
                parse(raw)

    def test_out_of_stock(self):
        rep = report(HEADER + "2026-01-01,x,10,900,0,10\n2026-01-02,x,0,0,200,0")
        x = rep["rows"][0]
        self.assertEqual(set(x["issues"]), {"out", "empty"})
        self.assertIsNone(x["ratio"])
        self.assertIn("поставку", summary(rep))

    def test_quiet(self):
        rep = report(HEADER + "2026-01-01,x,2,100,15,20\n2026-01-02,x,2,100,15,18")
        self.assertIn("нет.", summary(rep))
        self.assertIsNone(choose(rep, CFG)[0])

    def test_returns(self):
        rep = report(
            HEADER.strip()
            + ",returns,delivered\n2026-01-01,x,0,0,0,20,0,0\n2026-01-02,x,0,0,0,20,4,12"
        )
        self.assertEqual(set(rep["rows"][0]["issues"]), {"returns", "slow"})

    def test_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            prior = analyze("\n".join(RAW.splitlines()[:25]), {}, folder)
            save(prior, folder)
            now = analyze(RAW, {}, folder)
            self.assertEqual(now["rows"][1]["streak"]["ads"], 3)
            save(now, folder)
            self.assertEqual(now, analyze(RAW, {}, folder))
            changed = analyze(RAW.replace(",1200,264,42,", ",1200,0,42,"), {}, folder)
            self.assertIn(
                "ads",
                next(x for x in changed["rows"] if x["sku"] == "KT-005")["resolved"],
            )

    @patch("app.post")
    def test_ai(self, post):
        rep = report(RAW)
        for value in [[1, 0, 1], [9], [True, 0, 1], [0, 0, -1], "ошибка"]:
            post.return_value = {
                "choices": [{"message": {"content": json.dumps({"choices": value})}}]
            }
            indexes, _ = choose(rep, CFG)
            self.assertEqual(
                indexes, value if value == [1, 0, 1] and type(value[0]) == int else None
            )
            self.assertIn("13 300", summary(rep, indexes))
        post.side_effect = TimeoutError
        self.assertIsNone(choose(rep, CFG)[0])

    @patch("app.post")
    def test_delivery(self, post):
        post.return_value = {"ok": True, "result": {"message_id": 1}}
        body = {"text": summary(report(RAW)), "chat_id": "42"}
        telegram({"TELEGRAM_BOT_TOKEN": "test"}, "sendMessage", body)
        self.assertEqual(post.call_args.args[1], body)
        post.side_effect = TimeoutError
        with self.assertRaises(ValueError):
            telegram({"TELEGRAM_BOT_TOKEN": "test"}, "sendMessage", body)
