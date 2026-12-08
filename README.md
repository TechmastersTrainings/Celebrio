# TechMasters Digital Celebrations

> Digital invitation intake, production workflow, and delivery platform for **TechMasters Innovations Private Limited**.

---

## 1. Project Overview

TechMasters Digital Celebrations is a managed digital invitation service platform where customers submit celebration requirements and the TechMasters creative team handles design, interactive web layouts, revisions, preview approval, payment coordination, and final delivery.

### Three Primary Portals

1. **Customer Portal (`/`, `/designs`, `/catalog`, `/wizard`, `/offers`, `/tracking`)**
   - Browse occasion packages, sample designs, and active offers.
   - Multi-step invitation requirement intake supporting occasion-specific forms, optional physical card uploads with OCR extraction, unlimited media uploads, automatic discounts, and coupon validation.
   - Live order tracking, protected tokenized preview review, revision requests, and final deliverable downloads.

2. **Developer Workspace (`/developers`)**
   - ServiceNow-style operational console for verified creative developers and video specialists.
   - Queue management, structured occasion specifications, original customer media inspection, protected draft publishing, revision handling, and resolution deliverables.

3. **Admin Portal (`/admin`)**
   - Operational control center for order governance, developer approvals, ticket assignment, coupon and offer rules, callback task tracking, payment reconciliation, publishing authorization, and immutable audit logs.

---

## 2. Technology Stack

- **Frontend:** React 18, TypeScript, Vite, Plain CSS with custom design tokens.
- **Backend:** Python, Django, Django REST Framework, SimpleJWT.
- **Database:** Neon Lakebase Postgres (`DATABASE_URL` pooled runtime + `DATABASE_URL_UNPOOLED` direct migrations), with automatic SQLite fallback for isolated CI test runs.
- **Asynchronous & Media Pipeline:** Celery, Redis, ReportLab, Pillow.
- **Deployment:** Vercel (frontend SPA & public invitation viewer) and containerized Python / Render (backend API).

---

## 3. Repository Structure

```text
.
├── docs/                       # Architecture, database, API, security, and workflow specs
├── backend/                    # Django REST Framework API & domain apps
│   ├── celebrio/               # Core Django settings, URLs, WSGI, and Neon DB configuration
│   ├── apps/
│   │   ├── accounts/           # Authentication, roles, customer sessions, developer profiles
│   │   ├── catalog/            # Occasions, packages, templates, and seed commands
│   │   ├── orders/             # Intake wizard APIs, OCR, coupons, callbacks, assets
│   │   ├── tickets/            # Ticket lifecycle, status history, internal notes
│   │   ├── assignments/        # Queue claiming and assignment rules
│   │   ├── designs/            # Watermarked preview drafts and revision requests
│   │   ├── video_production/   # Video production tasks
│   │   ├── payments/           # Payment orders and verification
│   │   ├── publishing/         # Public invitation pages and QR codes
│   │   ├── locations/          # Venue directory and location lookup
│   │   ├── notifications/      # Best-effort transactional email notifications
│   │   └── audit/              # Immutable central activity log
│   └── tests/                  # Automated backend test suite
├── frontend/                   # React + Vite + TypeScript client application
├── neon.ts                     # Neon branch and database policy configuration
├── docker-compose.yml          # Local multi-service container orchestration
└── vercel.json                 # Frontend hosting and SPA rewrite rules
```

---

## 4. Technical Documentation Library

Architectural and engineering specifications are maintained under [`docs/`](./docs):

- [01. Business Requirements Document](./docs/01_BUSINESS_REQUIREMENTS_DOCUMENT.md)
- [02. System Architecture Document](./docs/02_SYSTEM_ARCHITECTURE_DOCUMENT.md)
- [03. Functional Requirements Specification](./docs/03_FUNCTIONAL_REQUIREMENTS_SPECIFICATION.md)
- [04. Role and Permission Matrix](./docs/04_ROLE_AND_PERMISSION_MATRIX.md)
- [05. Ticket Lifecycle & State Transitions](./docs/05_TICKET_LIFECYCLE_AND_STATE_TRANSITIONS.md)
- [06. Assignment Logic & Concurrency Engine](./docs/06_FIFO_ASSIGNMENT_LOGIC.md)
- [07. Database Design & ERD](./docs/07_DATABASE_DESIGN_AND_ERD.md)
- [08. API Specification](./docs/08_API_SPECIFICATION.md)
- [09. UI/UX Sitemap & Screens](./docs/09_UI_UX_SITEMAP_AND_SCREENS.md)
- [10. Security Architecture](./docs/10_SECURITY_ARCHITECTURE.md)
- [11. Audit and Activity Logging](./docs/11_AUDIT_AND_ACTIVITY_LOGGING.md)
- [12. Deployment Architecture](./docs/12_DEPLOYMENT_ARCHITECTURE.md)
- [13. Development Roadmap](./docs/13_DEVELOPMENT_ROADMAP.md)
- [14. Testing Strategy & Acceptance Criteria](./docs/14_TESTING_AND_ACCEPTANCE_CRITERIA.md)
