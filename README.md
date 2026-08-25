# Student-tracker

An LMS-style platform for tracking student logins, course activity, and course
completion — video/document/quiz lessons, per-lesson watch/read/quiz progress,
and auto-issued certificates on 100% completion.

See [ARCHITECTURE.md](ARCHITECTURE.md) for the full system design. This repo
currently implements **Phase 1** as a single Django project — no Celery/Redis/
DRF/S3 yet; certificate PDFs render synchronously and media is stored on local
disk. That's a deliberate pilot-scale simplification, not a change of plan —
the scale-up path is still the one described in ARCHITECTURE.md.

## Setup

```
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt

python manage.py migrate
python manage.py seed_demo    # creates demo users + a sample course
python manage.py runserver
```

Visit http://127.0.0.1:8000/

## Demo accounts (from `seed_demo`)

| Role | Username | Password |
|---|---|---|
| Admin | `admin` | `admin12345` |
| Instructor | `instructor` | `instructor12345` |
| Student | `student` | `student12345` |

The demo course ("Workplace Data Literacy") has a text lesson, a video lesson,
a quiz, and a document lesson. The video/document lessons have no file
attached — upload one via `/admin/` on the Lesson record to see playback and
watch-progress tracking. New public signups (`/accounts/register/`) are
always created as Students; instructor/admin accounts are granted via
`/admin/`.

## Where things are

- `apps/accounts` — custom User model with `role` (student/instructor/admin), auth views
- `apps/tracking` — `LoginSession` (login→logout) and `ActivityLog` (fine-grained event stream); hooked into Django's login/logout signals
- `apps/courses` — Course/Section/Lesson/Quiz models; **authored via Django admin**, not a custom UI (per the roadmap's "use admin as instructor UI for v0")
- `apps/enrollments` — Enrollment + LessonProgress; `services.py` holds all completion-calculation logic (video watch %, doc mark-as-read, quiz scoring, course completion rollup)
- `apps/certificates` — PDF certificate generation (reportlab), issued automatically when an enrollment hits 100%
- `apps/dashboard` — instructor/admin view: roster, completion rate, "online now", recent activity feed

## Not yet built (see ARCHITECTURE.md roadmap)

Scored quiz retakes, notifications, bulk enrollment, cloud video storage/CDN,
Celery for async certificate generation, a DRF API for a future mobile client,
multi-tenant/SSO.
