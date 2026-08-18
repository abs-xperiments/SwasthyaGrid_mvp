# 16 — Environment and Credentials

## Required for tomorrow's prototype
### Neon
Create a free Neon PostgreSQL project and place its connection string in local `.env` as `DATABASE_URL`.

### JWT secret
Generate locally:
`openssl rand -hex 32`

Set `JWT_SECRET` to the generated value.

### Demo mode
Set `DEMO_MODE=true`.

## Not required for tomorrow
- ABDM client ID/secret;
- eHospital credentials;
- Google Maps API;
- LLM API key;
- Railway token.

## Security
Never paste actual secrets into GitHub, documentation, screenshots or the SIH presentation.

## Production/main-hackathon credentials
Obtain only through official authorised channels. Do not fabricate credentials or use scraped keys.

## Environment separation
Local `.env` → developer machine.
Railway Variables → deployed environment.
`.env.example` → safe template only.
