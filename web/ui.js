const demo = typeof browserRequest === "function";
const $ = (id) => document.getElementById(id);
const f = (n) => n.toLocaleString("ru-RU", { maximumFractionDigits: 2 });
const cash = (n) => f(n / 100) + " ₽";
const pct = (n) => (n == null ? "—" : f(n) + "%");
const names = {
  out: "нет товара",
  gap: "дефицит",
  low: "мало запаса",
  slow: "избыток",
  ads: "ДРР",
  empty: "реклама без выручки",
  drop: "спад",
  returns: "возвраты",
};
let raw = "",
  changes = {},
  rep,
  version = 0,
  base;
function add(parent, tag, text) {
  const el = document.createElement(tag);
  el.textContent = text;
  parent.append(el);
  return el;
}
async function request(path, body) {
  if (demo) return browserRequest(path, body);
  const res = await fetch("/" + path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) throw Error(data.error || "Ошибка запроса");
  return data;
}
function populate(id, rows, chosen) {
  $(id).replaceChildren();
  for (const r of rows)
    add($(id), "option", r.name + " · " + r.sku).value = r.sku;
  $(id).value = chosen.sku;
}
function offset(n) {
  const d = new Date(rep.morning + "T00:00:00Z");
  d.setUTCDate(d.getUTCDate() + n);
  return d.toLocaleDateString("ru", {
    day: "2-digit",
    month: "2-digit",
    timeZone: "UTC",
  });
}
function highlight(el, text) {
  el.replaceChildren();
  const parts = text.split(
    /(−?\d+(?:[ \u00a0\u202f]\d{3})*(?:,\d+)?(?: ₽|%| шт\.| дн\.))/g,
  );
  parts.forEach((part, i) =>
    i % 2 ? add(el, "strong", part) : el.append(part),
  );
}

