# Muse → JobAI daily report

Muse sends one report per daily run. JobAI saves it, and the dashboard shows it as cards.

## Setup (Render, backend service)

Add two environment variables, then redeploy (migrations run on start):

| Variable | Value |
|---|---|
| `MUSE_INGEST_TOKEN` | A long random secret: `python -c "import secrets; print(secrets.token_urlsafe(32))"` |
| `MUSE_USER_EMAIL` | The email you log in to JobAI with |

Give Muse the same token. Keep it out of git and out of chat logs.

## Sending a report

1. Wake the server first (Render free tier sleeps): `GET https://<backend>/api/muse/health/`, retrying until you get `{"ok": true}` (can take ~60s).
2. `POST https://<backend>/api/muse/report/` with these headers:
   - `Content-Type: application/json`
   - `X-Muse-Token: <MUSE_INGEST_TOKEN>`
3. On a network error or 5xx, retry up to 3 times with 30s, 60s and 120s waits. Re-sending the same report is safe: the same `run_date`, job URLs and Gmail message ids update rows instead of duplicating them.

The response looks like:
`{"run_date": "2026-12-18", "applications_created": 52, "applications_updated": 0, "email_updates_new": 4, ...}`

A 400 response means the JSON is wrong, and the body says which field. If a resume PDF is bad, nothing from that report is saved.

## Payload

Only `run_date` and `summary` are required. Every list can be empty or left out.

```json
{
  "run_date": "2026-12-18",
  "summary": {
    "applied_today": 52,
    "total_submitted": 522,
    "total_rejected": 41,
    "open_assessments": 3
  },
  "applications": [
    {
      "company": "Stripe",
      "role": "Backend Engineer I",
      "location": "Chicago, IL",
      "salary": "$120k–$140k",
      "role_type": "software",
      "job_url": "https://stripe.com/jobs/123",
      "confirmation": "Application received",
      "match_score": 0,
      "applied_date": "2026-12-18"
    }
  ],
  "email_updates": [
    {
      "message_id": "18c2f0a9b7e1d234",
      "type": "assessment",
      "company": "Snowflake",
      "role": "Associate Data Analyst",
      "job_url": "",
      "subject": "CodeSignal assessment",
      "summary": "Complete within 72 hours.",
      "deadline": "2026-12-21T23:59:00-06:00",
      "received_at": "2026-12-18T08:12:00-06:00"
    }
  ],
  "blocked": [
    {
      "company": "Initech",
      "role": "Cloud Engineer",
      "job_url": "https://initech.com/careers/9",
      "reason": "Workday account needs email verification",
      "action_needed": "Click the verification link in Gmail",
      "status": "open"
    }
  ],
  "skipped": [
    { "reason": "No sponsorship / US citizens only", "count": 23, "examples": ["Acme - SWE I"] }
  ],
  "skill_gaps": [
    { "skill": "Kubernetes", "mentions": 34, "suggestion": "CKAD, or deploy a project on k8s" }
  ],
  "resume_examples": [
    { "company": "Stripe", "role": "Backend Engineer I", "filename": "Stripe_Backend.pdf", "pdf_base64": "JVBERi0xLjQK..." }
  ]
}
```

### Field notes

- **applications**: send only the ones submitted in this run. `job_url` is the dedupe key; when it's missing, company + role + location is used instead. Each one appears on the Applications page and counts toward Total Applied.
- **email_updates.type**: one of `interview`, `recruiter_reply`, `assessment`, `rejection` or `confirmation`. `message_id` is the Gmail message id. `assessment`, `interview` and `rejection` also update the matching application's status. Matching uses `job_url`, then company + role. A status never moves backwards.
- **blocked**: send every blocked item that's still open on each run, so the attempt count goes up. When Muse later submits one, send it once with `"status": "resolved"`. Raghu can also mark one Done on the dashboard.
- **skill_gaps**: `mentions` is the running total. Each run overwrites the previous number.
- **resume_examples**: at most 5, each under 3 MB. Re-sending a run replaces that run's examples.
- Dates use ISO 8601. Datetimes should include a timezone offset.
