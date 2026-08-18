# 10 — Security and Privacy

## Prototype threat model
Protect against:
- leaked database credentials;
- accidental secret commits;
- unauthorised recommendation approval;
- excessive API access;
- patient data exposure;
- audit tampering.

## Rules
- `.env` never committed;
- server secrets never sent to browser;
- passwords hashed if authentication is implemented;
- JWT expiry and role checks;
- input validation;
- parameterised SQL via ORM;
- audit events append-only at application level;
- synthetic data for public demo.

## Roles
ADMINISTRATOR, BED_MANAGER, NURSING_LEAD, EMERGENCY_COORDINATOR, DISTRICT_OPERATOR, VIEWER.

## Patient privacy
The prototype should use synthetic IDs and operational attributes. Do not use real names, phone numbers, Aadhaar, ABHA IDs, addresses or clinical notes.

## Production roadmap
Production would require formal security assessment, access controls, encryption, logging, retention policies, incident response and applicable Indian health-data/privacy compliance review.
