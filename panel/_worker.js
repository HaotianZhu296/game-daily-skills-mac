// Pages advanced-mode worker: /api/tasks stores tasks in KV binding TASKS; everything else is static assets.
const GAMES = new Set(["hsr", "r1999", "zzz"]);
const KINDS = new Set(["task", "plan"]);

function json(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
  });
}

async function listAll(kv) {
  const items = [];
  let cursor;
  do {
    const page = await kv.list({ prefix: "task:", cursor });
    for (const k of page.keys) {
      const v = await kv.get(k.name, "json");
      if (v) items.push(v);
    }
    cursor = page.list_complete ? undefined : page.cursor;
  } while (cursor);
  items.sort((a, b) => (a.created < b.created ? 1 : -1));
  return items;
}

async function handleTasks(request, env) {
  if (!env.TASKS) return json({ ok: false, error: "TASKS binding missing" }, 500);
  const url = new URL(request.url);
  if (request.method === "GET") {
    const game = url.searchParams.get("game");
    let items = await listAll(env.TASKS);
    if (game) items = items.filter((t) => t.game === game);
    return json({ ok: true, items });
  }
  if (request.method === "POST") {
    let body;
    try { body = await request.json(); } catch { return json({ ok: false, error: "invalid json" }, 400); }
    const game = String(body.game || "");
    const kind = String(body.kind || "task");
    const text = String(body.text || "").trim();
    if (!GAMES.has(game)) return json({ ok: false, error: "unknown game" }, 400);
    if (!KINDS.has(kind)) return json({ ok: false, error: "unknown kind" }, 400);
    if (!text || text.length > 4000) return json({ ok: false, error: "empty or too long" }, 400);
    const created = new Date().toISOString();
    const id = created + "-" + crypto.randomUUID();
    const email = request.headers.get("Cf-Access-Authenticated-User-Email") || "";
    const item = { id, game, kind, text, created, email };
    await env.TASKS.put("task:" + id, JSON.stringify(item));
    if (kind === "plan") await env.TASKS.put("plan:" + game, JSON.stringify(item));
    return json({ ok: true, item });
  }
  return json({ ok: false, error: "method not allowed" }, 405);
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/api/tasks" || url.pathname === "/api/tasks/") return handleTasks(request, env);
    if (url.pathname.startsWith("/api/")) return json({ ok: false, error: "not found" }, 404);
    return env.ASSETS.fetch(request);
  },
};
