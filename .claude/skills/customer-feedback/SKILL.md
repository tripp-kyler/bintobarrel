---
name: customer-feedback
description: Read and answer feedback that customers' crews sent from Help → Send feedback. Reads each company's own Supabase project separately, summarizes what's new, drafts replies for the user to approve, and writes replies and status back to that same company. Use when asked about customer feedback, bug reports, ideas or questions from customers.
---

# Customer feedback

Feedback stays in each company's own database. You read it there and write replies back there.

1. Pull the private registry (`b2b-ops`) for the list of active companies.
2. For each company, separately: check the project
   (`select name from public.instance_settings` equals the registry name), then

   ```sql
   select id, kind, message, page, app_version, device, status, reply, created_at
   from public.feedback where status in ('new', 'seen', 'planned') order by created_at;
   ```

3. Show the user one section per company: problems first, then questions, ideas and praise. Point out
   anything that looks like a bug in the current version, and anything several companies raise (by theme,
   without moving one company's words into another's records).
4. Draft replies in plain language. Write nothing until the user approves the wording. Then, on that
   company's project only:

   ```sql
   update public.feedback set reply = '<approved text>', replied_at = now(), status = '<seen|planned|done|wontfix>'
   where id = '<id>';
   ```

   The reply shows up under the sender's message in the app.
5. Mark items the user has read but not answered as `seen`.

Don't copy feedback text, names or company details into the product repo, its issues or its commits: the
product repo is public. If a fix is needed, describe the problem in general terms there.
