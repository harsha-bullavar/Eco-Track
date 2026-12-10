# EcoTrack 2.0

EcoTrack is a full-stack personal carbon-footprint application for recording dated emissions activities, separating annualized lifestyle estimates, exploring historical analytics and receiving evidence-conscious sustainability recommendations.

EcoTrack 2.0 combines a Flask/SQLAlchemy backend with a React and TypeScript frontend. It preserves the original carbon-footprint calculator while adding persistent activity tracking, annual estimate storage, factor provenance, secure APIs, mobile-responsive pages and an accessibility-conscious workspace UI.

EcoTrack is designed to run locally as a full-stack application. It does not currently have a live public deployment.

## Application screenshots

### Main preview

<p align="center">
  <img src="screenshots/landing.png" alt="EcoTrack landing page" width="100%">
</p>

**Landing page:** A dark-green portfolio preview introducing EcoTrack's climate-data workspace and primary actions.

<table>
  <tr>
    <td width="50%" align="center">
      <img src="screenshots/dashboard.png" alt="EcoTrack dashboard" width="100%">
      <strong>Dashboard</strong><br>
      Logged activity totals, annual-estimate separation and dated-record coverage.
    </td>
    <td width="50%" align="center">
      <img src="screenshots/activity-logging.png" alt="EcoTrack activity logging" width="100%">
      <strong>Activity logging</strong><br>
      Category, quantity, date, target country and verified factor selection.
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="screenshots/eco-assistant.png" alt="EcoTrack Eco Assistant" width="100%">
      <strong>Eco Assistant</strong><br>
      Rule-based guidance grounded in logged activity and source metadata.
    </td>
    <td width="50%" align="center">
      <img src="screenshots/analytics.png" alt="EcoTrack analytics" width="100%">
      <strong>Analytics</strong><br>
      Logged daily, weekly, monthly and yearly totals plus historical trends.
    </td>
  </tr>
</table>

## Project origin

EcoTrack originated as a collaborative hackathon project and was subsequently enhanced into the EcoTrack 2.0 portfolio project.

The existing repository materials identify Yashwanth L and the repository's MIT license identifies Yashwanth L as copyright holder. The repository also contains the original GitHub repository links; specific individual feature contributions should be verified through Git history or a future contributor list and should not be inferred from this README.

## Problem statement

Carbon-footprint estimates are often presented as one unexplained number. This makes units, calculation boundaries and missing data difficult to understand.

EcoTrack addresses this by:

- Keeping dated activity emissions separate from annualized estimates.
- Storing the server-calculated result instead of trusting client totals.
- Recording factor version, source, boundary and gas coverage.
- Disclosing international proxy factors and unavailable categories.
- Preventing unsupported claims such as verified carbon savings or trees saved.

## Objectives

- Make personal emissions results understandable and reproducible.
- Preserve existing calculator behavior and legacy API compatibility.
- Separate actual logged activity totals from hypothetical annual estimates.
- Add persistent, owner-scoped activity and estimate records.
- Provide transparent recommendations and source-aware guidance.
- Maintain secure session, CSRF, input-validation and rate-limit controls.

## Key features

- Registration, login, logout and protected application routes.
- Dated activity calculation and persistence.
- Annualized lifestyle estimate persistence.
- Paginated activity history with category and date filters.
- Daily, weekly, monthly and yearly logged-emission summaries.
- Category breakdowns and historical trends.
- Asia/Kolkata reporting dates with UTC storage timestamps.
- Idempotent activity creation.
- Emission-factor provenance and proxy disclosures.
- Evidence-conscious recommendations ranked from logged activity.
- A deterministic rule-based Eco Assistant.
- Responsive navigation and workspace layouts.
- Persistent light/dark theme preference.
- Loading, error, empty and retry states.
- Legacy Flask routes retained for incremental migration.

## Technology stack

### Backend

- Python 3.11
- Flask
- Flask-SQLAlchemy
- Flask-Migrate / Alembic
- Flask-WTF and CSRF protection
- Flask-Limiter
- SQLAlchemy
- Werkzeug password hashing
- SQLite for local/testing use
- Waitress production WSGI server
- scikit-learn and pandas for existing compatibility functionality

### Frontend

- React 19
- TypeScript 7
- Vite 8
- React Router
- Recharts
- Lucide React
- Tailwind CSS and project CSS
- Vitest and Testing Library
- Oxlint

