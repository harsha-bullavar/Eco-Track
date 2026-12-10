# EcoTrack 2.0 frontend

This React application is intentionally separate from the existing Flask-served HTML frontend. It uses relative `/api/...` URLs and relies on the Flask session cookie and CSRF endpoint.

## Local development

1. Start Flask using the existing backend configuration.
2. Set `VITE_API_PROXY_TARGET` in `.env.development.local` to the origin and port where the running Flask app is listening. Do not assume port 5000; check the listener and verify `GET /api/auth-status`.
3. Run `npm install` once, then `npm run dev`.

The current local development file targets the Flask listener verified during this implementation. It is ignored by git. Copy `.env.example` to `.env.development.local` when setting up another environment.

The annualized calculator can combine multiple supported activities in one preview and saved estimate. India is the default target country; using a factor from another country requires explicit proxy consent and is disclosed in the result.

## Checks

- `npm run typecheck`
- `npm test`
- `npm run build`

## Production routing

Serve the Vite `dist` output and Flask through one HTTPS origin. Forward `/api/*` to Flask, serve frontend routes through the SPA fallback, and keep Flask session/CSRF configuration on the server. Do not put Flask secrets or private configuration in Vite environment variables. Keep the existing HTML application reachable until a separate cutover is approved.
