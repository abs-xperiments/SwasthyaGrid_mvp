# 18 — Demo Data Schema

## hospitals.csv
`hospital_id,name,district,facility_type,lat,lon,total_beds`

## wards.csv
`ward_id,hospital_id,name,specialty,bed_capacity,oxygen_capable,isolation_capable`

## beds.csv
`bed_id,ward_id,code,state,oxygen_capable,isolation_capable,specialty_tags,maintenance_flag,hold_reason`

## resources.csv
`resource_id,hospital_id,ward_id,type,total_qty,available_qty,status`

## staffing.csv
`staff_id,ward_id,role,shift,required_count,available_count,skill_tags`

## encounters.csv
`encounter_id,ward_id,acuity_class,specialty,admission_time,expected_discharge_time,oxygen_required,monitor_required,isolation_required`

## demand_history.csv
`hospital_id,ward_id,timestamp,arrivals,admissions,discharges`

## transfer_candidates.csv
`candidate_id,source_hospital,target_hospital,specialty,resource_requirements,review_reason`

## Import behaviour
Validate headers, types, ranges and foreign keys. Preview before commit. Return row-level errors.
