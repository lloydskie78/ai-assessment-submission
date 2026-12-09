# Written answers

Architecture diagram: [diagrams/architecture.md](diagrams/architecture.md)

Items marked **[verify]** are claims I would confirm against current vendor or legal documents before relying on them.

## 1. GitHub and source code

- **Recover:** Ask the previous owner or vendor for the repository and make a `git clone --mirror` (all branches, tags and full history) as a safe backup. If there is no repo, export the code and the n8n workflow JSON files and commit them as a fresh starting point.
- **Move:** Push the mirror to a new private repository in a company-owned GitHub organization (not a personal account). Turn on branch protection for `main` (pull request and review required, no force-push; on private repos this may need a paid plan **[verify]**) and require 2FA for every organization member.
- **Verify it is complete:** Compare branch, tag and commit counts between the old and new copies. Then list what lives outside Git: n8n workflows, Airtable structure, prompts, Pinecone index settings, server config.
- **Verify it works:** On a clean machine (a fresh VM or container), follow the README step by step, run it with test credentials and run any existing tests. Write down every undocumented step that fails.
- **Secrets scan:** Scan the whole git history, not only the latest files, with a tool such as gitleaks or trufflehog. Treat anything it finds as already compromised.
- **Access and credential inventory:** Make a table of every service (GitHub, n8n, GoHighLevel, Airtable, Pinecone, Google Drive, OpenAI, Anthropic, VPS or cloud, domain/DNS). For each one record the account owner, the keys, tokens and webhooks that exist, and the permissions they have.
- **Rotate everything:** Rotate every inherited secret and move each account to a company-owned login. Store the new secrets in a secrets manager (or n8n credentials and environment variables), never in the repo, and remove the previous contractor's access.
- **Document:** Write a short runbook with the architecture, the list of environment variable names (no values), deploy steps, backup and restore steps, and who owns each account.

## 3b. Switching AI providers

I would put every AI call behind one provider-agnostic wrapper (a single n8n sub-workflow, or one small function in code) that takes a standard input (role prompt, user text, district ID) and returns a standard output (answer text, token counts, status). The provider and model names would live in config, such as an Airtable settings table, instead of being hard-coded in each workflow. Switching from one provider to another then means editing one config row and adding one adapter branch, and the old provider can stay as the fallback.

## 4. Troubleshooting

### AI responses fail intermittently
- **First check:** Open the failed n8n executions and read the exact error (rate limit, 5xx, timeout, or authentication), then see whether the failures cluster at certain times or on long prompts.
- **Likely fix:** Add a timeout and retries with exponential backoff for transient errors only (never for auth errors), and add a fallback provider through the same wrapper.
- **Prevention:** An n8n error-workflow alert (Error Trigger node) that messages me on every failed execution.

### Automations create duplicate records
- **First check:** Compare the timestamps and sources of the duplicates: did the same webhook arrive twice (sender retry, double click, a GoHighLevel workflow firing twice) or do two workflows write to the same table?
- **Likely fix:** Build an idempotency key (for example a hash of district ID, source and external ID), look it up in Airtable before creating, update instead of create when it exists, and answer the webhook quickly so the sender does not retry.
- **Prevention:** A required idempotency key field that every create step checks first.

### API costs suddenly increase
- **First check:** Look at the provider usage dashboards by key and by day, and compare them with the n8n execution counts to see whether it is more calls (loops, retry storms, duplicates), longer prompts (too much retrieved context) or a model change.
- **Likely fix:** Stop the runaway first (pause the workflow, or revoke the key if it leaked), then fix the loop, shorten the retrieved context, cap output length and send simple requests to a cheaper model.
- **Prevention:** A monthly spend limit and alert on every provider key or project **[verify that each provider supports this]**.

## 5. Data security and compliance

