// Only demo content is public. Telegram executes the method in the webhook response.
const report = {
  text: "☀️ Полка · 06.10.2026\nВыручка 47 120 ₽ · заказов 54 · ДРР 10,76%\n\n📦 Кухонный секатор\nДо поставки через 5 дн. не хватит ≈ 19 шт. · 3-й день подряд\nВыручка под риском ≈ 13 300 ₽\n→ Проверьте возможность перемещения с другого склада. Проверьте лимит рекламы до пополнения.\n\n📣 Чеснокодавка\nДРР 22% при цели 15%. Превышение — 84 ₽ · 3-й день подряд\n→ Проверьте ставки и заказы по кампании.\n\n📉 Ланч-бокс\nЗаказы −40% (6 против 10)\n→ Проверьте цену и сроки акции.",
  entities: [
    {
      type: "bold",
      offset: 3,
      length: 18,
    },
    {
      type: "bold",
      offset: 30,
      length: 8,
    },
    {
      type: "bold",
      offset: 49,
      length: 2,
    },
    {
      type: "bold",
      offset: 58,
      length: 6,
    },
    {
      type: "bold",
      offset: 69,
      length: 16,
    },
    {
      type: "bold",
      offset: 122,
      length: 6,
    },
    {
      type: "bold",
      offset: 168,
      length: 8,
    },
    {
      type: "bold",
      offset: 274,
      length: 12,
    },
    {
      type: "bold",
      offset: 291,
      length: 3,
    },
    {
      type: "bold",
      offset: 304,
      length: 3,
    },
    {
      type: "bold",
      offset: 322,
      length: 4,
    },
    {
      type: "bold",
      offset: 390,
      length: 9,
    },
    {
      type: "bold",
      offset: 407,
      length: 4,
    },
  ],
};
const links = {
  inline_keyboard: [
    [
      {
        text: "Посмотреть видео · 1:46",
        url: "https://polka-brief-telegram.artful-aphid-6792.chatgpt.site/video",
      },
    ],
    [
      { text: "Открыть демо", url: "https://polka-brief-telegram.artful-aphid-6792.chatgpt.site/" },
      { text: "Код на GitHub", url: "https://github.com/Nabikren/polka-brief" },
    ],
  ],
};
const about = {
  text: "Полка · учебный магазин\n\n/start — показать утреннюю сводку повторно.\n/how — как рассчитаны показатели.\n\nДанные за 4–6 октября вымышлены. Свой CSV можно проверить в браузере по кнопке ниже. Бот файлы не обрабатывает.",
};
const how = {
  text: "Как получились цифры?\n\n📦 Секаторы. За 3 дня заказали 16 штук. До поставки 5 дней, ожидаем около 27 заказов. Осталось 8 штук. Не хватает примерно 19, это около 13 300 ₽ выручки под риском.\n\n📣 Чеснокодавка. Реклама 264 ₽ при выручке 1 200 ₽. Это 22%. При целевых 15% ориентир — 180 ₽, разница 84 ₽.\n\n📉 Ланч-бокс. Вместо 10 заказов в среднем за два дня получили 6. Снижение на 40%.\n\nДля примера считаем, что в заказе одна штука. /start — вернуться к сводке.",
};
export default {
  async fetch(request) {
    const path = new URL(request.url).pathname;
    if (path === "/" && request.method === "GET")
      return Response.redirect("https://t.me/polka_m_bot", 302);
    if (path !== "/telegram" || request.method !== "POST")
      return new Response("Not found", { status: 404 });
    const ignore = () => new Response(null, { status: 204 });
    if (+request.headers.get("content-length") > 65536) return ignore();
    const update = await request.json().catch(() => null);
    const msg = update?.message;
    if (
      msg?.chat?.type !== "private" ||
      !Number.isSafeInteger(msg.chat.id) ||
      msg.chat.id <= 0 ||
      msg.from?.id !== msg.chat.id ||
      msg.from.is_bot
    )
      return ignore();
    const command =
      typeof msg.text === "string"
        ? msg.text.trim().split(/[ @]/)[0].toLowerCase()
        : "";
    const answer = ["/start", "/report"].includes(command)
      ? report
      : command === "/how"
        ? how
        : about;
    return Response.json(
      {
        method: "sendMessage",
        chat_id: msg.chat.id,
        ...answer,
        reply_markup: links,
      },
      { headers: { "Cache-Control": "no-store" } },
    );
  },
};
