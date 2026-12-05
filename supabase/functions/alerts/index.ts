// Bin to Bottle: "alerts" edge function. Emails equipment alerts to the people chosen in Setup → Connected equipment.
// Deploy with "Verify JWT" turned OFF; it checks its callers itself.
//
//   {action: "sweep"}    every 5 minutes from pg_cron: find boxes and PLCs that stopped reporting, then send
//   {action: "deliver"}  from the agent function right after a reading crossed a line: send what's waiting
//                        (both need the header x-b2b-cron: the key schedule_alert_sweep keeps in the vault)
//   {action: "test"}     from the app (signed in, allowed to change Setup): send a test email to the alert list
//   {action: "status"}   from the app (signed in): is email set up?
//
// Email goes through Resend (RESEND_API_KEY) or Postmark (POSTMARK_SERVER_TOKEN), from ALERTS_FROM, e.g.
// "Bin to Bottle alerts <alerts@yourdomain.com>". Each alert is emailed once; a batch that arrives together goes in
// one email.
import { createClient, type SupabaseClient } from "npm:@supabase/supabase-js@2";

const cors = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};
const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { ...cors, "Content-Type": "application/json" } });
const key = (legacy: string, modern: string) => {
  const v = Deno.env.get(legacy);
  if (v) return v;
  try { return JSON.parse(Deno.env.get(modern) ?? "{}").default as string; } catch { return undefined; }
};
const same = (a: string, b: string) => {
  if (!a || a.length !== b.length) return false;
  let d = 0;
  for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return d === 0;
};
const esc = (s: unknown) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]!);
const num = (v: number | null, d = 1) => (v == null ? "—" : Number(v).toFixed(d).replace(/\.0+$/, ""));

type Alert = { id: number; org_id: string; point_id: string | null; agent_id: string | null; device_id: string | null; kind: string;
  value: number | null; limit_value: number | null; at: string; attempts: number };
type Point = { id: string; tag: string; kind: string; unit: string; label: string | null; target_name: string | null; target_id: string | null };
const KIND: Record<string, string> = { temperature: "temperature", glycol: "glycol temperature", level: "level", pressure: "pressure",
  flow: "flow", hours: "run hours", press_pressure: "press pressure", count: "count", number: "reading" };

function emailSetup() {
  const from = Deno.env.get("ALERTS_FROM");
  if (!from) return null;
  if (Deno.env.get("RESEND_API_KEY")) return { provider: "Resend", from };
  if (Deno.env.get("POSTMARK_SERVER_TOKEN")) return { provider: "Postmark", from };
  return null;
}

