// Bin to Bottle: "agent" edge function.
// The only door a site agent (the small computer that reads PLCs and temperature monitors) has into the
// database. Deploy with "Verify JWT" turned OFF: the agent has no user account, so this function checks the
// agent's own secret instead.
//
//   {action: "pair", code, info}       one-time pairing code from Setup → Connected equipment; returns the secret
//   then, with "Authorization: Bearer <secret>":
//   {action: "config"}                 the devices and points this agent should read
//   {action: "ingest", rows}           readings: [[point_id, epoch_ms, value], ...] (up to 5,000)
//   {action: "status", version, info, devices}   heartbeat: how the agent and each device are doing
//   {action: "tags", device_id, tags}  tag list found on a PLC, so people can pick from it in the app
//
// Only the secret's SHA-256 hash is stored. An agent can read its own configuration and send readings for its
// own points; it can't read anything else, and nothing here ever sends a command to equipment.
import { createClient } from "npm:@supabase/supabase-js@2";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const key = (legacy: string, modern: string) => {
  const v = Deno.env.get(legacy);
  if (v) return v;
  try { return JSON.parse(Deno.env.get(modern) ?? "{}").default as string; } catch { return undefined; }
};
const sha256 = async (s: string) =>
  Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s))))
    .map((b) => b.toString(16).padStart(2, "0")).join("");
