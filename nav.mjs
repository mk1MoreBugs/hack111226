const list = await (await fetch("http://127.0.0.1:9222/json/list")).json();
const page = list.find(t => t.type === "page");
const ws = new WebSocket(page.webSocketDebuggerUrl);
let id = 0; const pending = new Map();
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } };
await new Promise(r => ws.onopen = r);
const send = (m, p={}) => new Promise(res => { const i = ++id; pending.set(i, res); ws.send(JSON.stringify({id:i, method:m, params:p})); });
await send("Page.enable");
await send("Page.navigate", { url: "http://localhost:8080/performer" });
await new Promise(r => setTimeout(r, 9000));
const out = await send("Runtime.evaluate", { expression: `(() => {
  const paper = document.querySelector(".MuiDrawer-paper");
  const pr = paper.getBoundingClientRect();
  const list = paper.querySelector(".MuiList-root");
  const lr = list.getBoundingClientRect();
  const items = [...paper.querySelectorAll(".MuiListItemButton-root")].map(b => { const r = b.getBoundingClientRect(); return { y: Math.round(r.y), h: Math.round(r.height), x: Math.round(r.x), w: Math.round(r.width) }; });
  const brand = paper.querySelector("a").getBoundingClientRect();
  return {
    paper: { x: Math.round(pr.x), y: Math.round(pr.y), w: Math.round(pr.width), h: Math.round(pr.height), bg: getComputedStyle(paper).backgroundColor, display: getComputedStyle(paper).display },
    brand: { w: Math.round(brand.width), h: Math.round(brand.height) },
    list: { x: Math.round(lr.x), w: Math.round(lr.width), y: Math.round(lr.y), h: Math.round(lr.height) },
    items,
    emptyBelowItems: Math.round(pr.height - (items.at(-1).y + items.at(-1).h)),
    docScrollX: document.documentElement.scrollWidth - document.documentElement.clientWidth,
  };
})()`, returnByValue: true });
console.log(JSON.stringify(out.result?.result?.value, null, 2));
ws.close();