async function sendEmail(to: string[], subject: string, text: string, html: string): Promise<string | null> {
  const s = emailSetup();
  if (!s) return "Email isn't set up yet (RESEND_API_KEY or POSTMARK_SERVER_TOKEN, and ALERTS_FROM).";
  try {
    const r = s.provider === "Resend"
      ? await fetch(Deno.env.get("RESEND_API_URL") ?? "https://api.resend.com/emails", {
        method: "POST", headers: { Authorization: `Bearer ${Deno.env.get("RESEND_API_KEY")}`, "Content-Type": "application/json" },
        body: JSON.stringify({ from: s.from, to, subject, text, html }),
      })
      : await fetch(Deno.env.get("POSTMARK_API_URL") ?? "https://api.postmarkapp.com/email", {
        method: "POST",
        headers: { "X-Postmark-Server-Token": Deno.env.get("POSTMARK_SERVER_TOKEN")!, "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ From: s.from, To: to.join(","), Subject: subject, TextBody: text, HtmlBody: html, MessageStream: "outbound" }),
      });
    if (r.ok) return null;
    return `${s.provider} said ${r.status}: ${(await r.text()).slice(0, 200)}`;
  } catch (e) {
    return `Couldn't reach ${s.provider}: ${e instanceof Error ? e.message : e}`;
  }
}

function wanted(kind: string, st: Record<string, boolean>) {
  if (kind === "high" || kind === "low") return st.out_of_range;
  if (kind === "fault") return st.faults;
  if (kind === "offline" || kind === "device_down") return st.offline;
  if (kind === "online" || kind === "device_up") return st.offline && st.recovered;
  if (kind === "normal") return st.recovered;
  return false;
}

async function deliver(admin: SupabaseClient) {
  const { data: pend } = await admin.from("plc_alerts").select("id, org_id, point_id, agent_id, device_id, kind, value, limit_value, at, attempts")
    .is("emailed_at", null).lt("attempts", 5).order("at").limit(200);
  const byOrg = new Map<string, Alert[]>();
  for (const a of (pend ?? []) as Alert[]) byOrg.set(a.org_id, [...(byOrg.get(a.org_id) ?? []), a]);
  let sent = 0;
  for (const [org, alerts] of byOrg) {
    const ids = alerts.map((a) => a.id);
    const mark = (row: Record<string, unknown>, which = ids) => admin.from("plc_alerts").update(row).in("id", which);
    const { data: st } = await admin.from("alert_settings").select("*").eq("org_id", org).maybeSingle();
    const settings = st ?? { recipients: [], out_of_range: true, faults: true, offline: true, recovered: true };
    const keep = alerts.filter((a) => wanted(a.kind, settings));
    const skip = alerts.filter((a) => !keep.includes(a)).map((a) => a.id);
    if (skip.length) await mark({ emailed_at: new Date().toISOString(), email_to: 0, email_error: "Not on the list of alerts to email" }, skip);
    if (!keep.length) continue;
    const keepIds = keep.map((a) => a.id);
    if (!settings.recipients?.length) { await mark({ attempts: 5, email_error: "No one is on the alert list" }, keepIds); continue; }
    if (!emailSetup()) { await mark({ attempts: 5, email_error: "Email isn't set up on this Bin to Bottle" }, keepIds); continue; }
    const pids = [...new Set(keep.map((a) => a.point_id).filter(Boolean))] as string[];
    const aids = [...new Set(keep.map((a) => a.agent_id).filter(Boolean))] as string[];
    const dids = [...new Set(keep.map((a) => a.device_id).filter(Boolean))] as string[];
    const [{ data: pts }, { data: ags }, { data: dvs }, { data: o }] = await Promise.all([
      pids.length ? admin.from("plc_points").select("id, tag, kind, unit, label, target_name, target_id").in("id", pids) : Promise.resolve({ data: [] }),
      aids.length ? admin.from("agents").select("id, name").in("id", aids) : Promise.resolve({ data: [] }),
      dids.length ? admin.from("plc_devices").select("id, name, agent_id").in("id", dids) : Promise.resolve({ data: [] }),
      admin.from("orgs").select("name").eq("id", org).single(),
    ]);
    const P = new Map(((pts ?? []) as Point[]).map((p) => [p.id, p]));
    const AG = new Map(((ags ?? []) as { id: string; name: string }[]).map((a) => [a.id, a.name]));
    const DV = new Map(((dvs ?? []) as { id: string; name: string }[]).map((d) => [d.id, d.name]));
    const tz = settings.time_zone || "America/Los_Angeles";
    const when = (t: string) => new Date(t).toLocaleString("en-US", { timeZone: tz, month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
    const line = (a: Alert) => {
      const p = a.point_id ? P.get(a.point_id) : undefined;
      const name = p ? (p.target_name || p.label || p.tag) : "";
      const what = p ? (p.label || KIND[p.kind] || "reading") : "";
      const u = p?.unit ? (p.unit.startsWith("°") ? p.unit : " " + p.unit) : "";
      switch (a.kind) {
        case "high": return `${name} ${what} is ${num(a.value)}${u}, above the ${num(a.limit_value)}${u} alert.`;
        case "low": return `${name} ${what} is ${num(a.value)}${u}, below the ${num(a.limit_value)}${u} alert.`;
        case "fault": return `${name}: fault (${p?.tag ?? ""}).`;
        case "normal": return `${name} ${what} is back to normal${p && p.kind !== "fault" ? ` (${num(a.value)}${u})` : ""}.`;
        case "offline": return `${AG.get(a.agent_id!) ?? "A site box"} stopped reporting. Live readings and alerts are paused until it's back.`;
        case "online": return `${AG.get(a.agent_id!) ?? "The site box"} is reporting again.`;
        case "device_down": return `The site box can't reach ${DV.get(a.device_id!) ?? "a PLC"}. Its readings and alerts are paused.`;
        case "device_up": return `${DV.get(a.device_id!) ?? "The PLC"} is reachable again.`;
      }
      return a.kind;
    };
    const lines = keep.map((a) => ({ t: when(a.at), s: line(a) }));
    const company = o?.name ?? "your company";
    const allGood = keep.every((a) => ["normal", "online", "device_up"].includes(a.kind));
    const subject = (keep.length === 1 ? lines[0].s.replace(/\.$/, "") : `${keep.length} equipment ${allGood ? "updates" : "alerts"}`) + ` · ${company}`;
    const link = settings.app_url ? `${String(settings.app_url).replace(/\/$/, "")}/#go=plc` : "";
    const text = lines.map((l) => `${l.t}  ${l.s}`).join("\n") + (link ? `\n\nOpen Bin to Bottle: ${link}` : "") +
      `\n\nYou get these because you're on the alert list for ${company} in Setup → Connected equipment.`;
    const html = `<div style="font-family:system-ui,sans-serif;font-size:15px;line-height:1.5;color:#17201e">
      <p style="margin:0 0 12px;font-weight:700">${esc(company)}</p>
      ${lines.map((l) => `<p style="margin:0 0 8px"><span style="color:#56625f">${esc(l.t)}</span>&nbsp; ${esc(l.s)}</p>`).join("")}
      ${link ? `<p style="margin:16px 0"><a href="${esc(link)}" style="background:#0b7a75;color:#fff;padding:9px 16px;border-radius:999px;text-decoration:none">Open Bin to Bottle</a></p>` : ""}
      <p style="margin:16px 0 0;color:#56625f;font-size:13px">You get these because you're on the alert list in Setup → Connected equipment.</p></div>`;
    const err = await sendEmail(settings.recipients, subject, text, html);
    if (err) {
      for (const a of keep) await admin.from("plc_alerts").update({ attempts: a.attempts + 1, email_error: err }).eq("id", a.id);
    } else {
      await mark({ emailed_at: new Date().toISOString(), email_to: settings.recipients.length, email_error: null }, keepIds);
      sent++;
    }
  }
  return sent;
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: cors });
  if (req.method !== "POST") return json({ error: "POST only" }, 405);
  try {
    const body = await req.json().catch(() => ({}));
    const action = String(body.action ?? "");
    const url = Deno.env.get("SUPABASE_URL")!;
    const admin = createClient(url, key("SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_SECRET_KEYS")!, { auth: { persistSession: false, autoRefreshToken: false } });

    if (action === "sweep" || action === "deliver") {
      const expected = Deno.env.get("ALERTS_CRON_KEY") || (await admin.rpc("alerts_cron_key")).data || "";
      if (!same(req.headers.get("x-b2b-cron") ?? "", expected)) return json({ error: "Not allowed." }, 401);
      let found = 0;
      if (action === "sweep") {
        const { data, error } = await admin.rpc("plc_sweep");
        if (error) return json({ error: "Sweep failed." }, 500);
        found = data ?? 0;
      }
      return json({ found, emails: await deliver(admin) });
    }

    // from the app: a signed-in member of the company
    const token = (req.headers.get("Authorization") ?? "").replace(/^Bearer\s+/i, "");
    const { data: who } = await admin.auth.getUser(token);
    if (!who?.user) return json({ error: "Please sign in again." }, 401);
    const { data: m } = await admin.from("org_members").select("org_id").eq("user_id", who.user.id).limit(1).maybeSingle();
    if (!m) return json({ error: "Not part of a company." }, 403);

    if (action === "status") {
      const s = emailSetup();
      return json({ email: !!s, provider: s?.provider ?? null, from: s?.from ?? null });
    }
    if (action === "test") {
      const asUser = createClient(url, key("SUPABASE_ANON_KEY", "SUPABASE_PUBLISHABLE_KEYS")!, {
        auth: { persistSession: false }, global: { headers: { Authorization: `Bearer ${token}` } },
      });
      const { data: ok } = await asUser.rpc("can_edit_setup", { p_org: m.org_id });
      if (!ok) return json({ error: "Only people who can change Setup can send a test." }, 403);
      const [{ data: st }, { data: o }] = await Promise.all([
        admin.from("alert_settings").select("recipients, app_url").eq("org_id", m.org_id).maybeSingle(),
        admin.from("orgs").select("name").eq("id", m.org_id).single(),
      ]);
      const to: string[] = st?.recipients ?? [];
      if (!to.length) return json({ error: "Add someone to the alert list and save first." }, 400);
      const company = o?.name ?? "your company";
      const err = await sendEmail(to, `Test alert · ${company}`,
        `This is a test of equipment alerts for ${company}. When a tank goes out of range, a fault comes on, or a box stops reporting, an email like this goes to everyone on the alert list.`,
        `<div style="font-family:system-ui,sans-serif;font-size:15px;line-height:1.5"><p><b>${esc(company)}</b></p><p>This is a test of equipment alerts. When a tank goes out of range, a fault comes on, or a box stops reporting, an email like this goes to everyone on the alert list.</p></div>`);
      if (err) return json({ error: err }, 502);
      return json({ ok: true, to: to.length });
    }
    return json({ error: "Unknown action." }, 400);
  } catch (_e) {
    return json({ error: "Something went wrong. Try again." }, 500);
  }
});
