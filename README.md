# Medical Appointment Scheduler

[![Security and tests](https://github.com/Awrsha/Medical-Appointments-WebApp/actions/workflows/security.yml/badge.svg)](https://github.com/Awrsha/Medical-Appointments-WebApp/actions/workflows/security.yml)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE)

A Persian, right-to-left appointment-booking demo built with Flask and Supabase. It includes a responsive multi-step booking flow, specialty and doctor selection, date/time selection, and a server-backed availability check.

> **Important:** This repository is a demo, not a production-ready healthcare system. It does not provide user authentication, patient consent and access controls, audit trails, data-retention controls, or a compliance certification. Do not use it to collect real patient or health information until those controls have been designed, implemented, and reviewed.

## Features

- Persian RTL booking interface with Jalali calendar selection and Gregorian API dates.
- Flask JSON endpoints for live availability and appointment creation.
- Server-side input validation and configurable Supabase connection.
- No simulated availability or local plaintext storage of failed patient submissions.
- Automated dependency vulnerability scanning and weekly dependency updates.
- Docker image runs as a non-root user behind Gunicorn.

## Requirements

- Python 3.11 or later
- A Supabase project with an `appointments` table
- Docker Compose (optional)

## Run locally

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `SUPABASE_URL` and `SUPABASE_KEY` in `.env`, then run:

```powershell
python server.py
```

Open <http://127.0.0.1:5000>. The `/health` endpoint provides a basic process health check. Availability and booking return HTTP 503 when Supabase is not configured or unavailable; appointments are never reported as booked unless the database confirms the write.

Run the test suite with:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

## Supabase setup

The app expects an `appointments` table with these columns: `id`, `specialty`, `doctor_id`, `appointment_date`, `appointment_time`, `patient_name`, `phone_number`, `email`, `national_id`, `gender`, `insurance_type`, and `medical_history`. Apply the migration in `supabase/migrations/` to prevent two users from booking the same doctor, date, and time. Resolve any existing duplicate slots before applying it.

Configure Supabase Row Level Security and least-privilege policies before deployment. `SUPABASE_KEY` must be a restricted key suitable for the server's intended access policy; never place a service-role key in browser code or commit credentials. The app does not currently implement end-user authentication.

## Docker

Create `.env` from `.env.example`, configure the Supabase variables, and start the app:

```powershell
docker compose up --build
```

The service is published on `127.0.0.1:5000`. The development server is not used in the container.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/specialties` | List supported specialties |
| `GET` | `/api/doctors?specialty=cardiology` | List doctors, optionally filtered by specialty |
| `GET` | `/check-availability?doctor_id=1&date=YYYY-MM-DD` | Return booked time slots |
| `POST` | `/submit-appointment` | Validate and create an appointment |
| `GET` | `/health` | Process health check |

`POST /submit-appointment` accepts a JSON object with `specialty`, `doctor_id`, `appointment_date`, `appointment_time`, `patient_name`, `phone_number`, `email`, `national_id`, `gender`, and `insurance_type`. `medical_history` is optional. Invalid input returns HTTP 400, an unavailable backend returns HTTP 503, and a database uniqueness conflict returns HTTP 409.

## Security and dependency maintenance

Dependabot checks Python and GitHub Actions dependencies weekly. The security workflow runs `pip-audit` on dependency changes and on a weekly schedule. Review and merge update pull requests promptly; automated updates do not replace security review or production configuration.

If a credential was ever committed, rotate or revoke it at its provider immediately. Removing a file from the current revision does not erase it from Git history; follow the repository's secret-incident process before rewriting shared history.

## Project layout

```text
.
├── server.py
├── templates/reserve.html
├── requirements.txt
├── requirements-dev.txt
├── supabase/migrations/
├── tests/
├── Dockerfile
└── docker-compose.yaml
```

`V1/` contains the older SQLite implementation and is not used by the current Flask application.

## License

Apache-2.0. See [LICENSE](LICENSE).
