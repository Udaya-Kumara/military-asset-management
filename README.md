# Military Asset Management

Track equipment across bases: stock, purchases, transfers, assignments and expenditures,
with role-based access, an audit log and a dashboard that shows opening and closing balances.

Flask + SQLAlchemy + JWT backend, with a single-page frontend served by Flask (no build step).

## Run it

```bash
cd backend
python -m venv venv && venv\Scripts\activate      # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
python seed.py          # demo bases, users and stock (safe to re-run)
python app.py           # open http://127.0.0.1:5000
```

Demo logins (local use only; change before deploying):

| User | Password | Role |
|---|---|---|
| admin | Admin@1234 | Admin (all bases) |
| commander_blr | Commander@1234 | Base Commander, Bangalore |
| logistics_blr | Logistics@1234 | Logistics Officer, Bangalore |
| commander_mys | Commander@1234 | Base Commander, Mysore |

## Configuration

Copy `.env.example` to `.env`. `JWT_SECRET_KEY` should be a long random string.
By default the app uses a local SQLite file; set `DATABASE_URL` to use MySQL
(`mysql+pymysql://user:password@localhost/military_asset_management`).
Do not hardcode credentials in `config.py`.

## Who can do what

| Action | Admin | Base Commander | Logistics Officer |
|---|:-:|:-:|:-:|
| View data | all bases | own base | own base |
| Create bases, assets, users; read audit log | yes | | |
| Void a wrong entry (reverses its stock effect) | yes | | |
| Record purchases and transfers | yes | | own base |
| Assign assets, record expenditures | yes | own base | |

## API (all under `/api`, JWT bearer token except `/login`)

`POST /login` · `GET /me` · `GET|POST /bases` · `GET|POST /assets` · `GET /equipment-types` ·
`GET|POST /purchases` · `GET|POST /transfers` · `GET|POST /assignments` · `GET|POST /expenditures` ·
`GET /dashboard?base_id=&equipment_type=&start_date=&end_date=` ·
`POST /{purchases|transfers|assignments|expenditures}/<id>/void` · `POST /change-password` ·
`POST /forgot-password` · `POST /reset-password` ·
`GET|POST /users` · `GET /assignees` · `GET /logs`

Dashboard: closing = current stock rewound past anything after the end date;
opening = closing − (purchases + transfers in − transfers out − assigned − expended) in the window.

## Corrections, accounts and safety

- **Voiding:** Admins can void a purchase, transfer, assignment or expenditure with a reason. Stock is put back
  and the entry drops out of dashboard totals, but the record stays visible and logged. A void is refused if the
  stock has since been used or moved on.
- **Login protection:** 5 failed sign-ins for a username from one address lock it for 15 minutes (kept in memory,
  so it resets when the server restarts).
- **Change password** is in the sidebar for every user.
- **Existing databases** gain the new `voided` / `void_reason` columns automatically on startup.

## Docker

```bash
docker build -t asset-mgmt backend
docker run -p 8000:8000 -e JWT_SECRET_KEY=<long-random-string> asset-mgmt
```

## Pagination

Tables show 25 rows per page with Previous / Next. The API supports `?page=2&per_page=50` (max 100) and returns
`X-Total-Count`, `X-Page` and `X-Per-Page` headers. Without those parameters the endpoints behave as before.

## Password reset by email

Users with an email address (set when an Admin creates the user; the demo users get `username@example.com`)
can click **Forgot password?** on the sign-in page. A single-use link, valid for one hour, is emailed.
Set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM` and `APP_URL` in `.env` to send real mail.
**Without `SMTP_HOST` the email is printed in the server console**, so you can try it locally.
Keep `JWT_SECRET_KEY` fixed: reset links stop working if it changes.

## Database migrations (Flask-Migrate)

By default tables are created automatically and small additions are applied on startup. For managed migrations:

```bash
# new database
set USE_MIGRATIONS=1            # PowerShell: $env:USE_MIGRATIONS="1"   (macOS/Linux: export USE_MIGRATIONS=1)
flask --app app db init
flask --app app db migrate -m "initial schema"
flask --app app db upgrade
python seed.py

# database that already has tables: after `db init` and `db migrate`, run `flask --app app db stamp head`
```

After that, every model change is `flask --app app db migrate -m "what changed"` then `flask --app app db upgrade`.

## HTTPS

The app sends security headers (CSP, HSTS over HTTPS, no framing) and supports `BEHIND_PROXY=1` (trust nginx's
forwarded headers) and `FORCE_HTTPS=1` (redirect plain HTTP). `deploy/nginx.conf` and `docker-compose.yml` run the
app behind nginx with TLS. On a server with a domain: get a certificate with
`certbot certonly --webroot -w /var/www/certbot -d assets.example.com`, edit the domain in `deploy/nginx.conf`,
fill in `.env`, then `docker compose up -d --build`.

## Tests

```bash
cd backend && python -m pytest        # 15 tests
```
