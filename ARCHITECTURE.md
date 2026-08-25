# Student Tracker — LMS Platform Architecture

A Udemy-style e-learning platform: courses made of videos/documents/quizzes, student
login/logout + activity logging, and per-student course completion tracking.

**Target profile:** Python-led team, pilot scale (~1,000 students), video hosted on
cloud object storage + CDN (S3/CloudFront or Azure Blob/CDN), designed to scale up
later without a rewrite.

---

## 1. Scope

### MVP (Phase 1 — pilot)
- Student / Instructor / Admin accounts with role-based access
- Course catalog: courses → sections → lessons (video, document/PDF, text, quiz)
- Video playback with per-lesson watch-progress tracking
- Login/logout session logging + activity (heartbeat) logging
- Course completion % per student, auto-computed from lesson progress
- Admin dashboard: who's enrolled, who's active, completion rates
- Certificate generation on 100% completion

### Phase 2
- Quizzes/assignments with scoring, retakes
- Email notifications (enrollment, completion, reminders)
- Discussion/Q&A per lesson
- Search + filtering in catalog
- Bulk enrollment (CSV import), cohorts/batches

### Phase 3 (scale-out)
- Multi-tenant support (multiple orgs)
- Analytics pipeline (drop-off funnels, engagement heatmaps)
- Mobile app via the same API
- SSO (SAML/OAuth), payments/subscriptions

---

## 2. User Roles

| Role | Capabilities |
|---|---|
| **Student** | Browse catalog, enroll, watch/read lessons, take quizzes, see own progress, download certificate |
| **Instructor** | Create/edit own courses, upload content, view analytics for own courses |
| **Admin** | Everything: manage users, all courses, view all logs/reports, issue/revoke access |

---

## 3. High-Level Architecture

```mermaid
flowchart TB
    subgraph Client
        Browser["Browser SPA / Django templates + HTMX"]
    end

    subgraph Edge
        CDN["CDN (CloudFront / Azure CDN)\nserves video + static assets via signed URLs"]
    end

    subgraph App["Application Layer (Django)"]
        API["Django + DRF\n(auth, courses, progress, admin API)"]
        Worker["Celery Workers\n(video transcode, email, certificate PDF)"]
    end

    subgraph Data
        PG[("PostgreSQL\nusers, courses, progress, logs")]
        Redis[("Redis\nsessions/cache + Celery broker")]
        S3[("Object Storage (S3 / Azure Blob)\nraw + transcoded video, docs")]
    end

    Browser -- HTTPS --> API
    Browser -- signed URL playback --> CDN --> S3
    API --> PG
    API --> Redis
    API -- enqueue jobs --> Redis --> Worker
    Worker --> S3
    Worker --> PG
```

**Flow in short:** browser talks to Django/DRF for everything except actual media
bytes; media is uploaded to object storage and streamed back through the CDN with
short-lived signed URLs so raw S3/Blob URLs are never exposed.

---

## 4. Tech Stack

| Layer | Choice | Why |
|---|---|---|
| Backend framework | **Django 5 + Django REST Framework** | Batteries-included (auth, admin, ORM, migrations) — fastest path for a Python dev to a secure LMS; built-in admin doubles as an internal ops console for free |
| Frontend | **Django templates + HTMX + Alpine.js** for pilot; React (Vite) later if you outgrow server-rendered pages | Keeps the pilot to one codebase/one language mental model; DRF API is there from day 1 so a React/mobile front end can be added later without backend changes |
| Database | **PostgreSQL** | Relational integrity for enrollments/progress; JSONB for flexible fields (quiz answers, activity metadata) |
| Cache / session store / queue broker | **Redis** | Sessions, rate limiting, Celery broker |
| Background jobs | **Celery + Redis** | Video transcoding kickoff, certificate PDF generation, email/notifications |
| Object storage | **S3 (or Azure Blob)** | Durable storage for raw + transcoded video, PDFs, slides |
| CDN | **CloudFront (or Azure CDN)** | Signed-URL video delivery, low latency, offloads bandwidth from app servers |
| Transcoding | **AWS MediaConvert / Elastic Transcoder** (or `ffmpeg` in a Celery worker for pilot) | Adaptive bitrate (HLS) so video doesn't buffer on slow connections |
| Auth | Django auth + **JWT (SimpleJWT)** for API/SPA, session auth for server-rendered pages | Supports both a browser client and future mobile clients |
| Deployment | Docker Compose (pilot) → AWS ECS/Fargate or Azure App Service (scale) | Start simple, same containers move up without a rewrite |
| Monitoring | Sentry (errors) + CloudWatch/Azure Monitor (infra) | Minimum viable observability from day 1 |