const newSecret = () => {
  const b = crypto.getRandomValues(new Uint8Array(32));
  return "b2ba_" + btoa(String.fromCharCode(...b)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
};
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const clip = (v: unknown, n: number) => (v == null ? null : String(v).slice(0, n));
const MAX_BODY = 2_000_000, MAX_ROWS = 5000, MAX_TAGS = 20000;

// what the agent may tell us about itself; anything else is dropped
function cleanInfo(i: unknown) {
  const o = (i && typeof i === "object" ? i : {}) as Record<string, unknown>;
  const num = (v: unknown) => (typeof v === "number" && isFinite(v) ? v : null);
  return {
    hostname: clip(o.hostname, 100), os: clip(o.os, 120), ip: clip(o.ip, 60), uptime_s: num(o.uptime_s),
    buffered: num(o.buffered), sent_total: num(o.sent_total), last_error: clip(o.last_error, 300),
    support_mode: ["off", "on-request", "always"].includes(String(o.support_mode)) ? String(o.support_mode) : null,
    tunnel_up: o.tunnel_up === true,
    at: new Date().toISOString(),
  };
}

Deno.serve(async (req) => {
  if (req.method !== "POST") return json({ error: "POST only" }, 405);
  try {
    const raw = await req.text();
    if (raw.length > MAX_BODY) return json({ error: "Too much in one request. Send smaller batches." }, 413);
    let body: Record<string, unknown>;
    try { body = JSON.parse(raw); } catch { return json({ error: "Not JSON." }, 400); }
    const action = String(body.action ?? "");
    const admin = createClient(Deno.env.get("SUPABASE_URL")!, key("SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_SECRET_KEYS")!, {
      auth: { persistSession: false, autoRefreshToken: false },
    });

    if (action === "pair") {
      const code = String(body.code ?? "").toUpperCase().replace(/[^A-Z0-9]/g, "");
      if (code.length !== 10) return json({ error: "The pairing code is 10 letters and numbers, like ABCDE-23456." }, 400);
      const { data: a } = await admin.from("agents").select("id, org_id, name, pair_expires, revoked_at")
        .eq("pair_hash", await sha256(code)).maybeSingle();
      if (!a || a.revoked_at || !a.pair_expires || new Date(a.pair_expires) < new Date()) {
        return json({ error: "That pairing code isn't valid or has expired. Make a new one in Setup → Connected equipment." }, 403);
      }
      const secret = newSecret();
      const { error } = await admin.from("agents").update({
        token_hash: await sha256(secret), pair_hash: null, pair_expires: null, paired_at: new Date().toISOString(),
        last_seen: new Date().toISOString(), version: clip(body.version, 40), info: cleanInfo(body.info),
      }).eq("id", a.id);
      if (error) return json({ error: "Couldn't finish pairing. Try again." }, 500);
      const { data: org } = await admin.from("orgs").select("name").eq("id", a.org_id).single();
      return json({ secret, agent: { id: a.id, name: a.name }, company: org?.name ?? "" });
    }

    // everything else needs the agent's secret
    const tok = (req.headers.get("Authorization") ?? "").replace(/^Bearer\s+/i, "");
    if (!/^b2ba_[A-Za-z0-9_-]{40,60}$/.test(tok)) return json({ error: "Not paired. Run the pair command again." }, 401);
    const { data: agent } = await admin.from("agents").select("id, org_id, revoked_at, support_until").eq("token_hash", await sha256(tok)).maybeSingle();
    if (!agent || agent.revoked_at) return json({ error: "This agent has been disconnected. Pair it again from Setup → Connected equipment." }, 401);

    if (action === "config") {
      const { data: devices } = await admin.from("plc_devices").select("id, name, driver, address, options")
        .eq("agent_id", agent.id).eq("enabled", true);
      const ids = (devices ?? []).map((d) => d.id);
      const { data: points } = ids.length
        ? await admin.from("plc_points").select("id, device_id, tag, kind, unit, scale, add_offset, every_s, deadband, max_gap_s")
          .in("device_id", ids).eq("enabled", true)
        : { data: [] };
      await admin.from("agents").update({ last_seen: new Date().toISOString() }).eq("id", agent.id);
      const until = agent.support_until ? Date.parse(agent.support_until) : 0;
      return json({ devices: devices ?? [], points: points ?? [], server_time: Date.now(), flush_every_s: 10, config_every_s: 60,
        support_until: until > Date.now() ? until : 0 });
    }

    if (action === "ingest") {
      const rows = body.rows;
      if (!Array.isArray(rows)) return json({ error: "rows should be a list." }, 400);
      if (rows.length > MAX_ROWS) return json({ error: `Send at most ${MAX_ROWS} readings at a time.` }, 413);
      const ok = rows.filter((r) => Array.isArray(r) && r.length === 3 && typeof r[0] === "string" && UUID.test(r[0])
        && typeof r[1] === "number" && isFinite(r[1]) && (r[2] === null || (typeof r[2] === "number" && isFinite(r[2]))));
      if (!ok.length) return json({ stored: 0, skipped: rows.length });
      const { data, error } = await admin.rpc("plc_ingest", { p_agent: agent.id, p_rows: ok });
      if (error) return json({ error: "Couldn't store the readings. They'll be sent again." }, 500);
      // a reading crossed a line: email now rather than at the next five-minute sweep
      if ((data ?? 0) > 0) {
        const { count } = await admin.from("plc_alerts").select("id", { count: "exact", head: true })
          .eq("org_id", agent.org_id).is("emailed_at", null).lt("attempts", 5);
        const cron = count ? (Deno.env.get("ALERTS_CRON_KEY") || (await admin.rpc("alerts_cron_key")).data) : null;
        if (count && cron) {
          const kick = fetch(`${Deno.env.get("SUPABASE_URL")}/functions/v1/alerts`, {
            method: "POST", headers: { "Content-Type": "application/json", "x-b2b-cron": cron }, body: '{"action":"deliver"}',
          }).then((r) => r.body?.cancel()).catch(() => {});
          const rt = (globalThis as { EdgeRuntime?: { waitUntil(p: Promise<unknown>): void } }).EdgeRuntime;
          if (rt) rt.waitUntil(kick); else await kick;
        }
      }
      return json({ stored: data ?? 0, skipped: rows.length - ok.length });
    }

    if (action === "status") {
      await admin.from("agents").update({ last_seen: new Date().toISOString(), version: clip(body.version, 40), info: cleanInfo(body.info) })
        .eq("id", agent.id);
      const devs = Array.isArray(body.devices) ? body.devices.slice(0, 200) : [];
      for (const d of devs) {
        if (!d || typeof d !== "object" || !UUID.test(String((d as Record<string, unknown>).id))) continue;
        const x = d as Record<string, unknown>;
        await admin.from("plc_devices").update({
          status: { ok: x.ok === true, error: clip(x.error, 300), read: typeof x.read === "number" ? x.read : null, model: clip(x.model, 80), at: new Date().toISOString() },
        }).eq("id", String(x.id)).eq("agent_id", agent.id);
      }
      return json({ ok: true });
    }

    if (action === "tags") {
      const id = String(body.device_id ?? "");
      if (!UUID.test(id)) return json({ error: "Which device?" }, 400);
      const tags = Array.isArray(body.tags) ? body.tags.slice(0, MAX_TAGS) : [];
      const clean = tags.filter((t) => t && typeof t === "object").map((t) => {
        const x = t as Record<string, unknown>;
        return { name: clip(x.name, 200), type: clip(x.type, 40), dims: Array.isArray(x.dims) ? x.dims.slice(0, 3) : null };
      }).filter((t) => t.name);
      const { data, error } = await admin.from("plc_devices").update({ tags: clean, tags_at: new Date().toISOString() })
        .eq("id", id).eq("agent_id", agent.id).select("id");
      if (error || !data?.length) return json({ error: "That device isn't one of this agent's." }, 404);
      return json({ ok: true, tags: clean.length });
    }

    return json({ error: "Unknown action." }, 400);
  } catch (_e) {
    return json({ error: "Something went wrong. Try again." }, 500);
  }
});
