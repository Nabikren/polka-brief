import assert from "node:assert/strict";
import worker from "./worker.mjs";
async function invoke(text, type = "private") {
  return worker.fetch(
    new Request("https://test.invalid/telegram", {
      method: "POST",
      body: JSON.stringify({
        message: { text, chat: { type, id: 42 }, from: { id: 42 } },
      }),
    }),
  );
}
for (const text of [
  "/start",
  "/start video",
  "/report",
  "/how",
  "/help",
  "test",
]) {
  const res = await (await invoke(text)).json();
  assert.equal(res.method, "sendMessage");
  assert.equal(res.chat_id, 42);
  if (text.startsWith("/start") || text === "/report")
    assert.ok(res.text.includes("13 300 ₽") && res.entities.length > 0);
  assert.equal(res.reply_markup.inline_keyboard.length, 2);
}
assert.equal((await invoke("/start", "group")).status, 204);
console.log("OK");
