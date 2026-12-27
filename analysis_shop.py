"""Расчёты за последний полный день. Деньги внутри расчётов — в копейках."""

import csv
import io
import re
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation


def number(s, scale=1):
    x = Decimal(s.replace(",", ".").strip())
    if (
        not x.is_finite()
        or not 0 <= x <= 10**10
        or x.as_tuple().exponent < (-2 if scale == 100 else 0)
    ):
        raise ValueError
    return int(x * scale)


def parse(raw):
    if len(raw) > 500000:
        raise ValueError("Файл больше 500 КБ")
    raw = raw.strip().lstrip("\ufeff")
    reader = csv.DictReader(
        io.StringIO(raw), delimiter=";" if ";" in raw.split("\n")[0] else ","
    )
    fields = reader.fieldnames or []
    required = {"date", "sku", "orders", "revenue", "ads", "stock"}
    if required - set(fields) or len(set(fields)) != len(fields):
        raise ValueError(
            "Проверьте заголовки. Нужны date, sku, orders, revenue, ads, stock без повторов."
        )
    groups = defaultdict(dict)
    dates = set()
    for row in reader:
        try:
            if None in row or None in row.values():
                raise ValueError
            day = date.fromisoformat(row["date"])
            sku = row["sku"].strip()
            name = row.get("name", "").strip() or sku
            if (
                not sku
                or len(sku) > 40
                or len(name) > 80
                or not (name + sku).isprintable()
            ):
                raise ValueError
            if day in groups[sku]:
                raise ValueError
            r = {"sku": sku, "name": name}
            for k in ("orders", "stock", "revenue", "ads"):
                r[k] = number(row[k], 100 if k in ("revenue", "ads") else 1)
            for k in ("days_to_delivery", "returns", "delivered"):
                r[k] = number(row[k]) if row.get(k) else None
            if (
                r["days_to_delivery"] is not None
                and not 1 <= r["days_to_delivery"] <= 365
            ):
                raise ValueError
            if (r["returns"] is None) != (r["delivered"] is None) or (
                r["returns"] or 0
            ) > (r["delivered"] or 0):
                raise ValueError
            groups[sku][day] = r
            dates.add(day)
        except (InvalidOperation, ValueError, AttributeError):
            raise ValueError(
                f"Строка {reader.line_num}: проверьте числа, дату, SKU и повторы."
            )
    days = sorted(dates)
    if not 2 <= len(days) <= 3 or (days[-1] - days[0]).days != len(days) - 1:
        raise ValueError("Нужны 2 или 3 последовательных дня.")
    if any(set(data) != dates for data in groups.values()):
        raise ValueError("Для каждого SKU нужна запись на каждый день.")
    return days, [[g[d] for d in days] for g in groups.values()]


def rub(cents):
    return (
        f"{cents / 100:,.2f}".replace(",", " ")
        .rstrip("0")
        .rstrip(".")
        .replace(".", ",")
        + " ₽"
    )


def pct(x):
    return (
        f"{x:.2f}".rstrip("0").rstrip(".").replace(".", ",") + "%"
        if x is not None
        else "—"
    )


