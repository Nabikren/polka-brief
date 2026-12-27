"""Build a standalone GitHub Pages demo from an explicit list of public files."""
from pathlib import Path
import json
import shutil

from analysis_shop import bold_entities, report, summary


def build():
    dest = Path("site")
    dest.mkdir(exist_ok=True)
    (dest / ".nojekyll").touch()
    for source in ("analysis_shop.py", "web/ui.js", "web/browser.js", "data/shop.csv"):
        shutil.copyfile(source, dest / Path(source).name)
    raw = Path("data/shop.csv").read_text(encoding="utf-8-sig")
    rep = report(raw)
    rep["text"] = summary(rep)
    rep["entities"] = bold_entities(rep["text"])
    (dest / "sample.json").write_text(json.dumps(rep, ensure_ascii=False), encoding="utf8")
    page = Path("web/index.html").read_text(encoding="utf8")
    page = page.replace('src="/ui.js"', 'src="browser.js"></script><script src="ui.js"')
    page = page.replace('href="/shop.csv"', 'href="shop.csv"')
    page = page.replace("Сводка с Groq ↓", "К сводке ↓").replace("Отправить в Telegram ↗", "Поделиться в Telegram ↗")
    page = page.replace('<div id="notice"', '''<div style="padding:12px 0;line-height:1.6;color:var(--text);font-size:15px">
      Демо · CSV обрабатывается в браузере.
      <a href="https://github.com/Nabikren/polka-brief">Исходники на GitHub</a> · <a href="https://polka-brief-telegram.artful-aphid-6792.chatgpt.site/video">Видео 1:46</a> · <a href="https://t.me/polka_m_bot?start=demo">Бот</a>
    </div><div id="notice"''')
    (dest / "index.html").write_text(page, encoding="utf8")


if __name__ == "__main__":
    build()
