# Military Asset Management

A web application for tracking military equipment across bases: stock levels, purchases, transfers between bases, assignments to personnel and expenditures. It has role-based access, an audit log, and a dashboard that shows opening and closing balances for any date range.

**Live demo:** https://udayakumara.pythonanywhere.com

![Sign-in page](docs/login.png)

![Dashboard](docs/dashboard.png)

![Purchases](docs/purchases.png)

## Demo logins

This is a demo with sample data only. Please do not enter real information.

| Username | Password | Role | What it can do |
|---|---|---|---|
| `admin` | `Admin@1234` | Admin | Everything, across all bases |
| `logistics_blr` | `Logistics@1234` | Logistics Officer | Record purchases and transfers for its own base |
| `commander_blr` | `Commander@1234` | Base Commander | Assign assets and record expenditures for its own base |

Password reset by email does not work on the hosted demo, because the free hosting plan cannot send email.

## Features

- **Dashboard:** opening balance, closing balance and net movement for any base, equipment type and date range, with a movement chart and stock by type.
- **Assets, purchases, transfers, assignments, expenditures:** every stock change updates the quantity on hand, and the checks run on the server (no negative quantities, no spending stock that is not there).
- **Role-based access:** Admins see all bases. Base Commanders and Logistics Officers only see and change their own base. The rules are enforced in the API, not just hidden in the menu.
- **Voiding mistakes:** an Admin can void a wrong entry with a reason. The stock is put back, the entry leaves the dashboard totals, and the record stays visible.
- **Audit log:** every create, void and password change is recorded with who did it and when.
- **Accounts:** change password, password reset by email link (single use, expires after one hour), and login lockout after 5 failed attempts.
- **Usability:** search and filters on every table, pagination, light and dark mode, works on phone screens.

## Tech stack

- **Backend:** Python, Flask, SQLAlchemy, Flask-JWT-Extended, Flask-Migrate
- **Database:** SQLite by default, MySQL supported through `DATABASE_URL`
- **Frontend:** a single HTML page with plain JavaScript and CSS, no build step
- **Deployment:** PythonAnywhere; Dockerfile, docker-compose and nginx config included for HTTPS setups

## Run it locally

You need Python 3.12 or newer. In PowerShell:

```powershell
git clone https://github.com/Udaya-Kumara/military-asset-management.git
cd military-asset-management\backend
py -m venv venv
venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python seed.py
python app.py
```

Open http://127.0.0.1:5000 and sign in with one of the demo logins above.
On macOS or Linux, use `python3 -m venv venv` and `source venv/bin/activate` instead.

Run the tests with `python -m pytest` from the `backend` folder.

## Configuration

Copy `backend/.env.example` to `backend/.env` and edit it. Nothing secret is stored in the code.

| Setting | Purpose |
|---|---|
| `JWT_SECRET_KEY` | Long random string used to sign login tokens. Set it in production. |
| `DATABASE_URL` | Optional. Example: `mysql+pymysql://user:password@localhost/military_asset_management` |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM`, `APP_URL` | Optional. Used to send password reset emails. Without `SMTP_HOST`, the email is printed in the server console. |
| `BEHIND_PROXY`, `FORCE_HTTPS` | Set to `1` when running behind nginx with HTTPS. |
| `USE_MIGRATIONS` | Set to `1` to manage the database schema with Flask-Migrate. |

## Who can do what

| Action | Admin | Base Commander | Logistics Officer |
|---|:-:|:-:|:-:|
| View data | all bases | own base | own base |
| Create bases, assets and users; read the audit log | yes | | |
| Record purchases and transfers | yes | | own base |
| Assign assets, record expenditures | yes | own base | |
| Void an entry | yes | | |

## API

All endpoints are under `/api` and need a JWT bearer token, except login and password reset.

| Area | Endpoints |
|---|---|
| Sign-in | `POST /login`, `GET /me`, `POST /change-password`, `POST /forgot-password`, `POST /reset-password` |
| Stock | `GET/POST /bases`, `GET/POST /assets`, `GET /equipment-types` |
| Movements | `GET/POST /purchases`, `/transfers`, `/assignments`, `/expenditures` |
| Corrections | `POST /{purchases,transfers,assignments,expenditures}/<id>/void` |
| Reports | `GET /dashboard?base_id=&equipment_type=&start_date=&end_date=` |
| Admin | `GET/POST /users`, `GET /assignees`, `GET /logs` |

List endpoints accept `?page=` and `?per_page=` and return `X-Total-Count`, `X-Page` and `X-Per-Page` headers.

## How the dashboard balances work

Closing balance is today's stock rewound past anything dated after the end date. Opening balance is the closing balance minus the net movement inside the date range:

`net movement = purchases + transfers in − transfers out − assigned − expended`

Voided entries are left out of every figure.

## Deployment notes

- **PythonAnywhere:** clone the repo, create a virtualenv, run `python seed.py`, and point a manual-configuration web app at `backend/app.py`'s `create_app()`.
- **HTTPS with Docker:** see `docker-compose.yml` and `deploy/nginx.conf`.
- **Database changes:** see the `USE_MIGRATIONS` setting above and use `flask --app app db migrate` and `flask --app app db upgrade`.

## Project structure

```
backend/
  app.py            application factory, error handling, security headers
  config.py         settings read from environment variables
  models/           database tables
  routes/           API endpoints, one file per area
  utils/            validation, role checks, audit log, email
  static/index.html the web interface
  tests/            API tests
  seed.py           demo data
deploy/             nginx config for HTTPS
```