### Documentation and quality tooling

- pytest
- Python compileall
- npm audit
- pip-audit
- TypeScript compiler

## System architecture

```text
Browser / React frontend
        |
        | Same-origin /api requests
        v
Flask application factory
        |
        +-- Authentication, activity, calculator,
        |   dashboard, profile, legacy and chatbot routes
        |
        +-- Authentication, tracking, analytics,
        |   recommendations and footprint services
        |
        +-- Modular emissions engine
        |       schemas, factor registry,
        |       calculation engine and category modules
        |
        +-- SQLAlchemy models
                |
                v
        SQLite / persistent managed SQL database
```

The frontend sends quantities and factor selections to the server. The server validates the request, resolves the applicable factor, calculates the emissions and persists only server-calculated values. The API returns structured factor and coverage metadata.

## Repository structure

```text
.
|-- README.md
|-- LICENSE
|-- .gitignore
`-- CarbonCalculator/
    |-- backend/
    |   |-- app.py                 Development Flask launcher
    |   |-- wsgi.py                Production WSGI entry point
    |   |-- application.py         Flask application factory
    |   |-- config.py              Development/testing/production config
    |   |-- extensions.py          Database, migration, CSRF and limiter
    |   |-- models.py              User and footprint/activity models
    |   |-- calculator.py           Preserved legacy calculation logic
    |   |-- data/                  Versioned emission-factor JSON
    |   |-- emissions/             Schemas, registry and category engine
    |   |-- routes/                Flask API and page routes
    |   |-- services/              Business and analytics services
    |   |-- migrations/            Flask-Migrate/Alembic revisions
    |   |-- tests/                 pytest suite
    |   |-- requirements.txt
    |   `-- .env.example
    `-- frontend-v2/
        |-- src/
        |   |-- api/               API client, types and formatters
        |   |-- auth/              Session and theme providers
        |   |-- components/        Layout and UI state components
        |   `-- pages/             Application routes and pages
        |-- package.json
        |-- package-lock.json
        |-- vite.config.ts
        `-- dist/                  Generated production build
```

The original server-rendered assets remain in `CarbonCalculator/frontend/` for compatibility.

## Backend installation

Requirements:

- Python 3.11 or a compatible supported Python runtime
- Virtual environment support

Windows:

```powershell
cd CarbonCalculator/backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Linux/macOS:

```bash
cd CarbonCalculator/backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Frontend installation

Requirements:

- Node.js 20 or newer
- npm

```powershell
cd CarbonCalculator/frontend-v2
npm ci
```

Use `npm ci` for a reproducible install from `package-lock.json`.

## Environment configuration

Copy `backend/.env.example` to `backend/.env`:

```dotenv
FLASK_CONFIG=development
FLASK_SECRET_KEY=replace_with_a_unique_random_secret
DATABASE_URL=
RATELIMIT_STORAGE_URI=memory://
```

Generate a secret:

```powershell
cd CarbonCalculator/backend
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Do not commit `.env` files or real secrets.

Create `frontend-v2/.env.development.local` for a local API proxy:

```dotenv
VITE_API_PROXY_TARGET=http://127.0.0.1:5000
```

### Configuration modes

- Development: debug enabled only for local development; insecure cookies are permitted for localhost HTTP.
- Testing: isolated memory SQLite database, debug disabled and memory rate-limit storage.
- Production: debug disabled, secure session cookies and shared rate-limit storage required.

Production requires a real `FLASK_SECRET_KEY`, persistent database URL and Redis or equivalent shared rate-limit storage.

## Database initialization and migration

Do not delete or overwrite existing database files or backups.

For a fresh development database:

```powershell
cd CarbonCalculator/backend
$env:FLASK_CONFIG="development"
flask --app application:create_app init-db
flask --app application:create_app db stamp head
```

For an existing database:

```powershell
cd CarbonCalculator/backend
$env:FLASK_CONFIG="development"
flask --app application:create_app db upgrade
```

Production migration order:

1. Back up the database.
2. Verify and test restoration.
3. Set production environment variables.
4. Run `flask --app application:create_app db upgrade`.
5. Start or restart the WSGI process.
6. Verify authentication and a read-only API request.

The activity migration adds `activity_record` and `footprint_estimate`. It does not alter or remove legacy `User` or `FootprintRecord` records. Its downgrade is intentionally irreversible because reversing it could delete user data.

