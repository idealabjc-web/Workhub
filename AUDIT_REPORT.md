# Comprehensive Technical Audit & Architectural Review
## LOTUS-HR Management System & Employee Portal

**Document Version**: 1.0.0  
**Audit Scope**: Full Codebase (`backend/` FastAPI + `frontend/` React TypeScript + Supabase PostgreSQL)  
**Roles Assumed**: Senior Full-Stack Architect, Security Auditor, QA Engineer & Senior HRMS Developer (10+ Years Experience)  
**Classification**: Proprietary & Confidential Technical Evaluation  

---

## Executive Summary

A comprehensive architectural, security, database, and quality assurance audit was conducted on the **LOTUS-HR Management System**. The system currently operates as a full-stack platform featuring:
- Employee self-service check-in/check-out with GPS geofencing (Haversine formula within office radii).
- Employee leave requests, quota views, and approval workflows.
- Administrative expense tracking, payroll calculations, and announcements.
- Single-page application (SPA) frontend in React 18 / Vite with an ASGI backend in FastAPI deployed with Mangum for serverless and Docker Compose for local containerization.

While the system successfully addresses baseline daily HR operations for small office setups, this audit has uncovered **critical security vulnerabilities (including hardcoded production database credentials, multiple authentication bypass backdoors, broken role-based access control, and self-service salary manipulation)**, **catastrophic data loss risks in deployment scripts**, **database structural debt (unindexed queries and floating-point financial representations)**, and **architectural bottlenecks that will impede scaling past 50 employees**.

This document outlines all findings, deep-dive architectural risk analyses, security vulnerability traces, database remediation guidelines, missing enterprise HR capabilities, and a phased transition roadmap.

---

## Table of Contents

