# 13 — Railway Deployment

## Target
Railway is the preferred deployment target for the initial full-stack prototype because it naturally supports a Next.js service, FastAPI service and PostgreSQL/external Neon connection.

## Local first
Do not deploy before:
- frontend builds;
- backend starts;
- database migration succeeds;
- demo seed succeeds;
- health endpoint works;
- core demo path passes.

## Services
Preferred:
- web — Next.js;
- api — FastAPI.

Neon may remain the database for the demo. Railway PostgreSQL can be adopted later if desired.

## Variables
Set production values in Railway's environment configuration. Do not commit `.env`.

Minimum:
- DATABASE_URL;
- JWT_SECRET;
- CORS_ORIGINS;
- DEMO_MODE=true for prototype demo.

## Health
Backend exposes `/health` and `/ready`.

## Deployment checklist
1. Push clean Git repository.
2. Create Railway project.
3. Link services/repository.
4. Configure build/start commands.
5. Add environment variables.
6. Run migrations.
7. Seed synthetic demo data.
8. Verify public URL.
9. Test from an incognito browser.
10. Freeze demo version before presentation.
