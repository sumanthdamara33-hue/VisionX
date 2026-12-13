# Movie Magic

A responsive movie-booking application built with Flask, SQLite, vanilla JavaScript, and a dark cinema-inspired interface. The local app includes sample movies and showtimes, accounts, admin screens, seat holds, bookings, a PDF ticket, and a clearly marked payment simulator. Razorpay Checkout test mode can be enabled with test credentials.

> **Payment scope:** `PAYMENT_MODE=demo` is only a local test simulator and does not charge money. For a real gateway sandbox, use Razorpay test keys and `PAYMENT_MODE=razorpay`. Never deploy with demo payments enabled. The app verifies the Razorpay signature and confirms captured payments before marking tickets paid. No card numbers, CVVs, or UPI PINs are stored.

## Requirements

- Python 3.10 or later
- A modern browser
- Optional: Razorpay test account/API keys; AWS account and IAM role for SNS notifications

## Run locally (Windows / VS Code)

Open the `C:\project` folder in VS Code, then run these PowerShell commands in its terminal:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
python -m flask --app app run --debug
```

Open `http://127.0.0.1:5000`. The first run creates `instance\movie_magic.sqlite` and seeds sample movies, theatres, screens, showtimes, and seats.

Sample admin sign-in in a fresh local database:

- Email: `admin@moviemagic.local`
- Password: `ChangeMe123!`

Change these values in `.env` **before the first database initialization** if you want a different local admin password. If you already initialized the database, update the admin password through a password-reset flow or recreate the local database after backing it up.

To try a booking, create a customer account, select a city and movie, choose a showtime and seats, and press Pay. In demo mode, type `SUCCESS` in the prompt to confirm the simulated payment; any other value simulates a failure. Demo payments are clearly identified and are not gateway transactions.

## Razorpay test mode

Set these in `.env` using Razorpay **test** credentials:

```dotenv
PAYMENT_MODE=razorpay
RAZORPAY_KEY_ID=rzp_test_your_key_id
RAZORPAY_KEY_SECRET=your_test_secret
```

Restart Flask. Razorpay Checkout handles payment details; the backend verifies the signed callback and fetches the payment to check captured status and amount. Test credentials must never be replaced with live credentials without production deployment/security review.

## Project map

| Path | Purpose |
|---|---|
| `app.py` | Flask page, JSON API, authentication, admin, seat locking, and payment routes |
| `database.py` | SQLite connection and schema initialization |
| `schema.sql` | Relational data model, constraints, and indexes |
| `services.py` | Razorpay integration, PDF/QR ticket generation, and optional SNS publish |
| `templates/index.html` | Responsive customer landing page and modal host |
| `static/css/style.css` | Premium dark theme and responsive layouts |
| `static/js/app.js` | Customer booking flow and admin UI interactions |
| `tests/` | Booking, authorization, payment simulation, search, and seat-lock tests |
| `aws/` | CloudFormation starting point for AWS resources |
| `docs/` | API reference and deployment notes |

## Tests

```powershell
pytest -q
```

The tests use temporary SQLite databases and never contact Razorpay or AWS.

## API reference and deployment

- [API documentation](docs/API.md)
- [Deployment and AWS notes](docs/DEPLOYMENT.md)
- [AWS CloudFormation template](aws/cloudformation.yaml)

For local development, SQLite transactions use `BEGIN IMMEDIATE` so only one request can claim a seat at a time. Expired holds are released on seat reads and before a new hold. Booking confirmation and seat status changes are committed in one database transaction.

## Security and production status

Passwords use Werkzeug's password hashing. API writes require Flask-WTF CSRF tokens, sessions are HTTP-only and same-site, and routes validate customer/admin roles. Configure a strong `FLASK_SECRET_KEY`, set `COOKIE_SECURE=1` behind HTTPS, configure a production WSGI server/reverse proxy, and change default local admin credentials before deployment.

The SQLite application is a working local implementation. The AWS template creates managed infrastructure and the optional SNS notifier uses the EC2 role, but the current application SQL data layer is **SQLite-only**; deploying the template does not automatically migrate application reads/writes to DynamoDB. DynamoDB is documented as a production migration target, not a completed runtime adapter. Password-reset token delivery and automated gateway refunds also require an email/refund workflow to be configured; cancellation requests can be recorded for administrator review.
