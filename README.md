# Student-tracker

An LMS-style platform for tracking student logins, course activity, and course
completion — video/document/quiz lessons, per-lesson watch/read/quiz progress,
and auto-issued certificates on 100% completion. Multi-tenant: every course,
enrollment, and dashboard view is scoped to an organization.

See [ARCHITECTURE.md](ARCHITECTURE.md) for the full system design. This repo
implements **Phase 1, 2, and most of Phase 3** as a single Django project — no
Redis/S3 required to run it; Celery tasks default to synchronous "eager" mode
and media is stored on local disk. That's a deliberate pilot-scale
simplification, not a change of plan — the scale-up path (real broker, cloud
storage/CDN) is still the one described in ARCHITECTURE.md.

**Not built:** SSO and payments/subscriptions (the other two Phase 3 items).
Both need a real third-party account — an identity provider (Okta/Azure
AD/Google Workspace) and a Stripe account — to implement and test against.
Building that integration with placeholder credentials would produce code
that looks done but is unverified, so it's left out rather than faked; ask if
you want it scaffolded once you have credentials to test against.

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

## Not yet built (see ARCHITECTURE.md roadmap)

SSO, payments/subscriptions (see the note at the top), cloud video
storage/CDN, threaded discussion replies, per-org branded/subdomain URLs
(registration is currently `/accounts/register/<org-slug>/` rather than a
distinct subdomain per tenant).
