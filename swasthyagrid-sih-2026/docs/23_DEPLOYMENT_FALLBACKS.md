# 23 — Deployment Fallbacks

## Preferred
Railway for FastAPI + Next.js, with Neon PostgreSQL.

## Alternative
Vercel can host Next.js and suitable Python/FastAPI serverless routes, but heavier optimisation/ML workloads may be less convenient. Use only if the backend remains lightweight.

## Alternative frontend
Netlify is suitable for the Next.js frontend, with FastAPI hosted separately.

## Local fallback
If cloud deployment fails:
- run frontend locally;
- run FastAPI locally;
- keep Neon as the database;
- share a screen recording or local demo only if permitted.

## Deployment principle
Do not redesign the application just to fit a hosting provider. The architecture should remain a modular monolith with a clear API boundary.

## Production/main SIH phase
Move from synthetic data to authorised integrations only after credentials, security, data contracts and testing are available.
