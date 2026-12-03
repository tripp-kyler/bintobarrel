// Bin to Bottle: "claim" edge function.
// The first sign-in on a new company's instance. The owner named when the instance was set up enters their
// email, a new password and the one-time claim code from their welcome email. This creates their account
// (no email needed, works with public sign-ups turned off), creates the company and makes them its owner,
// then burns the code. Deploy with "Verify JWT" turned OFF; the claim code is the check.
import { createClient } from "npm:@supabase/supabase-js@2";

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
const sha256 = async (s: string) =>
  Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s))))
    .map((b) => b.toString(16).padStart(2, "0")).join("");
// compare without leaking how many characters matched
const same = (a: string, b: string) => {
  if (a.length !== b.length) return false;
  let d = 0;
  for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return d === 0;
};
const MAX_ATTEMPTS = 10;

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: cors });
  if (req.method !== "POST") return json({ error: "POST only" }, 405);
  try {
    const admin = createClient(Deno.env.get("SUPABASE_URL")!, key("SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_SECRET_KEYS")!, {
      auth: { persistSession: false, autoRefreshToken: false },
    });
    const { email, password, code } = await req.json();
    const em = String(email ?? "").trim().toLowerCase();
    const pw = String(password ?? "");
    const cd = String(code ?? "").trim().toUpperCase().replace(/[^A-Z0-9]/g, "");
    if (!em || !cd) return json({ error: "Enter your email and the claim code from your welcome email." }, 400);
    if (pw.length < 10) return json({ error: "Use a password of at least 10 characters." }, 400);

    const { data: inst } = await admin.from("instance_settings").select("*").eq("id", true).maybeSingle();
    if (!inst || !inst.claim_hash) return json({ error: "This Bin to Bottle has already been set up. Sign in instead." }, 409);
    if (inst.claimed_at) return json({ error: "This Bin to Bottle has already been set up. Sign in instead." }, 409);
    if (inst.claim_expires && new Date(inst.claim_expires) < new Date()) return json({ error: "That claim code has expired. Ask for a new one." }, 410);
    if (inst.claim_attempts >= MAX_ATTEMPTS) return json({ error: "Too many wrong tries. Ask for a new claim code." }, 429);
    if (!same(String(inst.owner_email ?? "").toLowerCase(), em) || !same(await sha256(cd), inst.claim_hash)) {
      await admin.from("instance_settings").update({ claim_attempts: inst.claim_attempts + 1 }).eq("id", true);
      return json({ error: "That email and claim code don't match. Check your welcome email." }, 403);
    }

    const { data: made, error: e1 } = await admin.auth.admin.createUser({ email: em, password: pw, email_confirm: true });
    if (e1 || !made?.user) return json({ error: e1?.message ?? "Couldn't create the account." }, 400);
    const uid = made.user.id;
    const { data: org, error: e2 } = await admin.from("orgs").insert({ name: inst.name || "My ciderhouse", created_by: uid }).select("id").single();
    if (e2) return json({ error: e2.message }, 500);
    const { error: e3 } = await admin.from("org_members").insert({ org_id: org.id, user_id: uid, role: "owner" });
    if (e3) return json({ error: e3.message }, 500);
    const { error: e4 } = await admin.from("app_state").insert({ org_id: org.id });
    if (e4) return json({ error: e4.message }, 500);
    await admin.from("instance_settings").update({ claimed_at: new Date().toISOString(), claim_hash: null }).eq("id", true);
    return json({ ok: true, org: inst.name });
  } catch (e) {
    return json({ error: e instanceof Error ? e.message : String(e) }, 500);
  }
});