---

## 5. Data Model

```mermaid
erDiagram
    USER ||--o{ ENROLLMENT : has
    USER ||--o{ LOGIN_SESSION : has
    USER ||--o{ ACTIVITY_LOG : generates
    USER {
        uuid id PK
        string email
        string password_hash
        string full_name
        string role "student|instructor|admin"
        datetime date_joined
        bool is_active
    }

    COURSE ||--o{ SECTION : contains
    COURSE ||--o{ ENROLLMENT : has
    COURSE {
        uuid id PK
        string title
        text description
        uuid instructor_id FK
        string status "draft|published|archived"
        datetime created_at
    }

    SECTION ||--o{ LESSON : contains
    SECTION {
        uuid id PK
        uuid course_id FK
        string title
        int order
    }

    LESSON {
        uuid id PK
        uuid section_id FK
        string title
        string content_type "video|document|text|quiz"
        string storage_key "S3/Blob object key"
        int duration_seconds "for video"
        int order
    }

    ENROLLMENT ||--o{ LESSON_PROGRESS : tracks
    ENROLLMENT {
        uuid id PK
        uuid user_id FK
        uuid course_id FK
        datetime enrolled_at
        datetime completed_at
        float completion_pct
        string certificate_url
    }

    LESSON_PROGRESS {
        uuid id PK
        uuid enrollment_id FK
        uuid lesson_id FK
        string status "not_started|in_progress|completed"
        float watched_pct "video only"
        int last_position_seconds "resume point"
        datetime first_accessed_at
        datetime completed_at
    }

    LOGIN_SESSION {
        uuid id PK
        uuid user_id FK
        datetime login_at
        datetime logout_at
        string ip_address
        string user_agent
        string device_type
    }

    ACTIVITY_LOG {
        uuid id PK
        uuid user_id FK
        uuid lesson_id FK "nullable"
        string event_type "login|logout|lesson_view|video_heartbeat|quiz_submit|download"
        jsonb metadata
        datetime created_at
    }

    QUIZ ||--o{ QUESTION : contains
    LESSON ||--o| QUIZ : "content_type=quiz"
    QUIZ {
        uuid id PK
        uuid lesson_id FK
        int passing_score_pct
    }
    QUESTION {
        uuid id PK
        uuid quiz_id FK
        text question_text
        jsonb options
        string correct_answer
    }
```

**Why both `LOGIN_SESSION` and `ACTIVITY_LOG`:** login/logout is a coarse session
record (for "who's currently active" and total time-on-platform reports); the
activity log is a fine-grained event stream (per-lesson views, video heartbeats,
quiz submissions) that both drives progress calculation and gives you an audit
trail / analytics feed. Keeping them separate keeps the session table small and
query-fast while the activity log can grow large and be partitioned/archived later.

---

## 6. Tracking Mechanisms

### 6.1 Login / logout / activity
- On login: create a `LOGIN_SESSION` row (`login_at`, IP, user agent) and log an
  `ACTIVITY_LOG` event `login`.
- On logout (explicit logout, or session expiry via a scheduled cleanup job): set
  `logout_at`, log `logout` event.
- While a student is on a lesson page, the client sends a lightweight
  **heartbeat** (e.g. every 15–30s via `fetch()`/HTMX polling) with
  `{lesson_id, position_seconds}` → logged as `video_heartbeat` activity and used
  to update `LESSON_PROGRESS.last_position_seconds` / `watched_pct`.
- A `last_seen_at` field (cache in Redis, flushed to Postgres periodically) gives
  you "currently online" without hammering the DB on every heartbeat.

### 6.2 Course completion
- **Video lesson:** mark `completed` once `watched_pct >= 90%` (configurable
  threshold — avoids requiring the literal last frame, since some players never
  fire a clean "ended" event).
- **Document lesson:** mark `completed` on scroll-to-end or explicit "Mark as
  read" action, logged as an activity event.
- **Quiz lesson:** mark `completed` when `score >= passing_score_pct`.
- **Course-level `completion_pct`:** recomputed (via a Django signal or a Celery
  task triggered on each `LESSON_PROGRESS` update) as
  `completed_lessons / total_lessons` for that course's enrollment.
- When `completion_pct` hits 100%, set `ENROLLMENT.completed_at`, enqueue a
  Celery task to render a certificate PDF and store it in object storage, and
  optionally send a congratulations email.

### 6.3 Video delivery & protection
- Instructor/admin uploads raw video → stored in a `raw/` bucket prefix → Celery
  task transcodes to HLS (multiple bitrates) → output stored in `processed/`.