const icons = [
  "M5 17V4h7a5 5 0 0 1 0 10H2M2 18h12M5 17v4",
  "M4 7h16l1 14H3L4 7ZM8 10V6a4 4 0 0 1 8 0v4",
  "M3 9h5l11-5v16L8 15H3ZM8 9v6M5 15l2 6h4l-2-6",
  "M5 19 19 5M10 7a3 3 0 1 1-6 0 3 3 0 1 1 6 0M20 17a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
];
function detail() {
  const r = rep.rows.find((x) => x.sku === $("sku").value);
  const a = rep.rows.find((x) => x.sku === $("adsSku").value);
  const d = r.days || 7,
    span = Math.max(6, d + 1);
  $("days").max = Math.max(60, d);
  $("days").value = d;
  $("goal").value = a.goal;
  $("when").textContent = r.days ? d + " дн." : "Нет даты";
  $("arrival").textContent = r.days ? "Поставка " + offset(d) : "Укажите срок";
  $("cover").textContent =
    r.stock +
    " шт. · " +
    (r.cover == null ? "нет оценки" : "на " + f(r.cover) + " дн.");
  $("ticks").replaceChildren();
  for (let i = 0; i <= 6; i++) {
    const day = Math.round((span * i) / 6);
    const tick = add(
      $("ticks"),
      "span",
      span > 25 ? "+" + day : offset(day).slice(0, 2),
    );
    if (day === r.days) tick.className = "arrival";
  }
  const filled = Math.min(r.cover ?? 0, r.days ?? span);
  $("bar").replaceChildren();
  add($("bar"), "i", "").style.width = (100 * filled) / span + "%";
  add($("bar"), "strong", "").style.width =
    (r.gap ? (100 * (d - filled)) / span : 0) + "%";
  add($("bar"), "em", "").style.borderLeftWidth =
    r.days && r.cover != null ? "5px" : "0";
  $("stock").textContent =
    [r.issues.out, r.issues.gap, r.issues.low, r.issues.slow]
      .filter(Boolean)
      .join(" · ") ||
    (!r.days
      ? "Срок поставки неизвестен"
      : r.cover == null
        ? "Нет данных о спросе"
        : "Запаса хватит до поставки");
  highlight($("stock"), $("stock").textContent);
  highlight($("risk"), r.risk ? "Выручка под риском ≈ " + cash(r.risk) : "");
  $("action").textContent = ["out", "gap", "low", "slow"].some(
    (k) => r.issues[k],
  )
    ? r.actions[r.selected || 0]
    : "";
  $("math").textContent =
    r.total +
    " заказов за " +
    r.n +
    " дн. Дефицит — спрос до поставки с округлением вверх минус остаток, минимум ноль. Оценка выручки под риском — дефицит × средняя выручка за заказ. Предполагаем стабильный спрос и одну штуку в заказе.";
  $("target").textContent = a.goal + "%";
  $("ad").textContent =
    a.issues.empty ||
    a.issues.ads ||
    (a.revenue
      ? "ДРР " + pct(a.ratio) + " в пределах цели."
      : "Нет выручки и расходов.");
  highlight($("ad"), $("ad").textContent);
  $("details").textContent =
    cash(a.ads) +
    " рекламы при выручке " +
    cash(a.revenue) +
    ". Ориентир — " +
    cash(Math.round((a.revenue * a.goal) / 100)) +
    ". Превышение не равно гарантированной экономии.";
}
function render(init) {
  const rows = rep.rows,
    t = rep.totals;
  if (init) {
    populate("sku", rows, rows[0]);
    populate(
      "adsSku",
      rows,
      rows.find((x) => x.issues.ads || x.issues.empty) || rows[0],
    );
  }
  $("day").textContent = "ЗА " + rep.day.split("-").reverse().join(".");
  $("stats").replaceChildren();
  for (const [v, k] of [
    [cash(t.revenue), "Выручка"],
    [t.orders, "Заказы"],
    [cash(t.ads), "Реклама"],
    [pct(t.ratio), "Доля рекламы"],
  ]) {
    const div = add($("stats"), "div", "");
    add(div, "b", v);
    const title = add(div, "small", "");
    const icon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    icon.setAttribute("viewBox", "0 0 24 24");
    icon.setAttribute("width", "19");
    icon.setAttribute("height", "19");
    icon.setAttribute("aria-hidden", "true");
    const path = document.createElementNS(icon.namespaceURI, "path");
    path.setAttribute("d", icons[$("stats").childElementCount - 1]);
    path.setAttribute("fill", "none");
    path.setAttribute("stroke", "currentColor");
    path.setAttribute("stroke-width", "1.9");
    path.setAttribute("stroke-linecap", "round");
    icon.append(path);
    title.append(icon, k);
  }
  detail();
  $("demand").replaceChildren();
  const x = rows.find(
    (x) => x.issues.drop || x.issues.returns || x.issues.slow,
  );
  if (x) {
    const title = add($("demand"), "div", x.name);
    title.className = "item";
    const signal = add($("demand"), "p", "");
    signal.className = "signal";
    highlight(signal, x.issues.drop || x.issues.returns || x.issues.slow);
    add($("demand"), "p", x.actions[x.selected || 0]);
  } else add($("demand"), "p", "Заметного снижения заказов нет.");
  $("history").replaceChildren();
  $("list").replaceChildren();
  for (const r of rows) {
    const tr = add($("list"), "tr", "");
    for (const v of [
      r.name,
      r.orders,
      cash(r.revenue),
      cash(r.ads),
      pct(r.ratio),
      r.stock,
      Object.values(r.issues).join(" · ") || "—",
    ])
      add(tr, "td", v);
    add(tr.firstChild, "small", r.sku);
    for (const [k, n] of Object.entries(r.streak))
      add(
        $("history"),
        "p",
        r.name +
          " · " +
          names[k] +
          " · " +
          (n === 1 ? "новый" : n + " дн. подряд"),
      );
    for (const k of r.resolved)
      add($("history"), "p", r.name + " · " + names[k] + " · снят");
  }
  if (!$("history").childElementCount) add($("history"), "p", "Сигналов нет.");
  $("count").textContent =
    "Все товары (" +
    rows.length +
    ") · требуют внимания " +
    rows.filter((r) => r.actions.length).length;
  const preview = $("summary");
  preview.replaceChildren();
  let start = 0;
  for (const { offset, length } of rep.entities || []) {
    preview.append(rep.text.slice(start, offset));
    add(preview, "strong", rep.text.slice(offset, offset + length));
    start = offset + length;
  }
  preview.append(rep.text.slice(start));
  $("mode").textContent =
    (rep.status || "Расчёт по правилам") +
    (rep.ready ? "" : " · Telegram не настроен");
  $("state").textContent = rep.scenario ? "Сценарий" : "Данные CSV";
  $("save").disabled = rep.scenario;
  $("send").disabled = !rep.ready;
}
async function load(
  source = raw,
  options = changes,
  path = "preview",
  filename = "",
) {
  const seq = ++version;
  $("notice").textContent = "";
  $("result").textContent = "";
  $("state").textContent = path === "ai" ? "Выбор действий…" : "Расчёт…";
  $("send").disabled = true;
  try {
    const response = await request(path, { raw: source, changes: options });
    if (seq !== version) return;
    raw = source;
    rep = response;
    changes = options;
    pending = options;
    if (filename) {
      $("file").textContent = filename;
      base = rep;
    }
    render(Boolean(filename));
    if (filename && !tourChecked) firstVisit();
    if (path === "ai") $("messages").scrollIntoView();
    if (path === "save")
      $("result").textContent = demo
        ? "История сигналов сохранена в браузере"
        : "День сохранён в reports/" + rep.day + ".json";
  } catch (e) {
    if (seq !== version) return;
    $("notice").textContent =
      e.message + (rep ? " Показан предыдущий расчёт." : "");
    if (rep) render(false);
    scrollTo(0, 0);
  }
}
$("csv").onchange = async (e) => {
  const file = e.target.files[0];
  if (file) await load(await file.text(), {}, "preview", file.name);
  e.target.value = "";
};
$("upload").onclick = () => $("csv").click();
$("sample").onclick = async () =>
  load(
    demo ? await sampleCSV : await (await fetch("/shop.csv")).text(),
    {},
    "preview",
    "shop.csv",
  );
