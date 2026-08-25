# Student-tracker

An LMS-style platform for tracking student logins, course activity, and course
completion — video/document/quiz lessons, per-lesson watch/read/quiz progress,
and auto-issued certificates on 100% completion. Multi-tenant: every course,
enrollment, and dashboard view is scoped to an organization.

See [ARCHITECTURE.md](ARCHITECTURE.md) for the full system design. This repo
implements **all four Phase 3 items**, including SSO and payments, as a
single Django project — no Redis/S3 required to run it; Celery tasks default
to synchronous "eager" mode and media is stored on local disk. That's a
deliberate pilot-scale simplification, not a change of plan — the scale-up
path (real broker, cloud storage/CDN) is still the one described in
ARCHITECTURE.md.

**Important caveat on SSO and payments:** both are built and tested up to
the boundary of the real third-party service (an identity provider, Stripe)
— the token exchange, signature verification, webhook handling, and user
provisioning all have real tests using mocked IdP/Stripe HTTP responses. But
neither has been exercised against an actual Okta/Azure AD/Google Workspace
tenant or a real Stripe account, because this environment doesn't have
credentials for either. Both fail gracefully with no credentials configured
(SSO button stays hidden per org; paid-course checkout shows "payments
aren't configured" instead of crashing) rather than pretending to work.
Treat both as "should work, not yet proven against a live provider" until
you've run a real round-trip with your own credentials.

## Setting up real SSO or payments

**SSO:** create an `SSOConnection` for an organization (via `/admin/`,
superuser only — or an org's own staff, scoped to their org) with the OIDC
endpoints, client ID, and client secret from your IdP's app registration
(register the redirect URI as `<your-domain>/sso/callback/`). The "Log in
with SSO" button appears automatically on that org's `/o/<slug>/` page once
`is_enabled=True`. **The client secret is stored in plaintext** — put this
behind field-level encryption or a secrets manager before using real
credentials in anything beyond a demo.

**Payments:** set `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, and
`STRIPE_PUBLISHABLE_KEY` (see `.env.example`), set a `price_cents` > 0 on a
Course (via `/admin/`), and register a webhook endpoint in your Stripe
dashboard pointing at `<your-domain>/billing/webhook/` for the
`checkout.session.completed` event. Run `stripe listen --forward-to
localhost:8000/billing/webhook/` locally to test end to end.

## Setup

```
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt

python manage.py migrate
python manage.py seed_demo    # creates two demo organizations
python manage.py runserver
```

Visit http://127.0.0.1:8000/ — anonymous visitors land on an organization
picker first (this is multi-tenant: there's no single global catalog).

## Demo accounts (from `seed_demo`)

Two separate organizations are seeded so you can see tenant isolation for
yourself — log in as `student` vs `student2` and note neither can see the
other org's course, roster, or dashboard (nor guess their way in by course
slug or numeric ID, including through the API).

| Organization | Role | Username | Password |
|---|---|---|---|
| Acme Corp | Instructor | `instructor` | `instructor12345` |
| Acme Corp | Student | `student` | `student12345` |
| Globex Institute | Instructor | `instructor2` | `instructor212345` |
| Globex Institute | Student | `student2` | `student212345` |
| *(platform-wide)* | Superuser | `admin` | `admin12345` |

`admin` has no organization — it's a platform operator that can see every
tenant, same as any real multi-tenant SaaS's support/ops account. Instructors
have `is_staff=True` and an "Instructors" group grant, so they can actually
author content at `/admin/` (scoped to their own org's courses only) — this
was a gap from Phase 1 that got fixed alongside the multi-tenant work, since
org-scoped admin access is meaningless if instructors can't reach the admin
at all.

Each org's demo course has a text lesson, a video lesson, a quiz, and a
document lesson. Video/document lessons have no file attached — upload one
via `/admin/` on the Lesson record to see playback and watch-progress
tracking. New public signups go through an org first
(`/accounts/register/<org-slug>/`, reached via the org picker at `/o/`) and
are always created as Students; instructor/admin accounts are granted via
`/admin/`.

## Where things are

- `apps/organizations` — `Organization` (tenant) model; `OrgScopedAdminMixin` used by every other app's Django admin to filter by the logged-in staff user's org (superusers see everything); public org picker + per-org course preview at `/o/`
- `apps/accounts` — custom User model with `role` and a required `organization` (nullable only for superusers), auth views
- `apps/tracking` — `LoginSession` (login→logout) and `ActivityLog` (fine-grained event stream); hooked into Django's login/logout signals
- `apps/courses` — Course/Section/Lesson/Quiz models, each course pinned to one organization; **authored via Django admin**, not a custom UI; catalog supports search (`?q=`) and instructor filtering, always scoped to the viewer's org
- `apps/enrollments` — Enrollment (with an optional `cohort` label, and an `organization` denormalized from the course for fast/defense-in-depth tenant scoping) + LessonProgress; `services.py` holds all completion-calculation logic — this is the single source of truth the web templates, the REST API, and the seed script all call into, so behavior can't drift between them; `emails.py` has the actual send logic, `tasks.py` wraps it for Celery dispatch; `send_reminders` management command nudges inactive students (`REMINDER_INACTIVITY_DAYS`, default 5)
- `apps/certificates` — PDF certificate generation (reportlab), dispatched via a Celery task when an enrollment hits 100%, which also sends the completion email
- `apps/discussions` — flat per-lesson Q&A (`Comment`), open to anyone enrolled in the course plus its instructor/admin
- `apps/dashboard` — instructor/admin view: roster (filterable by cohort), completion rate, "online now", recent activity feed, CSV bulk-enrollment (`/dashboard/bulk-enroll/`, existing accounts only, never creates users), and `/dashboard/analytics/` — a real lesson drop-off funnel and a 14-day daily-active-learners chart, computed from `ActivityLog`/`LessonProgress`, all org-scoped
- `apps/api` — JWT-authenticated REST API (`djangorestframework` + `simplejwt`) for a future mobile client: `POST /api/auth/token/`, `GET /api/courses/`, course detail, enroll, `GET /api/enrollments/mine/`, lesson heartbeat/complete/quiz-submit. Calls straight into `enrollments.services` — no duplicated business logic between the web app and the API
- `apps/sso` — per-organization enterprise SSO over generic OpenID Connect (works with Okta, Azure AD/Entra ID, Google Workspace, Auth0, etc. without provider-specific code); `SSOConnection` holds one org's IdP config; `/sso/<org-slug>/start/` → IdP → `/sso/callback/` provisions/logs in the user
- `apps/billing` — Stripe Checkout for paid courses (`Course.price_cents`); `Order` tracks each attempt; `/billing/webhook/` is the source of truth for fulfillment (never the checkout-success redirect, which isn't proof of payment on its own) and is idempotent against Stripe's at-least-once webhook delivery

## Email

Defaults to the console backend (prints to stdout) — see `.env.example` for
the SMTP settings to switch to real delivery.

## Async (Celery)

Certificate generation and all outbound email go through Celery tasks
(`apps/certificates/tasks.py`, `apps/enrollments/tasks.py`). With no
`CELERY_BROKER_URL` set, `CELERY_TASK_ALWAYS_EAGER` is on, so tasks run
synchronously in-process — the real task code executes, just without needing
Redis running locally. Set `CELERY_BROKER_URL` (e.g. to Redis) and run a
worker (`celery -A config worker -l info`) to make this genuinely
asynchronous in production.

## Tests

`python manage.py test` — currently covers the SSO and billing integrations
(mocked IdP/Stripe boundary; see the caveat above). Nothing else in the app
has automated tests yet.

## Not yet built (see ARCHITECTURE.md roadmap)

Cloud video storage/CDN, threaded discussion replies, per-org
branded/subdomain URLs (registration is currently
`/accounts/register/<org-slug>/` rather than a distinct subdomain per
tenant), subscription/recurring billing (only one-time course purchase is
implemented — recurring org-wide access would need Stripe Subscription
objects and renewal/cancellation webhook handling on top of this), SAML
(only OIDC is implemented for SSO — covers most modern enterprise IdPs but
not a IdP that's SAML-only).
