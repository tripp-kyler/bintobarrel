// Bin to Bottle: "read-label" edge function.
// Reads a photo of the label on a drum, pail, bucket, tote or bag (fruit purée, juice, concentrate, honey,
// yeast, additives, packaging) and returns the product, supplier, lot, weight and dates as JSON for the crew
// to check and approve. Needs the secret ANTHROPIC_API_KEY. Deploy it with "Verify JWT" turned OFF; it checks
// the caller itself.
import Anthropic from "npm:@anthropic-ai/sdk@1.16.0";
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

const str = { anyOf: [{ type: "string" }, { type: "null" }] };
const num = { anyOf: [{ type: "number" }, { type: "null" }] };
const date = { anyOf: [{ type: "string", format: "date" }, { type: "null" }] };
const oneOf = (values: string[]) => ({ anyOf: [{ type: "string", enum: values }, { type: "null" }] });
const FIELDS = ["product", "supplier", "supplierItemCode", "lot", "netWeight", "weightUnit", "volume", "volumeUnit",
  "containerType", "containerCount", "category", "brix", "productionDate", "bestBy", "gtin", "storage", "allergens", "notes"];
// Every field is required and may be null, so the reply always has the same shape.
const SCHEMA = {
  type: "object",
  additionalProperties: false,
  required: [...FIELDS, "uncertain"],
  properties: {
    product: str,
    supplier: str,
    supplierItemCode: str,
    lot: str,
    netWeight: num,
    weightUnit: oneOf(["lb", "kg", "oz", "g"]),
    volume: num,
    volumeUnit: oneOf(["gal", "L", "mL", "fl oz"]),
    containerType: oneOf(["drum", "pail", "bucket", "tote", "bag", "box", "case", "jug", "bottle", "can", "other"]),
    containerCount: { anyOf: [{ type: "integer" }, { type: "null" }] },
    category: oneOf(["purée", "juice", "concentrate", "honey", "sugar", "yeast", "nutrient", "enzyme", "acid", "sulfite",
      "fining", "flavor", "spice", "packaging", "cleaning chemical", "other"]),
    brix: num,
    productionDate: date,
    bestBy: date,
    gtin: str,
    storage: str,
    allergens: { type: "array", items: { type: "string" } },
    notes: str,
    uncertain: { type: "array", items: { type: "string", enum: FIELDS } },
  },
};

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: cors });
  if (req.method !== "POST") return json({ error: "POST only" }, 405);
  try {
    const apiKey = Deno.env.get("ANTHROPIC_API_KEY");
    if (!apiKey) return json({ error: "ANTHROPIC_API_KEY isn't set in Edge Function secrets." }, 500);

    // Only signed-in members of some ciderhouse may use this.
    const admin = createClient(Deno.env.get("SUPABASE_URL")!, key("SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_SECRET_KEYS")!, { auth: { persistSession: false } });
    const token = (req.headers.get("Authorization") ?? "").replace(/^Bearer\s+/i, "");
    const { data: who } = await admin.auth.getUser(token);
    if (!who?.user) return json({ error: "Please sign in again." }, 401);
    const { count } = await admin.from("org_members").select("org_id", { count: "exact", head: true }).eq("user_id", who.user.id);
    if (!count) return json({ error: "Not part of a ciderhouse." }, 403);

    const { image, mediaType, barcode = "", suppliers = [], products = [] } = await req.json();
    if (!image || typeof image !== "string") return json({ error: "No photo was sent." }, 400);
    if (image.length > 7_000_000) return json({ error: "That photo is too large. Try again a little further away." }, 413);
    const media = ["image/jpeg", "image/png", "image/webp", "image/gif"].includes(mediaType) ? mediaType : "image/jpeg";
    const list = (a: unknown) => (Array.isArray(a) ? a.map(String).slice(0, 200).join("; ") : "") || "none";
    const code = String(barcode).replace(/\x1d/g, "<GS>").slice(0, 300);

    const prompt = `This photo shows the label on a container that a cider, wine, beer or spirits producer just received: a drum, pail, bucket, tote, bag, box or case of fruit purée, juice, concentrate, honey, sugar, yeast, an additive, a cleaning chemical or packaging.

Read the label and fill in every field. Copy text exactly as printed, including letters and leading zeros in lot numbers and codes. Rules:
- Use null for anything that isn't printed on the label. Never guess or invent a value.
- netWeight and volume are for one container, as numbers with their unit. containerCount is how many containers the label says are in the unit (for example 4 for "4 x 1 gal"); otherwise null.
- Dates as YYYY-MM-DD. If only a month and year are printed, use the first of the month.
- supplier is the company that made or sold it, not a distributor's address block unless that is all there is.
- gtin only if a GTIN, UPC or EAN number is printed or clearly shown under a barcode.
- List in "uncertain" every field you filled in but could not read clearly (glare, blur, damage, handwriting).
${code ? `\nThe phone already read this barcode on the container: ${code} (<GS> separates GS1 fields). Use it to confirm the lot, GTIN, weight and dates where they match what is printed.` : ""}
Suppliers we already buy from: ${list(suppliers)}. If the label's supplier is one of these, use that exact spelling.
Products we already use: ${list(products)}.`;

    const client = new Anthropic({ apiKey });
    const response = await client.beta.messages.create({
      model: Deno.env.get("ANTHROPIC_LABEL_MODEL") ?? "claude-opus-5-5",
      max_tokens: 16000,
      output_config: { effort: "low", format: { type: "json_schema", schema: SCHEMA } },
      // If the model declines, the request is retried on a fallback model chosen by the API.
      betas: ["server-side-fallback-2026-07-01"],
      fallbacks: "default",
      messages: [{
        role: "user",
        content: [
          { type: "image", source: { type: "base64", media_type: media, data: image } },
          { type: "text", text: prompt },
        ],
      }],
    });

    if (response.stop_reason === "refusal") return json({ error: "The label couldn't be read. Type the details in instead." }, 422);
    if (response.stop_reason === "max_tokens") return json({ error: "The label reading was cut short. Try again." }, 502);
    const text = response.content.find((b) => b.type === "text");
    if (!text || text.type !== "text") return json({ error: "Nothing came back from the label. Try another photo." }, 502);
    return json({ fields: JSON.parse(text.text), model: response.model });
  } catch (e) {
    if (e instanceof Anthropic.RateLimitError) return json({ error: "Label reading is busy right now. Try again in a minute." }, 429);
    if (e instanceof Anthropic.AuthenticationError) return json({ error: "The ANTHROPIC_API_KEY secret was rejected. Check it in Supabase." }, 500);
    // APIConnectionError is a kind of APIError, so it is checked first
    if (e instanceof Anthropic.APIConnectionError) return json({ error: "Couldn't reach the label reader. Try again." }, 502);
    if (e instanceof Anthropic.APIError) return json({ error: `Label reading failed (${e.status ?? "error"}).` }, 502);
    return json({ error: e instanceof Error ? e.message : String(e) }, 500);
  }
});