for (const id of ["sku", "adsSku"]) $(id).onchange = detail;
let pending = {};
for (const [key, select] of [
  ["days", "sku"],
  ["goal", "adsSku"],
]) {
  $(key).oninput = () => {
    const sku = $(select).value;
    const next = structuredClone(pending);
    const v = Number($(key).value);
    const opt = { ...(Object.hasOwn(next, sku) ? next[sku] : {}), [key]: v };
    if (base.rows.find((x) => x.sku === sku)[key] === v) delete opt[key];
    pending = { ...next, [sku]: opt };
    if (!Object.keys(opt).length) delete pending[sku];
    load(raw, pending);
  };
}
$("reset").onclick = () => load(raw, {});
$("generate").onclick = () =>
  demo ? $("messages").scrollIntoView() : load(raw, changes, "ai");
$("save").onclick = () => load(raw, changes, "save");
$("all").onclick = () => {
  $("goods").open = true;
  $("goods").scrollIntoView();
};
$("copy").onclick = async () => {
  await navigator.clipboard.writeText(rep.text);
  $("result").textContent = "Скопировано";
};
$("send").onclick = async () => {
  if (demo) {
    if (!confirm("Передать показанный текст в Telegram для выбора получателя?"))
      return;
    const link = new URL("https://t.me/share/url");
    link.searchParams.set("url", location.origin + location.pathname);
    link.searchParams.set("text", rep.text);
    window.open(link, "_blank", "noopener,noreferrer");
    return;
  }
  if (!confirm("Отправить показанную сводку в настроенный чат Telegram?"))
    return;
  $("send").disabled = true;
  try {
    const sent = await request("send", { text: rep.text });
    $("result").textContent = sent.verified
      ? "✓ Telegram подтвердил отправку · @" + sent.bot + " · сообщение №" + sent.number + " · текст совпадает"
      : "Telegram принял сообщение. Проверьте текст в чате.";
    $("result").scrollIntoView({block:"nearest"});
  } catch (e) {
    $("result").textContent = e.message;
  } finally {
    $("send").disabled = false;
  }
};