## Local development commands

Start the backend:

```powershell
cd CarbonCalculator/backend
$env:FLASK_CONFIG="development"
python app.py
```

Start the frontend:

```powershell
cd CarbonCalculator/frontend-v2
npm run dev
```

Local URLs:

- Frontend: `http://127.0.0.1:5173`
- Backend: `http://127.0.0.1:5000`

The Vite server proxies `/api` requests to the configured Flask origin.

## Automated testing

Backend:

```powershell
cd CarbonCalculator/backend
python -m pytest -q
python -m compileall -q .
python -m pip check
python -m pip_audit --requirement requirements.txt
```

Frontend:

```powershell
cd CarbonCalculator/frontend-v2
npm test
npm run typecheck
npm run lint
npm run build
npm audit
```

Tests must use isolated databases and must not write to the application's real SQLite database.

Latest reported verification:

- Backend: 90 tests passed.
- Frontend: 11 tests passed across 5 test files.
- TypeScript verification passed.
- Oxlint passed.
- Production build passed.
- npm audit: no known vulnerabilities.
- pip-audit: no known vulnerabilities.

Run and record these checks again after dependency or application changes.

## API endpoints

### Authentication

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/csrf-token` | Return a CSRF token |
| POST | `/api/register` | Register a normalized, validated email account |
| POST | `/api/login` | Clear old session state and authenticate |
| POST | `/api/logout` | Clear the session |
| GET | `/api/auth-status` | Return current session status |

### Emissions

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/v2/factors` | Return factor catalog and unavailable-factor data |
| POST | `/api/v2/calculate` | Calculate a dated activity or annualized estimate |
| POST | `/api/calculate` | Preserve the legacy calculation contract |

### Activities and estimates

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v2/activities` | Calculate and persist an owned activity |
| GET | `/api/v2/activities` | Paginate/filter owned activities |
| GET | `/api/v2/activities/<id>` | Retrieve an owned activity |
| PUT | `/api/v2/activities/<id>` | Recalculate and update an owned activity |
| DELETE | `/api/v2/activities/<id>` | Delete an owned activity |
| POST | `/api/v2/estimates` | Calculate and persist an annual estimate |
| GET | `/api/v2/estimates` | Paginate owned estimates |
| GET | `/api/v2/analytics` | Return logged activity summaries and trends |
| GET | `/api/v2/recommendations` | Return dated-activity recommendations |

### Assistant

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/chat` | Legacy assistant response |
| POST | `/api/v2/chat` | Structured rule-based assistant response |

Private endpoints require authentication. Activity and estimate ownership is rechecked server-side. Unsafe requests require CSRF protection.

Example activity request:

```json
{
  "mode": "activity",
  "target_country": "IN",
  "allow_international_proxy": true,
  "activities": [
    {
      "entry_id": "electricity-1",
      "category": "electricity",
      "activity_type": "grid_electricity",
      "amount": "10",
      "unit": "kWh",
      "factor_id": "gb_electricity_grid_2026",
      "activity_date": "2026-12-10"
    }
  ]
}
```

Activity creation requires an `Idempotency-Key` containing 8–128 letters, digits, dots, underscores, colons or hyphens. An identical retry returns the existing record. A reused key with a different body returns `409`.

## Carbon calculation methodology

EcoTrack uses kilograms of CO₂ equivalent for internal and persisted emissions totals. It preserves decimal precision until display conversion.

It supports two independent modes:

- `activity`: one or more dated activity records.
- `annualized_estimate`: recurring lifestyle estimates.

Annualization factors are:

| Frequency | Annualization |
|---|---:|
| Day | 365 |
| Week | 365/7 |
| Month | 12 |
| Year | 1 |

Persisted dated activity records are never combined with annualized estimates. Analytics report dated activity totals only.

### Factor data

The dataset is in `backend/data/emission_factors.json` and records factor value, source unit, geographic applicability, publisher, URL, publication year, workbook location, boundary and methodology.

The verified published factors currently originate from the UK Department for Energy Security and Net Zero 2026 Greenhouse Gas Reporting Conversion Factors:

<https://www.gov.uk/government/publications/greenhouse-gas-reporting-conversion-factors-2026>

India calculations may explicitly opt into UK factors as international proxies. Such use is disclosed. The factors are not represented as verified Indian factors.

