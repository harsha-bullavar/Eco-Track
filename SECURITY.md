# Security Policy

## Reporting a vulnerability

Please do not report security vulnerabilities through public GitHub issues or in
source-code pull requests. Use a private vulnerability-reporting channel that
the repository owner publishes for this repository, if available.

If no private channel is available yet, contact the repository maintainer
directly using the verified contact information associated with the repository
before disclosing technical details publicly.

A report should include:

- Affected endpoint, component or configuration.
- Reproduction steps or a focused proof of concept.
- Expected and observed behavior.
- Potential impact.
- Suggested remediation, if available.
- Whether any real user data or credentials may have been exposed.

Do not test against production or third-party systems without authorization.
Use isolated local databases and test accounts.

## Supported scope

The maintained scope includes:

- The Flask backend and application factory.
- EcoTrack 2.0 API endpoints.
- Session and authentication handling.
- Activity, estimate and analytics access control.
- CSRF and rate limiting.
- SQLAlchemy models and migration procedures.
- The React/TypeScript frontend.
- Environment, dependency and deployment configuration.

## Security controls

EcoTrack currently includes:

- Werkzeug password hashing.
- Email normalization and validation.
- Minimum 12-character password length validation.
- Session clearing after login and logout.
- HttpOnly, SameSite and environment-appropriate Secure cookies.
- Flask-WTF CSRF protection.
- Flask-Limiter rate limits.
- Server-side request and numeric validation.
- SQLAlchemy ORM access.
- Ownership checks on private activity and estimate records.
- Idempotency controls for activity creation.
- Security headers, CSP, no-store API responses and sanitized API errors.
- Explicit development, testing and production configurations.
- A production WSGI entry point.

## Known limitations

The following items require production review and are not claims of complete
real-world assurance:

- Production must use HTTPS and a secure reverse proxy or hosting platform.
- Production must use shared Redis or equivalent rate-limit storage.
- Production database storage should use a managed persistent database rather
  than relying on SQLite concurrency.
- Automated browser and axe/WCAG accessibility testing is not complete.
- The CSP retains existing inline-script allowances for legacy assets.
- India-specific emission factors are incomplete.
- Active UK factors are disclosed international proxies, not verified Indian
  factors.
- The Eco Assistant is rule-based and not a generative AI system.
- Achieved carbon reductions are not measured.
- Live external emissions providers are not integrated.
- Database backups must be created and restore-tested before migrations.

## Dependency verification

Security-sensitive dependencies should be re-audited after changes:

```powershell
cd CarbonCalculator/backend
python -m pip_audit --requirement requirements.txt
python -m pip check

cd ../frontend-v2
npm audit
npm test
npm run typecheck
npm run lint
npm run build
```

Audit results are time-sensitive and should be recorded in the pull request or
release notes rather than treated as permanent evidence.