def evaluate(series, goal=15, delay=None):
    r = series[-1].copy()
    qty, stock, revenue, ads = (r[k] for k in ("orders", "stock", "revenue", "ads"))
    days = delay or r["days_to_delivery"]
    known = [x for x in series if x["stock"] or x["orders"]]
    n = len(known)
    total = sum(x["orders"] for x in known)
    cover = stock * n / total if total else None
    gap = max(0, (total * days + n - 1) // n - stock) if days and total else None
    risk = round(gap * sum(x["revenue"] for x in known) / total) if gap else 0
    ratio = ads * 100 / revenue if revenue else None
    excess = max(0, ads - round(revenue * goal / 100))
    prev = series[:-1]
    base = sum(x["orders"] for x in prev) / len(prev) if prev else 0
    issues = {}
    if not stock:
        issues["out"] = "Нет в наличии"
    if gap:
        issues["gap"] = f"До поставки через {days} дн. не хватит ≈ {gap} шт."
    elif stock and not days and cover is not None and cover < 7:
        issues["low"] = f"Запас на {cover:.1f} дн., дата поставки неизвестна"
    if stock and (cover is not None and cover > 60 or n >= 2 and not total):
        issues["slow"] = (
            f"Запас на {cover:.0f} дн."
            if total
            else "Есть остаток, заказов за период нет"
        )
    if ads and not revenue:
        issues["empty"] = f"Реклама {rub(ads)} при нулевой выручке"
    elif ads * 100 > revenue * goal:
        issues["ads"] = f"ДРР {pct(ratio)} при цели {goal}%, выше на {rub(excess)}"
    if stock and base >= 5 and qty * 10 <= base * 7 and all(x["stock"] for x in prev):
        issues["drop"] = (
            f"Заказы −{pct((1 - qty / base) * 100)} ({qty} против {base:g})"
        )
    if (r["delivered"] or 0) >= 10 and r["returns"] * 100 > 20 * r["delivered"]:
        issues["returns"] = f"Возвраты {r['returns']} из {r['delivered']}"
    if issues.keys() & {"out", "gap", "low"}:
        actions = [
            "Уточните ближайшую поставку.",
            "Проверьте возможность перемещения с другого склада.",
        ]
        if ads:
            actions = [s + " Проверьте лимит рекламы до пополнения." for s in actions]
        if gap:
            actions.reverse()
    elif issues.keys() & {"ads", "empty"}:
        actions = [
            "Проверьте ставки и заказы по кампании.",
            "Сверьте расходы с отчётом по рекламе.",
        ]
    elif "returns" in issues:
        actions = ["Проверьте причины возвратов и описание товара."]
    elif "drop" in issues:
        actions = [
            "Проверьте цену и сроки акции.",
            "Сравните позиции карточки с предыдущими днями.",
        ]
    elif "slow" in issues:
        actions = ["Сверьте спрос за месяц перед новой закупкой."]
    else:
        actions = []
    return dict(
        r,
        days=days,
        goal=goal,
        total=total,
        n=n,
        cover=cover,
        gap=gap,
        risk=risk,
        ratio=ratio,
        excess=excess,
        issues=issues,
        actions=actions,
    )


def report(raw, previous=None, overrides=None):
    dates, groups = parse(raw)
    rows = []
    for series in groups:
        sku = series[0]["sku"]
        options = (overrides or {}).get(sku, {})
        goal, delay = options.get("goal", 15), options.get("days")
        if (
            type(goal) != int
            or not 1 <= goal <= 100
            or delay is not None
            and (type(delay) != int or not 1 <= delay <= 365)
        ):
            raise ValueError("Проверьте параметры сценария.")
        r = evaluate(series, goal, delay)
        prior = previous.get(sku) if previous else None
        if prior is None:
            prior = {}
            for i in range(1, len(series)):
                old = evaluate(series[:i])["issues"]
                prior = {k: prior.get(k, 0) + 1 for k in old}
        r["streak"] = {k: prior.get(k, 0) + 1 for k in r["issues"]}
        r["resolved"] = sorted(set(prior) - set(r["issues"]))
        rows.append(r)

    def priority(r):
        keys = r["issues"].keys()
        return (
            not bool(keys & {"out", "gap", "low"}),
            -r["risk"],
            not bool(keys & {"empty", "ads"}),
            -r["excess"],
            not bool(keys),
            r["sku"],
        )

    rows.sort(key=priority)
    totals = {k: sum(x[k] for x in rows) for k in ("orders", "revenue", "ads")}
    totals["ratio"] = (
        totals["ads"] * 100 / totals["revenue"] if totals["revenue"] else None
    )
    return {
        "day": dates[-1].isoformat(),
        "morning": (dates[-1] + timedelta(days=1)).isoformat(),
        "rows": rows,
        "totals": totals,
        "scenario": bool(overrides),
    }


ICONS = {
    "out": "🔴",
    "gap": "📦",
    "low": "📦",
    "slow": "📦",
    "ads": "📣",
    "empty": "📣",
    "drop": "📉",
    "returns": "↩️",
}


def summary(rep, choices=None):
    t = rep["totals"]
    day = date.fromisoformat(rep["day"]).strftime("%d.%m.%Y")
    lines = [
        "☀️ Полка · " + day + (" · сценарий" if rep["scenario"] else ""),
        f"Выручка {rub(t['revenue'])} · заказов {t['orders']} · ДРР {pct(t['ratio'])}",
    ]
    active = [r for r in rep["rows"] if r["issues"]]
    for i, r in enumerate(active[:3]):
        icon = ICONS[next(iter(r["issues"]))]
        lines.extend(["", f"{icon} {r['name']}"])
        for key, fact in r["issues"].items():
            streak = r["streak"][key]
            if key == "ads":
                fact = f"ДРР {pct(r['ratio'])} при цели {r['goal']}%. Превышение — {rub(r['excess'])}"
            if key == "gap":
                fact = f"До поставки через {r['days']} дн. не хватит ≈ {r['gap']} шт."
            lines.append(fact + (f" · {streak}-й день подряд" if streak > 1 else ""))
        if r["risk"]:
            lines.append("Выручка под риском ≈ " + rub(r["risk"]))
        lines.append("→ " + r["actions"][choices[i] if choices else 0])
    if not active:
        lines.append("✅ Отклонений по заданным правилам нет.")
    elif len(active) > 3:
        lines.extend(["", f"Ещё товаров с сигналами: {len(active) - 3}."])
    resolved = sum(len(r["resolved"]) for r in rep["rows"])
    if resolved:
        lines.append(f"✅ Снято сигналов: {resolved}.")
    return "\n".join(lines)


def bold_entities(text):
    """Telegram and JavaScript use UTF-16 offsets, including for emoji."""

    def units(s):
        return len(s.encode("utf-16-le")) // 2

    result = []
    offset = 0
    for line in text.splitlines(keepends=True):
        heading = line.startswith(("☀️ ", *(icon + " " for icon in ICONS.values())))
        pattern = (
            r"(?<= ).+"
            if heading
            else r"−?\d+(?: \d{3})*(?:,\d+)?(?: ₽|%| шт\.)|(?<=заказов )\d+"
        )
        for match in re.finditer(pattern, line):
            result.append(
                {
                    "type": "bold",
                    "offset": offset + units(line[: match.start()]),
                    "length": units(match.group()),
                }
            )
        offset += units(line)
    return result