const steps = [
  [
    "upload",
    "Начните с таблицы",
    "Кнопка «Пример» открывает данные 12 товаров. Чтобы проверить свой магазин, загрузите CSV за два или три полных дня.",
  ],
  [
    "stats",
    "Итоги за последний день",
    "Слева направо — выручка, заказы, расходы на рекламу и её доля в выручке (ДРР). Ниже видно, какие товары требуют внимания.",
  ],
  [
    "forecast",
    "Хватит ли запасов?",
    "Штриховка показывает дни без товара до поставки. Измените срок ползунком, чтобы проверить другой сценарий. Исходный CSV останется прежним.",
  ],
  [
    "campaign",
    "Проверьте расходы на рекламу",
    "Выберите товар и задайте целевую ДРР. Если расходы выше цели, здесь появится разница в рублях.",
  ],
  [
    "generate",
    "Подготовьте сводку",
    demo
      ? "Переход к сводке по трём приоритетным товарам. В локальной версии Groq помогает выбрать действия."
      : "Кнопка предложит Groq выбрать действия для трёх приоритетных товаров. Без AI останется готовая сводка по правилам.",
  ],
  [
    "delivery",
    "Проверьте текст перед отправкой",
    demo
      ? "Сохраните историю в браузере или поделитесь текстом. Чат вы выберете в Telegram."
      : "Сохраните день для сравнения или отправьте сводку в Telegram. Перед отправкой появится запрос подтверждения.",
  ],
];
const tour = $("tour");
const tourKey = "polka.tour.completed";
let step = 0,
  tourChecked = false,
  returnY = 0;

function positionTip() {
  if (!tour.open) return;
  const tip = $("tip"),
    spot = $("spot");
  const target = $(steps[step][0]);
  const width = tour.clientWidth,
    height = tour.clientHeight;
  const clamp = (v, max) => Math.max(12, Math.min(v, max));
  const gap = 24;
  tip.style.maxHeight = "";
  let box = target.getBoundingClientRect();
  const right = width - box.right >= tip.offsetWidth + gap + 12;
  const left = box.left >= tip.offsetWidth + gap + 12;
  const side = right || left;
  const pad = 8;
  let y = box.top;
  if (side) {
    y = Math.min(Math.max(20, y), Math.max(20, height - box.height - 20));
  } else {
    const available = height - box.height - gap - 32;
    tip.style.maxHeight = Math.max(130, available) + "px";
    if (
      box.top < 16 ||
      (box.bottom + gap + tip.offsetHeight > height - 12 &&
        (box.bottom > height - 20 || box.top < tip.offsetHeight + gap + 12))
    ) {
      y = 20;
    }
  }
  window.scrollBy(0, box.top - y);
  box = target.getBoundingClientRect();
  const above =
    !side &&
    box.bottom + gap + tip.offsetHeight > height - 10 &&
    box.top >= tip.offsetHeight + gap + 10;
  const x = right
    ? box.right + gap
    : left
      ? box.left - gap - tip.offsetWidth
      : box.left + (box.width - tip.offsetWidth) / 2;
  const top = side
    ? box.top + (box.height - tip.offsetHeight) / 2
    : above
      ? box.top - gap - tip.offsetHeight
      : box.bottom + gap;
  Object.assign(spot.style, {
    left: box.left - pad + "px",
    top: box.top - pad + "px",
    width: box.width + 2 * pad + "px",
    height: box.height + 2 * pad + "px",
  });
  tip.style.left = clamp(x, width - tip.offsetWidth - 12) + "px";
  tip.style.top = clamp(top, height - tip.offsetHeight - 12) + "px";
}
function showStep(i) {
  step = i;
  $("step").textContent = "ШАГ " + (i + 1) + " / " + steps.length;
  $("tourTitle").textContent = steps[i][1];
  $("tourText").textContent = steps[i][2];
  $("next").textContent =
    i === steps.length - 1 ? "Завершить ✓" : "Следующий шаг →";
  $("back").disabled = i === 0;
  $("tip").scrollTop = 0;
  positionTip();
  $("next").focus({ preventScroll: true });
}
function beginTour() {
  returnY = scrollY;
  tour.showModal();
  showStep(0);
}
function firstVisit() {
  tourChecked = true;
  try {
    if (localStorage.getItem(tourKey)) return;
  } catch {}
  beginTour();
}
function endTour() {
  try {
    localStorage.setItem(tourKey, "1");
  } catch {}
  tour.close();
  window.scrollTo(0, returnY);
  $("help").focus({ preventScroll: true });
}
$("help").onclick = beginTour;
$("skip").onclick = endTour;
$("back").onclick = () => showStep(step - 1);
$("next").onclick = () =>
  step === steps.length - 1 ? endTour() : showStep(step + 1);
tour.oncancel = (e) => {
  e.preventDefault();
  endTour();
};
tour.onkeydown = (e) => {
  if (e.key === "ArrowRight") $("next").click();
  if (e.key === "ArrowLeft" && step) $("back").click();
};
window.addEventListener("resize", positionTip);
$("sample").click();
