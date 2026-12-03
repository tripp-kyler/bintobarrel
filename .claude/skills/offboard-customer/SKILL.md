---
name: offboard-customer
description: Close down a company's Bin to Bottle: export their records and photos for them, then remove their DigitalOcean app, Supabase project and deploy repo once the user confirms. Use when a customer leaves, a trial ends, or a demo instance should be removed.
---

# Offboard a customer

Removing a project deletes the company's records for good. Do every step in order and get an explicit yes
from the user before anything is deleted.

1. **Right project?** `select name from public.instance_settings` equals the registry name.
2. **Export for the company** (into the session scratchpad, never a repo):
   - `select org_id, data, version, updated_at from public.app_state` → `records.json`
   - `select * from public.feedback` → `feedback.json`
   - the list of photos: `select name, created_at from storage.objects where bucket_id = 'photos'`.
     Photos themselves are downloaded by the owner from the app, or by the user from the Supabase dashboard
     (Storage → photos).
   Send the files to the user to pass on (SendUserFile). The owner can also use Setup → Download a backup.
3. Ask the user to confirm the export reached the company and that removal can go ahead.
4. Remove, in this order:
   - DigitalOcean: `apps/apps-delete` for `do_app_id`.
   - Supabase: `pause_project` first. Deleting the project is done by the user in the dashboard after the
     agreed retention period.
   - Deploy repo: archive it (`gh api -X PATCH repos/<owner>/b2b-<slug> -F archived=true`).
5. Tell the company's IT team they can delete the CNAME (or NS) records for the app address.
6. Registry: `status: offboarded` with the date. Commit and push `b2b-ops`. Delete the scratchpad export.