- Playback requests get a **short-lived signed CloudFront/Blob SAS URL** (e.g.
  5–15 min expiry) so links can't be shared/scraped long-term; this is "good
  enough" protection for an internal training pilot, not DRM-grade.

---

## 7. API Design (representative endpoints)

```
POST   /api/auth/login/                  → JWT + creates LOGIN_SESSION
POST   /api/auth/logout/                 → closes LOGIN_SESSION
GET    /api/courses/                     → catalog (published courses)
GET    /api/courses/{id}/                → course detail incl. sections/lessons
POST   /api/courses/{id}/enroll/         → creates ENROLLMENT
GET    /api/enrollments/mine/            → my courses + completion_pct
GET    /api/lessons/{id}/                → lesson detail + signed content URL
POST   /api/lessons/{id}/heartbeat/      → {position_seconds} → updates progress
POST   /api/lessons/{id}/complete/       → explicit mark-complete (docs)
POST   /api/quizzes/{id}/submit/         → {answers[]} → score + progress update
GET    /api/enrollments/{id}/certificate/→ signed download URL
GET    /api/admin/reports/activity/      → admin: login/activity report (filters: date range, user, course)
GET    /api/admin/reports/completion/    → admin: completion rates per course
```

---

## 8. Security Considerations
- Passwords via Django's built-in hasher (PBKDF2/Argon2); enforce password policy.
- HTTPS everywhere; HSTS.
- RBAC enforced at the DRF permission-class level, not just in the UI.
- Signed, short-expiry URLs for all media — never expose raw storage URLs.
- Rate limiting on auth endpoints (`django-ratelimit` or DRF throttling).
- CSRF protection on server-rendered forms; CORS locked to known origins for the API.
- Audit trail via `ACTIVITY_LOG` — who accessed what, when.
- PII (email, name) encrypted at rest if the storage layer supports it; regular
  Postgres backups.

---

## 9. Deployment Plan

**Pilot (≤1,000 students):**
- Single Docker Compose stack: `web` (Django+Gunicorn), `worker` (Celery),
  `beat` (Celery scheduler for cleanup/report jobs), `redis`, `postgres` — on one
  VM (or AWS Lightsail/EC2 t3.medium / Azure equivalent).
- S3 (or Azure Blob) + CloudFront (or Azure CDN) for media, separate from the VM.
- Managed Postgres (RDS/Azure Database for PostgreSQL) recommended even at pilot
  scale — backups/patching for free.

**Scale-up path (no rewrite needed):**
- Move `web`/`worker` to ECS Fargate or Azure App Service, autoscale on CPU/queue depth.
- Postgres → read replicas for reporting queries.
- Redis → managed (ElastiCache/Azure Cache for Redis).
- `ACTIVITY_LOG` grows fastest — partition by month or move to a
  time-series/analytics store (e.g. ship to a warehouse via a periodic export)
  once it's large.

---

## 10. Suggested Project Structure

```
student-tracker/
├── config/                  # Django project settings (settings/, urls.py, wsgi/asgi)
├── apps/
│   ├── accounts/             # custom User model, auth, roles
│   ├── courses/               # Course, Section, Lesson, Quiz, Question
│   ├── enrollments/            # Enrollment, LessonProgress, completion logic
│   ├── tracking/                # LoginSession, ActivityLog, heartbeat endpoint
│   ├── certificates/             # PDF generation
│   └── api/                       # DRF serializers/viewsets/routers per app
├── workers/
│   └── tasks.py               # Celery tasks: transcode, certificate, email, cleanup
├── static/ , templates/       # if using Django templates + HTMX
├── media_pipeline/            # ffmpeg/transcode helper scripts (pilot) 
├── docker-compose.yml
├── requirements.txt
└── manage.py
```

---

## 11. Build Order (roadmap)

1. `accounts` app — custom User model, roles, login/logout, `LOGIN_SESSION` capture
2. `courses` app — models + admin CRUD (use Django admin as instructor UI for v0!)
3. Public catalog + enroll flow → `ENROLLMENT`
4. Lesson player (video via signed URL, doc viewer) + heartbeat endpoint → `LESSON_PROGRESS`
5. Completion % calculation + certificate generation
6. Admin reporting views (activity log, completion dashboard)
7. Quizzes
8. Polish: notifications, search, CSV bulk-enroll

---

*Assumptions: Python/Django-centric stack, cloud object storage + CDN for video,
pilot scale up to ~1,000 students, scaling path included but not built up front.*
