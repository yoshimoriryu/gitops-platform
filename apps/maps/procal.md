# Project Cost Calculator

Project Cost Calculator (Procal) is an internal tool for building, submitting, and approving project cost estimates. Project managers assemble estimates from a rate card (role × seniority × hours) and multipliers; approvers review and approve or reject them; admins manage users. The web app is live at `procal.example.com`, and a companion iOS app gives approvers a native review inbox.

## Services

| Service      | Codename | Role                                                         | Stack                                                        |
| ------------ | -------- | ------------------------------------------------------------ | ------------------------------------------------------------ |
| Frontend     | `maps`   | Homepage, login page, PM dashboard, PM estimate creation, web approver inbox, admin user management | Next.js 15 (App Router) + React 18 + TypeScript + Tailwind CSS + Vitest |
| Backend      | `dora`   | Auth, estimates, approvals, admin, rate card; publishes outbound email events to SQS | Python + FastAPI + SQLAlchemy async + asyncpg (PostgreSQL on AWS RDS) |
| Email worker | `boots`  | SQS consumer — sends login-code, approval-request, and decision-notification emails over SMTP | Go 1.22 + `aws-sdk-go-v2` (SQS) + `net/smtp`                 |
| iOS app      | `diego`  | Native approver app — review inbox, approve/reject, email-OTP sign-in. TestFlight-only, approver-only | SwiftUI, iOS 16+, `URLSession` + async/await, Keychain, XCTest |

`maps` runs as a Node server on port 3000 and acts as a **BFF**: server components and route handlers call `dora` over HTTP using cookie-bound helpers in `lib/`, so the browser never talks to `dora` directly. `diego` reaches `dora` through the `maps` pass-through proxy at `https://procal.example.com/api/v1/*`.

## Auth Flow (Email + 6-digit code)

The same email-OTP flow serves both web (`maps`) and iOS (`diego`).

1. User enters their email on `/login` (web) or the diego sign-in screen.
2. The client forwards to `dora` `POST /auth/request-login`.
3. `dora` looks up the email. If a registered user exists, it marks any prior unused codes used, generates a one-time 6-digit code (TTL 15 minutes, single-use), stores it in `login_tokens`, and publishes a `login_code` message to SQS. The response is always `200` regardless of whether the email is registered (to avoid email-enumeration leaks).
4. `boots` consumes the SQS message and emails the code as plain text — **no link**. Subject: "Your Procal login code".
5. User types the 6-digit code into the second step of the sign-in form. The client calls `dora` `POST /auth/verify-code` with `{email, code}`. dora marks the code used and issues a JWT (HS256, 60 min).
6. Content negotiation on the verify endpoint:
   - **Web (`maps`)** doesn't send an `Accept` header — dora replies with `Set-Cookie: dora_jwt=…` (HttpOnly).
   - **iOS (`diego`)** sends `Accept: application/json` — dora replies with `{access_token, token_type, user}` in the body. diego stores the token in the Keychain.
7. `POST /auth/logout` clears the cookie. `GET /auth/me` returns the current user.

## Approval Workflow

1. PM creates an estimate in maps (status: `Draft`).
2. PM fills in line items (role × seniority × hours) and applies multipliers, then picks an approver from the list of users with role `approver` and clicks **Create new estimate**. Estimate → `Submitted`.
3. `dora` writes an `approvals` row (status `pending`) and publishes an `approval_request` message to SQS.
4. `boots` emails the approver a notification — no token, no URL — telling them to open the diego iOS app or the web inbox.
5. The approver opens diego (or the web inbox at `/approvals`), reviews the estimate, and either **approves** (optional comment) or **rejects** (comment required).
6. `dora` flips the estimate to `Approved` or `Rejected`, writes an audit-log entry, and publishes an `approval_decision` message to SQS. `boots` emails the PM with the result.
7. The PM's dashboard reflects the new status, showing the rejection reason (or the approve comment when present).

State machine: `Draft → Submitted → Approved | Rejected`. One approver per estimate.

## Roles

| Role       | Capabilities                                                 |
| ---------- | ------------------------------------------------------------ |
| `admin`    | Add/remove users and assign roles. Cannot create or approve estimates. |
| `pm`       | Create, edit (while `Draft`), and submit estimates. View own estimates + audit log. |
| `approver` | Sign in with email + 6-digit code. Review the approval inbox (web at `/approvals`, or the diego iOS app) and approve / reject each submitted estimate. Rejection requires a comment. |

- One role per user.
- Users are pre-registered by an Admin before they can log in. Login attempts by unregistered emails return `200` with no email sent.
- On dora startup, `seed.py` upserts a default admin, PM, and approver from `BOOTSTRAP_*` env vars. Admin wins on email collision.

## Rate card — seed values (placeholder; Admin overrides before live use)

Seeded by `dora/seed.py` on first run. All values are IDR/hour.

| Role              |  Junior |     Mid |  Senior |    Lead |
| ----------------- | ------: | ------: | ------: | ------: |
| Backend Engineer  | 150,000 | 250,000 | 400,000 | 550,000 |
| Frontend Engineer | 140,000 | 240,000 | 380,000 | 530,000 |
| iOS Engineer      | 160,000 | 260,000 | 420,000 | 570,000 |
| Android Engineer  | 155,000 | 255,000 | 410,000 | 560,000 |
| QA Engineer       | 120,000 | 200,000 | 320,000 | 450,000 |
| Project Manager   | 130,000 | 220,000 | 360,000 | 500,000 |
| UI/UX Designer    | 125,000 | 210,000 | 340,000 | 480,000 |
| DevOps Engineer   | 160,000 | 270,000 | 430,000 | 580,000 |

## Multipliers — seed values
Seeded by `dora/seed.py` on first run. Factors are additive (e.g. `0.20` → +20%).

| Name                     | Factor | Description                        |
| ------------------------ | -----: | ---------------------------------- |
| Rush Delivery            |  +0.20 | Additional 20% for rush timelines  |
| Government Client        |  +0.15 | Additional 15% compliance overhead |
| Warranty Support (3mo)   |  +0.10 | Post-delivery support for 3 months |
| Discount (Early Partner) |  -0.10 | 10% discount for early partners    |