### Protecting student and employee data and blocking unauthorized access
- Least privilege: each person and each tool gets only the access they need, no shared logins, and MFA on every admin account (GitHub, n8n, Airtable, Google, GoHighLevel, hosting).
- Encrypt data in transit (HTTPS everywhere) and at rest where the vendor offers it; lock down the server (firewall, SSH keys only, updates) and authenticate every webhook with a secret.
- Keep secrets out of code and workflow files; use a secrets manager or n8n credentials and rotate them on a schedule.
- Collect only what is needed, set a retention and deletion schedule, and keep an access log of who opened what.

### Limiting what is sent to third-party AI providers
- Minimization: send only the fields the task needs, and strip names, emails, phone numbers and IDs in the validation step before any AI call.
- Redaction or pseudonymization: replace identifiers with tokens such as STUDENT_1 before the call and map them back afterwards, so no names or IDs appear in prompts.
- Retrieval only from approved resources: Pinecone holds approved Google Drive documents, not raw student records.
- Confirm each provider's no-training and data-retention terms in writing, and use zero-retention options if offered **[verify]**.

### Keeping each district's data separate
- Put a tenant ID (`district_id`) on every record: Airtable rows, log rows and Pinecone vector metadata. Set it on the server from the authenticated source, never from user input.
- Use a separate Airtable base per district where possible; with one shared base, filter by `district_id` in every query.
- Use one Pinecone namespace per district and always derive the namespace from the tenant ID.
- Give staff per-district access roles (their own base, Drive folder and views) and regularly test that one district cannot read another's data.

### Responding to an exposed GitHub credential
- First, revoke and rotate the credential right away at the provider, before anything else.
- Second, check the provider's usage and audit logs for the whole exposure window to see whether it was used by someone else, and note which data it could reach.
- Third, remove it from git history (git filter-repo or BFG) and force-push, knowing that forks and caches may keep a copy, which is why rotation comes first.
- Fourth, add secret scanning and push protection on the repository (availability for private repos depends on the plan **[verify]**) plus a pre-commit scanner.

### Supporting FERPA and, where it applies, HIPAA
- FERPA: a district may share student records with a vendor under the "school official" exception only if the vendor does a service the district would otherwise do itself, is under the district's direct control for use of the data, and uses it only for that purpose.
- In practice: use data only for the district's purpose, never sell it or use it for advertising or model training, and help districts handle access, correction and deletion requests.
- HIPAA: education records covered by FERPA are generally outside HIPAA **[verify]**, so I would design the platform to avoid health information and apply HIPAA only if health data is truly in scope.
- Keep written policies, staff training and an incident response plan that says who tells the district, and when.

**Needs legal or contract review**
- Data processing agreements with each district
- School official exception and direct control wording
- A BAA, only if PHI is actually involved
- State student-privacy laws (they differ by state)
- Vendor retention terms for every AI and data provider

## 6. 30-day plan

### Week 1: Evaluate and secure
- Evaluation: run through every workflow with test data and list what works, what is broken and what is unfinished.
- Critical fixes: recover the code, rotate all credentials (section 1) and close the biggest risks first (exposed secrets, open webhooks, missing district separation).

### Week 2: Stabilize and document
- Critical fixes: add timeouts, retries, error alerts, idempotency keys and tenant ID checks.
- Documentation: write the README, runbook, environment variable list and architecture diagram while I learn the system.

### Week 3: Finish and reduce cost
- Unfinished features: finish the one or two features the districts need most.
- Cost reduction: log token counts and cost per request, trim prompts and retrieved context, set spend limits and use a cheaper model for simple requests.
- Evaluation: save a small set of sample prompts and re-run them after each change to catch regressions.

### Week 4: Launch and hand over
- Launch: roll out to one pilot district first with a checklist and a rollback plan, then add the others.
- Maintenance: set a weekly routine (check alerts and spend, review access, update dependencies, rotate keys, test backups) and a clear support path.

AI development tools would help me read unfamiliar code, draft tests and write documentation faster, and I would use them only with fake data and an approved list of tools. I would never put secrets or student data in prompts, and every AI-written change would get human review, passing tests and a secrets scan before it is merged.
