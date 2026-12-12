const list = await (await fetch("http://127.0.0.1:9222/json/list")).json();
const page = list.find(t => t.type === "page");
const ws = new WebSocket(page.webSocketDebuggerUrl);
let id = 0; const pending = new Map();
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } };
await new Promise(r => ws.onopen = r);
const send = (m, p={}) => new Promise(res => { const i = ++id; pending.set(i, res); ws.send(JSON.stringify({id:i, method:m, params:p})); });
const evaluate = async (expr) => (await send("Runtime.evaluate", { expression: expr, returnByValue: true })).result?.result?.value;
await send("Page.enable");
await send("Page.navigate", { url: "http://localhost:8080/performer" });
await new Promise(r => setTimeout(r, 9000));
const measure = `(() => {
  const main = document.querySelector("main > div").getBoundingClientRect();
  const column = [...document.querySelectorAll(".MuiTabs-root")][0].parentElement.getBoundingClientRect();
  const cards = [...document.querySelectorAll(".MuiCard-root")].map(c => Math.round(c.getBoundingClientRect().width));
  const tabs = document.querySelector(".MuiTabs-root").getBoundingClientRect();
  return { viewport: innerWidth, contentArea: { x: Math.round(main.x), w: Math.round(main.width) }, column: { x: Math.round(column.x), w: Math.round(column.width), leftGap: Math.round(column.x - main.x), rightGap: Math.round(main.x + main.width - column.x - column.width) }, tabsX: Math.round(tabs.x), cardWidths: cards.slice(0, 4), totalCards: cards.length, scrollX: document.documentElement.scrollWidth - document.documentElement.clientWidth };
})()`;
for (const [i, name] of [[0,"Лента задач"],[1,"Мои отклики"],[2,"Мои проекты"],[3,"Портфолио"]]) {
  const clicked = await evaluate(`(() => { const t = document.querySelectorAll(".MuiTab-root")[${i}]; t.click(); return t.textContent; })()`);
  await new Promise(r => setTimeout(r, 1200));
  console.log(name, JSON.stringify(await evaluate(measure)));
}
ws.close();
