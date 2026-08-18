# 07 — India Government Context

## Design assumptions
Public hospitals may have:
- legacy HMIS;
- manual registers;
- spreadsheets;
- inconsistent update frequency;
- limited connectivity;
- shift-based staffing;
- resource shortages;
- district referral networks.

## Existing ecosystem
India already has eHospital/HMIS capabilities and ABDM infrastructure. SwasthyaGrid should therefore be an operational intelligence layer, not a replacement HMIS.

## Integration principle
```text
Existing hospital system → Adapter → Canonical SwasthyaGrid model
```

## ABDM
ABDM-related production integration requires authorised onboarding, security controls and appropriate credentials. Prototype mode must not depend on it.

## Government workflow fit
Primary operator workflows:
- morning capacity review;
- emergency readiness;
- bed release coordination;
- staffing/resource escalation;
- district balancing;
- surge planning;
- audit/reporting.

## India-specific scenarios
The simulator should support generic surge events such as:
- heatwave;
- dengue/seasonal fever surge;
- flood/disaster surge;
- respiratory outbreak;
- mass-casualty event.

These are operational scenarios, not medical treatment simulations.