No India-specific CEA electricity factor or verified India-specific transport, LPG, natural-gas, food-product or waste factor is activated without source verification. Unsupported domestic flights and food products are rejected rather than calculated with invented factors.

## Recommendation engine methodology

Recommendations use only the authenticated user's persisted dated activity records.

- Categories are ranked by descending logged emissions.
- Compatible projected reductions use only implemented factor scenarios.
- Proxy and incomplete-gas-coverage records are disclosed.
- Unrecorded categories are unknown, not zero.
- Annualized estimates are excluded.
- Achieved reduction claims are not measured or generated.
- Unsupported carbon-savings and trees-saved claims are not produced.

## Eco Assistant capabilities and limitations

The Eco Assistant is deterministic and rule-based. It can summarize dated activity, explain factor provenance and units, offer category guidance and display source metadata.

It does not:

- Generate a conversational AI response.
- Invent missing emissions.
- Use live external emissions data.
- Combine annual estimates with dated activity totals.
- Store a long-lived conversation transcript.

## Security features

- Werkzeug password hashing.
- Email normalization and validation.
- Strong password length validation.
- Session clearing after successful login and logout.
- HttpOnly, SameSite and environment-appropriate Secure session cookies.
- CSRF protection on unsafe requests.
- Rate limiting for authentication and API operations.
- Server-side numeric and schema validation.
- SQLAlchemy ORM use and parameterized database access.
- Ownership checks to prevent cross-user record access.
- Idempotency controls for activity creation.
- Security headers and CSP.
- Structured API errors and sanitized server logs.
- Protected legacy HTML routes.
- Explicit development, testing and production configuration.
- Production WSGI entry point.

The latest audit addressed four medium-severity findings:

1. Missing explicit environment selection.
2. Legacy HTML routes bypassing authentication.
3. Flask/Werkzeug dependency vulnerabilities.
4. Development schema mutation outside migration workflows.

## Production deployment requirements

Before deployment:

1. Set `FLASK_CONFIG=production`.
2. Set a unique random `FLASK_SECRET_KEY` of at least 32 characters.
3. Set a persistent `DATABASE_URL`.
4. Set a shared Redis or equivalent `RATELIMIT_STORAGE_URI`.
5. Serve the application over HTTPS.
6. Terminate TLS through a reverse proxy or hosting platform.
7. Apply Flask-Migrate revisions; do not rely on `db.create_all()`.
8. Serve `frontend-v2/dist` through the same origin or configure same-origin routing.
9. Create and restore-test an external database backup.
10. Store secrets outside source control.

Production WSGI module:

```text
wsgi:app
```

Example local WSGI process:

```powershell
cd CarbonCalculator/backend
waitress-serve --host=127.0.0.1 --port=5000 wsgi:app
```

Public deployment should use platform process supervision, a reverse proxy, TLS and persistent managed database storage.

## Known limitations

- SQLite is not suitable for every multi-worker production workload.
- India-specific factor coverage is incomplete.
- All active international proxies are explicitly labeled and not verified Indian factors.
- No live external emissions provider is integrated.
- The Eco Assistant is rule-based.
- Achieved reductions are not measured.
- Profile editing is not implemented.
- Automated browser and axe accessibility suites are not complete.
- Real-device mobile testing should be repeated by maintainers.
- The legacy frontend and React frontend coexist during migration.
- A software license is declared as MIT in the existing repository files.

## Future improvements

- Add verified Indian factor datasets with authoritative publications.
- Add PostgreSQL or another managed database support.
- Add database snapshots for factor versions and source provenance.
- Add before/after measurements for achieved reductions.
- Integrate approved live external emission providers with freshness metadata.
- Add Playwright browser tests and automated accessibility checks.
- Add GitHub Actions for tests, builds and dependency audits.
- Add backup/restore automation and migration smoke tests.
- Add formal contributor and security policies.
- Reduce CSP `'unsafe-inline'` usage as legacy assets are migrated.

## Contributing

Contributions should:

- Preserve API compatibility and existing records.
- Add verified factor sources rather than invented values.
- Keep dated activities separate from annual estimates.
- Use isolated test databases.
- Add or update tests for behavior changes.
- Preserve security assertions.
- Do not commit secrets, databases or backups.

## Security reporting

Do not publish credentials or sensitive user data in issues or source control. Security reports should be sent privately to the repository owner or maintainer once a private reporting channel is published.

## License

This project is distributed under the MIT License. See [LICENSE](LICENSE).