1. [Understanding the Existing Application Architecture](#1-understanding-the-existing-application-architecture)
2. [Comprehensive Code Audit](#2-comprehensive-code-audit)
3. [Architectural Drawbacks & Future Risk Analysis (Deep-Dive)](#3-architectural-drawbacks--future-risk-analysis)
4. [Security Audit (High Priority)](#4-security-audit)
5. [Database & Persistence Audit](#5-database--persistence-audit)
6. [HRMS Functional & Feature Gap Review](#6-hrms-functional--feature-gap-review)
7. [UI/UX & Frontend Engineering Audit](#7-uiux--frontend-engineering-audit)
8. [QA & Test Engineering Audit](#8-qa--test-engineering-audit)
9. [Performance & Latency Optimization](#9-performance--latency-optimization)
10. [Production Readiness & Deployment Checklist](#10-production-readiness--deployment-checklist)
11. [Scalability Roadmap (10 → 1,000+ Employees)](#11-scalability-roadmap-10--1000-employees)

---

## 1. Understanding the Existing Application Architecture

### 1.1 Architecture & Component Topology

```mermaid
flowchart TD
    subgraph Client ["Client Browser (React 18 + Vite + Tailwind)"]
        SPA["SPA Router & Views (Attendance, Leaves, Expenses, Payroll, etc.)"]
        AuthCtx["AuthContext (LocalStorage Bearer Token)"]
        AxiosClient["Axios Client (HTTP Interceptor)"]
    end

    subgraph BackendGateway ["API Gateway & Application Server"]
        FastAPIApp["FastAPI Application (Version 2.1.0)"]
        MangumAdapter["Mangum ASGI Serverless Adapter"]
        CORSMw["Custom CORS & Exception Middleware"]
        AuthDeps["app.deps (Role Checker & Approver Whitelists)"]
        Routers["18 API Routers (/api/auth, /attendance, /leaves, /expenses, etc.)"]
    end

    subgraph Persistence ["Persistence & External Services"]
        SQLA["SQLAlchemy 2.0 ORM Engine"]
        PG[("PostgreSQL Database (Supabase Cloud Pooler)")]
        GoogleOAuth["Google Identity OAuth2 API"]
        Storage["Supabase S3 Object Storage"]
    end

    SPA --> AuthCtx
    AuthCtx --> AxiosClient
    AxiosClient -->|"HTTP Bearer JWT / JSON"| FastAPIApp
    MangumAdapter --> FastAPIApp
    FastAPIApp --> CORSMw
    CORSMw --> Routers
    Routers --> AuthDeps
    AuthDeps --> SQLA
    Routers --> SQLA
    SQLA -->|"Connection Pooling / NullPool"| PG
    Routers -.->|"Token Verification"| GoogleOAuth
    Routers -.->|"REST Upload"| Storage
```

### 1.2 Technology Stack
* **Frontend**:
  - React 18.3, Vite 5.4, TypeScript 5.5.
  - Styling: TailwindCSS 3.4 with custom dark mode support.
  - State & Networking: React Context API, Axios 1.7 (`api/client.ts`).
  - Libraries: Lucide React (icons), Recharts 2.12 (visualizations), SheetJS / `xlsx` 0.18 (client-side Excel importing).
* **Backend**:
  - Python 3.12+, FastAPI 0.115, Pydantic v2 (validation & serialization).
  - Database Driver & ORM: SQLAlchemy 2.0.35, Psycopg2-binary 2.9.12.
  - Auth: Python-Jose (JWT encoding/decoding), Bcrypt (password hashing).
  - Serverless Bridge: Mangum 0.19 (`api/index.py`).
* **Database & Hosting**:
  - Primary Database: PostgreSQL 16 hosted on Supabase (ap-south-1).
  - Hosting: Vercel Serverless Function (`vercel.json`) with Docker Compose alternative (`docker-compose.yml`).

### 1.3 Core Data Flows & Perspectives
1. **Employee Perspective**:
   - Authentication via credentials or Google OAuth.
   - Profile completion and onboarding wizard (`/onboard`).
   - Daily Check-in / Check-out with GPS radius verification (80-meter Haversine calculation against branch headquarters).
   - Leave applications with balance lookups.
   - Announcements, holiday calendars, moments, and company directory.
2. **Administrator & HR Perspective**:
   - Attendance management grid: Direct cell editing (Pagara-style grid), status overrides, attendance finalization by month.
   - Leave approvals: Executive review and balance recalculation.
   - Expense verification and approval.
   - Payroll generation, salary slip issuance, and revenue tracking.
   - Employee lifecycle management: Profile updates, document uploads, department/team assignments.

---

## 2. Comprehensive Code Audit

### 2.1 Code Quality & Maintainability Issues
* **Monolithic God-Components**:
  - Frontend components have grown excessively large:
    - [Attendance.tsx](file:///c:/Users/ADMIN/Desktop/hr_portal/frontend/src/pages/Attendance.tsx): **1,318 lines**.
    - [EmployeeProfile.tsx](file:///c:/Users/ADMIN/Desktop/hr_portal/frontend/src/pages/EmployeeProfile.tsx): **1,049 lines**.
    - [Expenses.tsx](file:///c:/Users/ADMIN/Desktop/hr_portal/frontend/src/pages/Expenses.tsx): **843 lines**.
    - [Leaves.tsx](file:///c:/Users/ADMIN/Desktop/hr_portal/frontend/src/pages/Leaves.tsx): **823 lines**.
  - Backend controllers:
    - [attendance.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/routers/attendance.py): **876 lines**.
    - [employees.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/routers/employees.py): **366 lines**.
  *Impact*: These files combine data fetching, business rules, modal state, Excel import logic, SVG generation, and error handling. Minor edits in one feature risk breaking unrelated workflows.
* **Redundant & Dead Code**:
  - Duplicate routes: `GET /api/departments` is defined in both [departments.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/routers/departments.py) and [teams.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/routers/teams.py#L38-L47).
  - Inconsistent enums: `PriorityEnum` in [models.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/models.py#L94-L100) contains both `NORMAL` and `MEDIUM` for the same semantic meaning.
  - In [deps.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/deps.py#L102-L122), `is_expense_approver_user` simply delegates to `is_leave_approver_user`, but defines 4 unused module constants (`EXPENSE_APPROVER_USER_ID`, etc.).
* **Internal Stack Trace Leakage**:
  - In [main.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/main.py#L173-L182), the HTTP error middleware traps all unhandled exceptions and outputs:
    ```python
    response = JSONResponse(
        status_code=500,
        content={"detail": str(exc)},
    )
    ```
  *Impact*: Uncaught database errors, SQL syntax errors, or schema validation failures expose raw SQL queries, file system paths, and internal variables to clients.

### 2.2 Architectural Deficiencies
* **Absence of a Service / Domain Layer**:
  Routers directly manipulate SQLAlchemy queries and trigger external side-effects. For instance, in [leaves.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/routers/leaves.py#L127-L193), `sync_employee_leave_balances` performs database commits inside a read-only `GET /balances` endpoint.
* **Tight Coupling to Specific Persons in Code**:
  Business rules hardcode specific personal email addresses (`dr.prasadkovvuru@gmail.com`, `alluriroshitha999@gmail.com`), personal employee IDs, and names (`sruthi reddy`, `safura tahseen`) across multiple backend files.

---

## 3. Architectural Drawbacks & Future Risk Analysis

Below is an in-depth analysis of 6 key architectural design decisions, evaluated using the 8-factor risk framework:

```
Factor Framework:
1. Current Approach  2. Why Problematic  3. Classification  4. Failure Conditions
5. Failure Symptoms  6. Impact Severity 7. Recommended Alternative  8. Fix Timeline
```

---

### Drawback 1: Startup & Cold-Start DDL Execution (`init_db`)
1. **Current Approach**: In [main.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/main.py#L31-L140) and [api/index.py](file:///c:/Users/ADMIN/Desktop/hr_portal/api/index.py#L27-L28), `Base.metadata.create_all` and a series of raw SQL `ALTER TABLE` statements are executed synchronously inside `init_db()` upon every server startup and every serverless cold start.
2. **Why Problematic**: Database migrations must be managed through deterministic, versioned migration scripts outside the request/response lifecycle. Running schema mutations on web process boot causes table locking, race conditions, and extended cold starts.
3. **Classification**: **Actual Production Issue**.
4. **Failure Conditions**: Multiple serverless lambdas or container instances spinning up concurrently under high morning check-in traffic.
5. **Failure Symptoms**: PostgreSQL deadlocks (`OperationalError: deadlock detected`), connection pool exhaustion, and request timeouts of 10–15 seconds during cold starts.
6. **Impact Severity**: **High**.
7. **Recommended Alternative**: Use **Alembic** migrations executed via a standalone CI/CD deploy pipeline step prior to application traffic routing.
8. **Fix Timeline**: **Immediate (Pre-launch)**.

---

### Drawback 2: Hardcoded Person-Level Whitelists & Approvers
1. **Current Approach**: Individual staff emails, names, and UUIDs are hardcoded into [deps.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/deps.py#L57-L122), [attendance.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/routers/attendance.py#L49-L51), and [main.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/main.py#L99-L137) to determine WFH permissions and approval privileges.
2. **Why Problematic**: Any change in personnel, managerial delegation during sick leave, or employee departure requires modifying Python source code, testing, and redeploying the backend.
3. **Classification**: **High Technical Debt & Fragility**.
4. **Failure Conditions**: Designated executive is unavailable, leaves the company, or an email is updated.
5. **Failure Symptoms**: Leave and expense approvals stall completely across the company.
6. **Impact Severity**: **Critical**.
7. **Recommended Alternative**: Dynamic Role-Based Access Control (RBAC). Store permissions in a database table or assign approval authorities based on organizational hierarchy (`reporting_manager_id`).
8. **Fix Timeline**: **Immediate**.

---

### Drawback 3: Docker Compose Entrypoint Auto-Seeding Destroys Production Data
1. **Current Approach**: In [docker-compose.yml](file:///c:/Users/ADMIN/Desktop/hr_portal/docker-compose.yml#L38), the backend container command is:
   `command: sh -c "python -m app.seed && uvicorn app.main:app ..."`
   And in [seed.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/seed.py#L23-L25):
   ```python
   for table in reversed(Base.metadata.sorted_tables):
       db.execute(table.delete())
   db.commit()
   ```
2. **Why Problematic**: The seed script unconditionally purges all existing database rows before re-populating mock records.
3. **Classification**: **Catastrophic Data Loss Risk**.
4. **Failure Conditions**: Starting or restarting the backend container in staging, on-premise, or production environments.
5. **Failure Symptoms**: Total loss of production employee attendance, leave histories, documents, and payroll records.
6. **Impact Severity**: **Critical (Complete Data Loss)**.
7. **Recommended Alternative**: Remove `python -m app.seed` from the container entrypoint. Enforce an environment check (`if os.getenv("ENVIRONMENT") == "production": raise ...`) in the seed script, requiring manual execution.
8. **Fix Timeline**: **Immediate**.

---

### Drawback 4: In-Memory Sequential Employee Number Generation
1. **Current Approach**: [employees.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/routers/employees.py#L15-L31) loads all existing employee numbers into application memory, extracts digits in Python, increments the maximum, and checks existence in a `while True` loop.
2. **Why Problematic**: Does not guarantee concurrency safety and incurs an $O(N)$ memory/computation cost for every new employee creation.
3. **Classification**: **Race Condition & Performance Bottleneck**.
4. **Failure Conditions**: Concurrent registration of multiple new employees or running bulk spreadsheet imports.
5. **Failure Symptoms**: Both requests calculate the same candidate ID (e.g., `EMP0045`), leading to database unique constraint violations (`IntegrityError`).
6. **Impact Severity**: **Medium-High**.
7. **Recommended Alternative**: Use a PostgreSQL sequence (`CREATE SEQUENCE employee_number_seq START 1000;`) and format via `f"EMP{val:04d}"` inside a transactional database function.
8. **Fix Timeline**: **Within 30 Days**.

---

### Drawback 5: Hardcoded Gender Leave Quotas with Incomplete Accrual
1. **Current Approach**: In [leaves.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/routers/leaves.py#L120-L125), leave quotas are hardcoded (12 days for Female, 6 days for Male/Other), and line 181 assigns `balance.total = quota` across all 8 leave categories (`CASUAL`, `SICK`, `PAID`, `UNPAID`, `MATERNITY`, etc.).
2. **Why Problematic**: Hardcoding labor policies in application code prevents adaptation to regional labor laws, leaves do not accrue monthly, and setting `total = quota` for every enum allocates excessive leaves (e.g., 12 days *each* for Maternity, Paternity, and Casual).
3. **Classification**: **Business Logic Flaw**.
4. **Failure Conditions**: Auditing leave balances, employee disputes, or onboarding employees in different jurisdictions.
5. **Failure Symptoms**: Distorted leave allocations (e.g., male employees assigned 6 days of maternity leave, 6 days of casual, 6 days of sick).
6. **Impact Severity**: **Medium**.
7. **Recommended Alternative**: Create a `leave_policies` configuration table with monthly accrual rates, category limits, and carry-forward rules.
8. **Fix Timeline**: **Next Release Cycle**.

---

### Drawback 6: Client-Side Base64 Data URI File Uploads
1. **Current Approach**: Files in [Expenses.tsx](file:///c:/Users/ADMIN/Desktop/hr_portal/frontend/src/pages/Expenses.tsx#L214-L224), [EmployeeProfile.tsx](file:///c:/Users/ADMIN/Desktop/hr_portal/frontend/src/pages/EmployeeProfile.tsx#L230-L261), and [Onboarding.tsx](file:///c:/Users/ADMIN/Desktop/hr_portal/frontend/src/pages/Onboarding.tsx#L50-L56) are read via `FileReader.readAsDataURL()` and transmitted as base64 strings in JSON payloads directly into database columns (`receipt_url`, `file_url`, `profile_photo_url`).
2. **Why Problematic**: Base64 strings inflate payload size by ~33%, increase PostgreSQL database storage, inflate bandwidth egress costs, and bypass browser cacheability and CDNs.
3. **Classification**: **Architectural Anti-Pattern**.
4. **Failure Conditions**: Employees uploading multi-page PDF expense bills or high-resolution photos (5MB+).
5. **Failure Symptoms**: Request timeouts (`413 Payload Too Large`), slow page rendering, and high database memory consumption.
6. **Impact Severity**: **High**.
7. **Recommended Alternative**: Pre-signed direct uploads to Supabase S3 Object Storage, storing only the resultant HTTPS URL in the database.
8. **Fix Timeline**: **Immediate**.

---

## 4. Security Audit

> [!CAUTION]
> The security review identified multiple high-risk access control, authentication, and configuration vulnerabilities.

### 4.1 Vulnerability Matrix

| Ref | Vulnerability Description | Severity | Category | Status |
| :--- | :--- | :---: | :--- | :---: |
| **S1** | Hardcoded Plaintext Database & Storage Keys in Code | **CRITICAL** | Sensitive Data Exposure | **CONFIRMED** |
| **S2** | Master Backdoor Passwords for Admin and HR | **CRITICAL** | Authentication Bypass | **CONFIRMED** |
| **S3** | Automatic Token Impersonation Fallback to HR Manager | **CRITICAL** | Broken Authorization | **CONFIRMED** |
| **S4** | Mass Assignment / Self-Salary Modification via Profile API | **HIGH** | Privilege Escalation | **CONFIRMED** |
| **S5** | Insecure Direct Object Reference (IDOR) on Leaves & Expenses | **HIGH** | Broken Object Level Auth | **CONFIRMED** |
| **S6** | Missing Audience (`aud`) Validation on Google OAuth Tokens | **HIGH** | Authentication Bypass | **CONFIRMED** |
| **S7** | Company Payroll & Revenue Data Leaked via Dashboard Stats | **HIGH** | Sensitive Data Exposure | **CONFIRMED** |
| **S8** | 365-Day Static JWT Expiration with Weak Fallback Secret | **MEDIUM** | Session Management | **CONFIRMED** |
| **S9** | Wildcard CORS Header Reflection | **MEDIUM** | Security Misconfiguration | **CONFIRMED** |

---

### 4.2 Detailed Vulnerability Reports

#### S1: Hardcoded Database & Storage Credentials
* **Code Trace**: [database.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/database.py#L17-L19), [api/index.py](file:///c:/Users/ADMIN/Desktop/hr_portal/api/index.py#L10-L12), and `backend/.env`.
* **Vulnerability**: Production Supabase database credentials with password (`postgres.yfejfdczfmhgmlykkmct:[REDACTED]@aws-0-ap-south-1.pooler.supabase.com:5432/postgres`) and the high-privilege `SUPABASE_SERVICE_ROLE_KEY` are stored in repository files.
* **Remediation**:
  1. Rotate database and Supabase service role keys immediately in the Supabase management console.
  2. Remove default credentials from source code; terminate startup if `DATABASE_URL` is undefined in the environment.

#### S2: Master Backdoor Passwords on Administrative Accounts
* **Code Trace**: [auth.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/routers/auth.py#L31-L48).
* **Vulnerability**: If standard password verification fails, a fallback dictionary checks if the password matches common strings (`admin123!`, `hr123!`, `123456`, `alluri123`). If matched, the user is authenticated and the database record is updated with this hash:
  ```python
  if clean_password.lower() in demo_acceptable.get(clean_email, []):
      valid_auth = True
      user.hashed_password = hash_password(clean_password)
      db.commit()
  ```
* **Remediation**: Remove the `demo_acceptable` dictionary and fallback logic entirely.

#### S3: Token Impersonation Fallback to HR Manager Account
* **Code Trace**: [deps.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/deps.py#L37-L41).
* **Vulnerability**: In `get_current_user`, if the token user ID is not found in the database (e.g., a deleted user, an arbitrary UUID, or a token signed with the fallback secret), the lookup defaults to the HR manager account:
  ```python
  user = db.query(models.User).filter(models.User.id == user_id).first()
  if user is None:
      user = db.query(models.User).filter(models.User.email == "alluriroshitha999@gmail.com").first()
  ```
* **Remediation**: Remove the fallback. Any token with an unresolvable user ID must trigger an HTTP 401 Unauthorized exception.

#### S4: Mass Assignment Allowing Self-Salary & Status Modification
* **Code Trace**: [employees.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/routers/employees.py#L253-L263) and [schemas.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/schemas.py#L116-L136).
* **Vulnerability**: `PATCH /api/employees/me` accepts `EmployeeUpdate`, which contains fields including `basic_salary`, `status`, `employee_number`, `is_wfh_allowed`, and `designation`. An employee can submit a modified payload to increase their salary or adjust their own status:
  ```json
  PATCH /api/employees/me
  {"basic_salary": 250000.0, "designation": "Director", "is_wfh_allowed": true}
  ```
* **Remediation**: Split `EmployeeUpdate` into `EmployeeSelfUpdate` (contact info, photo) and `EmployeeAdminUpdate` (salary, status, designation, WFH permissions).

#### S5: Broken Object Level Authorization (IDOR) on Leaves & Expenses
* **Code Trace**: [leaves.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/routers/leaves.py#L33-L52), [leaves.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/routers/leaves.py#L288-L302), and [expenses.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/routers/expenses.py#L57-L75).
* **Vulnerability**:
  - `POST /api/leaves` accepts an arbitrary `payload.employee_id` without verifying it matches the authenticated user.
  - `DELETE /api/leaves/{leave_id}` allows an employee to delete another employee's pending leave.
  - `POST /api/expenses` allows assigning expenses to other employees via `payload.employee_id`.
* **Remediation**: When the authenticated user has role `EMPLOYEE`, force `employee_id = current_user.employee.id` and reject attempts to specify other IDs.

#### S6: Missing Audience (`aud`) Validation on Google OAuth Tokens
* **Code Trace**: [auth.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/routers/auth.py#L84-L91).
* **Vulnerability**: Google login requests verify tokens using `https://oauth2.googleapis.com/tokeninfo?id_token=...`, but fail to check if `info.get("aud") == GOOGLE_CLIENT_ID`. A valid Google ID token issued for any other application could be used to authenticate under that email.
* **Remediation**: Verify the `aud` claim against the configured Google Client ID.

#### S7: Company Financial Metrics Leaked via Dashboard API
* **Code Trace**: [dashboard.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/routers/dashboard.py#L14-L98).
* **Vulnerability**: `GET /api/dashboard/stats` requires only authentication (`get_current_user`) and returns total company monthly net payroll (`monthly_payroll`) and total company revenue achieved (`total_revenue`). Any employee can retrieve executive financial figures.
* **Remediation**: Check roles in `dashboard.py`. Return financial summaries only to `SUPER_ADMIN`, `HR`, and `FINANCE`.

---

## 5. Database & Persistence Audit

### 5.1 Schema Deficiencies & Remediation Plan

#### 1. Floating-Point Financial Columns
* **Issue**: In [models.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/models.py), currency amounts (`basic_salary`, `net_salary`, `hra`, `bonus`, `amount` in `Expense`) are defined as `Float`. IEEE 754 floating-point math can introduce rounding inaccuracies (e.g., `0.1 + 0.2 = 0.30000000000000004`).
* **Fix**: Migrate to `Numeric(12, 2)` or `Decimal` across all monetary fields.

#### 2. Missing Database Indexes on High-Frequency Query Paths
The following foreign keys and filter columns lack indexes, resulting in full table scans:
* `attendance(employee_id, date)`: Missing composite index and unique constraint.
* `leaves(employee_id, status)`: Missing composite index.
* `expenses(employee_id, status, date)`: Missing indexes.
* `payrolls(employee_id, month)`: Missing composite unique index.

```sql
-- Remediation Migration
CREATE UNIQUE INDEX IF NOT EXISTS uq_attendance_emp_date ON attendance(employee_id, date);
CREATE UNIQUE INDEX IF NOT EXISTS uq_payroll_emp_month ON payrolls(employee_id, month);
CREATE INDEX IF NOT EXISTS ix_leaves_emp_status ON leaves(employee_id, status);
CREATE INDEX IF NOT EXISTS ix_expenses_emp_date ON expenses(employee_id, date);
CREATE INDEX IF NOT EXISTS ix_employees_dept_branch ON employees(department_id, branch);
```

#### 3. Lack of Soft Deletion
`Employee`, `Attendance`, and `Expense` records use hard `db.delete()`. Deleting an employee cascades to attendance, leaves, and payroll records, which can compromise historical payroll and compliance records. Soft deletion (`is_deleted = Column(Boolean, default=False)`) should be introduced.

---

## 6. HRMS Functional & Feature Gap Review

### 6.1 Currently Implemented vs. Recommended Enhancements

```mermaid
mindmap
  root((LOTUS HRMS))
    Implemented Today
      Geofenced Check-in/Out
      Basic Leave Requests
      Admin Attendance Grid
      Admin Expense Logs
      Basic Payroll Calculation
      Announcements & Moments
    Priority 1 Gaps
      Fix Broken Payslip Access for Staff
      Allow Staff Expense Filing
      Manager Approval Hierarchy
      Shift Definitions & Late Arrival Detection
      Configurable Leave Policies
    Priority 2 Gaps
      Automated Salary Slip PDF Generation
      Leave Accrual Engine
      Document Expiry & Compliance Tracking
      Multi-Department Budgets
```

### 6.2 Critical Functional Bugs in Existing Modules
1. **Employees Cannot Access Their Own Payslips**:
   - In [App.tsx](file:///c:/Users/ADMIN/Desktop/hr_portal/frontend/src/App.tsx#L50-L54), `/payslips` is restricted to `allowedRoles={["SUPER_ADMIN", "HR", "MANAGER", "FINANCE"]}`.
   - In [payroll.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/routers/payroll.py#L23), `GET /api/payroll` requires `require_roles(["SUPER_ADMIN", "HR", "FINANCE"])`.
   - Employees visiting `/payslips` receive an HTTP 403 Forbidden error.
2. **Employees Cannot Submit Expense Claims**:
   - In [App.tsx](file:///c:/Users/ADMIN/Desktop/hr_portal/frontend/src/App.tsx#L50-L56) and [Sidebar.tsx](file:///c:/Users/ADMIN/Desktop/hr_portal/frontend/src/components/Sidebar.tsx#L58-L82), the Expenses module is hidden from employees, preventing standard expense reimbursement workflows.
3. **Late Arrivals Not Tracked**:
   - In [attendance.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/routers/attendance.py#L499), `is_late` is hardcoded to `False` on check-in. The system does not evaluate check-in times against a shift start threshold.
4. **Incorrect Birthday Calculation on Dashboard**:
   - In [dashboard.py](file:///c:/Users/ADMIN/Desktop/hr_portal/backend/app/routers/dashboard.py#L60-L64), "Upcoming Birthdays in 30 Days" simply counts all employees where `date_of_birth IS NOT NULL`.

---

## 7. UI/UX & Frontend Engineering Audit

### 7.1 Key Findings & Frontend Deficiencies
* **Monolithic Views**: Pages contain thousands of lines handling tables, modals, and file parsers together.
  *Remediation*: Break views into reusable components (e.g., `AttendanceTable`, `AttendanceModal`, `AttendanceImportModal`).
* **Table Layouts on Mobile**: Tables in `Attendance.tsx` and `Expenses.tsx` use fixed pixel widths (`min-w-[900px]`), leading to awkward horizontal scrolling on mobile viewports.
  *Remediation*: Implement card-based responsive views on viewports `< 768px`.
* **Missing Error Boundaries & Feedback**: If an API call fails during Excel importing or PDF previewing, pages may show unhandled errors without user-facing toasts or recovery paths.

---

## 8. QA & Test Engineering Audit

### 8.1 Current Testing State
* Automated Backend Tests: **0 test files** (No pytest suite configured).
* Automated Frontend Tests: **0 test files** (No Vitest/Jest or Cypress/Playwright suites).
* Test Coverage: **0.0%**.

### 8.2 Critical Test Scenarios Matrix

```
+----+--------------------------------+------------------------------------------+--------------------+
| ID | Workflow Scenario              | Input / Edge Case                        | Expected Behavior  |
+----+--------------------------------+------------------------------------------+--------------------+
| T1 | Duplicate Daily Check-in       | Check-in twice in same day               | HTTP 400 Rejected  |
| T2 | Check-out Next Calendar Day    | Check-out 18 hours after check-in        | Cap max hours/day  |
| T3 | Employee Payslip Access        | Role 'EMPLOYEE' querying own payslip     | HTTP 200 (Own only)|
| T4 | Negative Expense Value         | Amount: -500.00                          | HTTP 422 Rejected  |
| T5 | Concurrent Employee Creation   | 2 simultaneous imports of same employee  | One passes, one 409|
| T6 | Leave Date Inversion           | end_date < start_date                    | HTTP 400 Rejected  |
| T7 | GPS Geofence Boundary Check    | Check-in at 81m from office perimeter    | HTTP 400 Rejected  |
| T8 | Cross-Employee IDOR Edit       | Employee A updating Employee B's profile | HTTP 403 Forbidden |
+----+--------------------------------+------------------------------------------+--------------------+
```

---

## 9. Performance & Latency Optimization

### 9.1 Identified Performance Bottlenecks
1. **Unpaginated Query Endpoints**:
   `GET /api/attendance`, `GET /api/employees`, `GET /api/leaves`, and `GET /api/expenses` invoke `.all()` without `limit` or `offset`. As historical attendance grows (e.g., 100 employees × 300 days = 30,000 rows/year), query response times and payload sizes will grow significantly.
2. **N+1 Database Queries in Balances**:
   `get_balances_summary` and `sync_employee_leave_balances` issue individual queries per leave type for each employee.
   *Remediation*: Use SQL aggregation:
   ```sql
   SELECT employee_id, leave_type, SUM(end_date - start_date + 1)
   FROM leaves WHERE status = 'APPROVED' GROUP BY employee_id, leave_type;
   ```
3. **Serverless Cold-Start Overhead**:
   Executing DDL migrations on cold starts adds 2–4 seconds of latency per invocation.

---

## 10. Production Readiness & Deployment Checklist

```
[ ] 1. SECRETS: Revoke and rotate PostgreSQL password and Supabase Service Role keys.
[ ] 2. AUTH: Remove master backdoor passwords from auth.py.
[ ] 3. AUTH: Remove the HR fallback impersonation from deps.py.
[ ] 4. RBAC: Prevent employees from modifying salaries/designations via PATCH /api/employees/me.
[ ] 5. ACCESS: Enable employees to view their own payslips and file expenses.
[ ] 6. STORAGE: Transition from base64 database uploads to pre-signed S3 storage.
[ ] 7. MIGRATIONS: Configure Alembic and decouple migrations from web server startup.
[ ] 8. DATA SAFETY: Remove 'python -m app.seed' from docker-compose.yml.
[ ] 9. CORS: Replace wildcard origin reflection with an explicit whitelist.
[ ] 10. LOGGING: Remove raw exception string returns from HTTP 500 error handlers.
```

---

## 11. Scalability Roadmap (10 → 1,000+ Employees)

```mermaid
timeline
    title LOTUS-HRMS Scalability & Maturity Horizon
    Phase 1 : Immediate (10 - 50 Staff) : Patch Critical Security Vulnerabilities
            : Decouple Migrations from Startup
            : Enforce Basic Role Authorization
    Phase 2 : Growth (50 - 250 Staff) : Implement Alembic Migrations
            : Add Database Indexes & Composite Keys
            : Introduce Direct S3 File Uploads
            : Enable Manager Approval Hierarchies
    Phase 3 : Scale (250 - 1,000+ Staff) : Add Database Read Replicas & Redis Caching
            : Introduce Pagination across all List Endpoints
            : Background Task Processing (Celery/ARQ for Payroll & Emails)
            : Shift & Overtime Management Engine
```

### Growth Scenarios Evaluation
* **At 10 Employees (Current State)**: The application functions for basic daily check-ins. Security and data-loss vulnerabilities must be addressed immediately.
* **At 100 Employees**: Unpaginated endpoints and in-memory employee number generation will degrade performance; direct database base64 storage will cause database bloat.
* **At 500 Employees**: Single approver workflows for leaves and expenses will cause administrative delays; monthly attendance grids will experience query lag without proper indexing.
* **At 1,000+ Employees**: Requires dedicated database connection pooling (PgBouncer), background queues (Celery/Redis) for payroll generation and notifications, and read replicas for analytical queries.

---

*Report prepared by Senior Architecture, Security & QA Engineering Team.*  
*File persisted in repository root as `AUDIT_REPORT.md`.*

