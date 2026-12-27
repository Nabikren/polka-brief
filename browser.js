/* Public demo: calculations and saved days live only in this browser. */
const demoEngine = (async () => {
  const src = "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/";
  const script = document.createElement("script");
  script.src = src + "pyodide.js";
  await new Promise((resolve, reject) => {
    script.onload = resolve;
    script.onerror = reject;
    document.head.append(script);
  });
  const py = await loadPyodide({ indexURL: src });
  py.runPython(await (await fetch("analysis_shop.py")).text());
  py.runPython(`
import json

def browser_report(payload):
    try:
        data = json.loads(payload)
        result = report(data["raw"], data["previous"], data["changes"])
        result["text"] = summary(result)
        result["entities"] = bold_entities(result["text"])
        return json.dumps(result)
    except (ValueError, csv.Error) as exc:
        return json.dumps({"error": str(exc)})
`);
  return py.globals.get("browser_report");
})().catch(() => null);

let initial = true;
async function browserRequest(path, body) {
  const day = body.raw
    .trim()
    .split(/\r?\n/)
    .slice(1)
    .map((line) => line.split(/[,;]/)[0])
    .sort()
    .pop();
  const yesterday = new Date(day);
  yesterday.setUTCDate(yesterday.getUTCDate() - 1);
  let previous = null;
  try {
    previous = JSON.parse(
      localStorage.getItem(
        "polka.history." + yesterday.toISOString().slice(0, 10),
      ),
    );
  } catch {}
  const useSample = initial && !previous && body.raw === (await sampleCSV);
  initial = false;
  let result;
  if (useSample) {
    result = await (await fetch("sample.json")).json();
  } else {
    const calculate = await demoEngine;
    if (!calculate)
      throw Error(
        "Не удалось загрузить Python. Обновите страницу или запустите проект локально.",
      );
    result = JSON.parse(calculate(JSON.stringify({ ...body, previous })));
    if (result.error) throw Error(result.error);
  }
  if (path === "save" && !result.scenario) {
    const streaks = Object.fromEntries(
      result.rows.map((r) => [r.sku, r.streak]),
    );
    localStorage.setItem(
      "polka.history." + result.day,
      JSON.stringify(streaks),
    );
  }
  result.ready = true;
  result.status = "Демо · сводка по правилам";
  return result;
}
const sampleCSV = fetch("shop.csv").then((r) => r.text());
