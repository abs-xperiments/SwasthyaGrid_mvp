# 04 — Data Model

## Core entities
### Hospital
id, name, district, facility_type, latitude, longitude, active.

### Ward
id, hospital_id, name, specialty, bed_capacity, isolation_capable, oxygen_capable, status.

### Bed
id, ward_id, code, physical_status, operational_status, specialty_tags, isolation_capable, oxygen_capable, maintenance_flag, hold_reason.

### Resource
id, hospital_id, ward_id nullable, type, total_qty, available_qty, status, unit.

Resource types include oxygen points, ventilators, monitors, pumps and other configurable equipment.

### Staff capacity
id, ward_id, role, shift, required_count, available_count, skill_tags.

### Encounter
Use synthetic/non-identifying fields only for demo. id, ward_id, acuity_class, specialty, admission_time, expected_discharge_time, resource_requirements.

### Bed state event
id, bed_id, previous_state, new_state, timestamp, reason, actor_type.

### Recommendation
id, hospital_id, type, priority, action, expected_gain, explanation, constraints, status.

### Approval
recommendation_id, actor_id, decision, timestamp, note.

### Audit event
actor, action, entity_type, entity_id, before_state, after_state, timestamp.

## Canonical bed states
AVAILABLE, OCCUPIED, CLEANING, MAINTENANCE, BLOCKED_RESOURCE, BLOCKED_STAFF, RESERVED, ISOLATION_RESERVED.

## Effective capacity
A bed contributes effective capacity only when all mandatory operational constraints are satisfied for the target care bundle.

## Data quality rules
- no negative quantities;
- available ≤ total;
- bed belongs to one ward;
- ward belongs to one hospital;
- timestamps consistent;
- required resources must be represented;
- imports reject invalid rows with row-level errors.
