"""Deterministic district plan for DEMO_MODE.

This is a *designed* dataset, not a random one. Ward-level occupancy, rosters and
resource counts are chosen so that the capacity engine -- running its normal rules
with no special cases -- derives the SIH demo headline:

    500 total beds | 417 occupied | 83 physically vacant
    61 effective usable | 22 Capacity Shadow
    blockers: cleaning 8, staffing 6, oxygen 4, equipment 2, maintenance 2

Nothing here asserts those totals; `tests/test_capacity_engine.py` does, against the
engine output. If a number below changes, the test fails -- which is the point.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class WardPlan:
    id: str
    name: str
    specialty: str
    capacity: int
    occupied: int
    cleaning: int = 0
    maintenance: int = 0
    admin_hold: int = 0
    isolation_reserved: int = 0
    # Sanctioned nurse:bed ratio expressed as beds covered per nurse on shift.
    beds_per_nurse: int = 6
    nurses_required: int = 0
    nurses_available: int = 0
    oxygen_capable: bool = False
    isolation_capable: bool = False
    # Care standard for this ward's beds.
    requires_oxygen: bool = False
    requires_monitor: bool = False
    # Installed oxygen points / cardiac monitors serving the ward.
    oxygen_points: int = 0
    monitors: int = 0
    protected_reserve: int = 0
    acuity_weight: int = 1
    # Mean/spread of length of stay in hours, used to place expected discharges.
    los_hours: int = 96


@dataclass(frozen=True)
class HospitalPlan:
    id: str
    name: str
    district: str
    facility_type: str
    latitude: float
    longitude: float
    is_primary: bool
    wards: list[WardPlan]
    # Hospital-level spare pools -- these are the levers the optimiser may pull.
    cleaning_teams: int = 0
    beds_per_cleaning_team: int = 2
    float_nurses: int = 0
    spare_oxygen_points: int = 0
    spare_monitors: int = 0
    ventilators_total: int = 0
    ventilators_available: int = 0


# --------------------------------------------------------------------------
# Primary facility: the hospital the demo opens on.
# --------------------------------------------------------------------------
PRIMARY = HospitalPlan(
    id="TN-RNP-DHQ",
    name="Government District Headquarters Hospital, Ranipet",
    district="Ranipet",
    facility_type="DISTRICT_HOSPITAL",
    latitude=12.9249,
    longitude=79.3308,
    is_primary=True,
    cleaning_teams=3,
    beds_per_cleaning_team=2,
    float_nurses=2,
    spare_oxygen_points=3,
    spare_monitors=1,
    ventilators_total=14,
    ventilators_available=3,
    wards=[
        WardPlan(
            id="TN-RNP-DHQ-W01",
            name="General Medicine (Male)",
            specialty="GENERAL_MEDICINE",
            capacity=90,
            occupied=76,
            cleaning=2,
            maintenance=1,
            beds_per_nurse=5,
            nurses_required=18,
            nurses_available=17,
            oxygen_capable=True,
            acuity_weight=2,
            los_hours=108,
        ),
        WardPlan(
            id="TN-RNP-DHQ-W02",
            name="General Medicine (Female)",
            specialty="GENERAL_MEDICINE",
            capacity=90,
            occupied=75,
            cleaning=2,
            beds_per_nurse=5,
            nurses_required=18,
            nurses_available=17,
            oxygen_capable=True,
            acuity_weight=2,
            los_hours=108,
        ),
        WardPlan(
            id="TN-RNP-DHQ-W03",
            name="General Surgery",
            specialty="SURGERY",
            capacity=70,
            occupied=58,
            cleaning=1,
            beds_per_nurse=5,
            nurses_required=14,
            nurses_available=14,
            oxygen_capable=True,
            acuity_weight=2,
            los_hours=120,
        ),
        WardPlan(
            id="TN-RNP-DHQ-W04",
            name="Paediatrics",
            specialty="PAEDIATRICS",
            capacity=60,
            occupied=50,
            cleaning=1,
            beds_per_nurse=4,
            nurses_required=15,
            nurses_available=15,
            oxygen_capable=True,
            acuity_weight=3,
            los_hours=84,
        ),
        WardPlan(
            id="TN-RNP-DHQ-W05",
            name="Obstetrics & Gynaecology",
            specialty="OBSTETRICS",
            capacity=60,
            occupied=49,
            cleaning=1,
            beds_per_nurse=5,
            nurses_required=12,
            nurses_available=12,
            oxygen_capable=True,
            acuity_weight=3,
            los_hours=60,
        ),
        WardPlan(
            id="TN-RNP-DHQ-W06",
            name="Orthopaedics",
            specialty="ORTHOPAEDICS",
            capacity=45,
            occupied=38,
            cleaning=1,
            maintenance=1,
            beds_per_nurse=6,
            nurses_required=8,
            nurses_available=7,
            acuity_weight=1,
            los_hours=132,
        ),
        WardPlan(
            id="TN-RNP-DHQ-W07",
            name="Intensive Care Unit",
            specialty="CRITICAL_CARE",
            capacity=30,
            occupied=28,
            beds_per_nurse=1,
            nurses_required=30,
            nurses_available=30,
            oxygen_capable=True,
            requires_oxygen=True,
            requires_monitor=True,
            oxygen_points=30,
            monitors=28,
            protected_reserve=2,
            acuity_weight=5,
            los_hours=144,
        ),
        WardPlan(
            id="TN-RNP-DHQ-W08",
            name="High Dependency Unit",
            specialty="HDU",
            capacity=25,
            occupied=21,
            beds_per_nurse=2,
            nurses_required=13,
            nurses_available=13,
            oxygen_capable=True,
            requires_oxygen=True,
            oxygen_points=23,
            protected_reserve=1,
            acuity_weight=4,
            los_hours=110,
        ),
        WardPlan(
            id="TN-RNP-DHQ-W09",
            name="Isolation / Infectious Diseases",
            specialty="ISOLATION",
            capacity=20,
            occupied=15,
            beds_per_nurse=4,
            nurses_required=5,
            nurses_available=5,
            oxygen_capable=True,
            isolation_capable=True,
            requires_oxygen=True,
            oxygen_points=18,
            acuity_weight=4,
            los_hours=120,
        ),
        WardPlan(
            id="TN-RNP-DHQ-W10",
            name="Emergency Observation",
            specialty="EMERGENCY",
            capacity=10,
            occupied=7,
            beds_per_nurse=3,
            nurses_required=4,
            nurses_available=4,
            oxygen_capable=True,
            protected_reserve=2,
            acuity_weight=5,
            los_hours=14,
        ),
    ],
)


# --------------------------------------------------------------------------
# The rest of the district network. These deliberately exhibit the remaining
# blocker types (admin hold, isolation reserve) so the taxonomy is not
# demonstrated only by the primary facility.
# --------------------------------------------------------------------------
PEERS = [
    HospitalPlan(
        id="TN-RNP-TH-ARK",
        name="Government Taluk Hospital, Arakkonam",
        district="Ranipet",
        facility_type="TALUK_HOSPITAL",
        latitude=13.0839,
        longitude=79.6710,
        is_primary=False,
        cleaning_teams=1,
        float_nurses=0,
        spare_oxygen_points=0,
        ventilators_total=4,
        ventilators_available=0,
        wards=[
            WardPlan(
                id="TN-RNP-TH-ARK-W01",
                name="General Medicine",
                specialty="GENERAL_MEDICINE",
                capacity=60,
                occupied=58,
                cleaning=1,
                beds_per_nurse=6,
                nurses_required=10,
                nurses_available=8,
                oxygen_capable=True,
                acuity_weight=2,
                los_hours=100,
            ),
            WardPlan(
                id="TN-RNP-TH-ARK-W02",
                name="General Surgery",
                specialty="SURGERY",
                capacity=30,
                occupied=28,
                admin_hold=1,
                beds_per_nurse=6,
                nurses_required=5,
                nurses_available=5,
                acuity_weight=2,
                los_hours=110,
            ),
            WardPlan(
                id="TN-RNP-TH-ARK-W03",
                name="High Dependency Unit",
                specialty="HDU",
                capacity=12,
                occupied=12,
                beds_per_nurse=2,
                nurses_required=6,
                nurses_available=6,
                oxygen_capable=True,
                requires_oxygen=True,
                oxygen_points=12,
                protected_reserve=1,
                acuity_weight=4,
                los_hours=115,
            ),
            WardPlan(
                id="TN-RNP-TH-ARK-W04",
                name="Emergency Observation",
                specialty="EMERGENCY",
                capacity=18,
                occupied=17,
                beds_per_nurse=3,
                nurses_required=6,
                nurses_available=6,
                oxygen_capable=True,
                protected_reserve=2,
                acuity_weight=5,
                los_hours=12,
            ),
        ],
    ),
    HospitalPlan(
        id="TN-RNP-TH-WLJ",
        name="Government Taluk Hospital, Walajapet",
        district="Ranipet",
        facility_type="TALUK_HOSPITAL",
        latitude=12.9268,
        longitude=79.3627,
        is_primary=False,
        cleaning_teams=2,
        float_nurses=1,
        spare_oxygen_points=2,
        ventilators_total=3,
        ventilators_available=2,
        wards=[
            WardPlan(
                id="TN-RNP-TH-WLJ-W01",
                name="General Medicine",
                specialty="GENERAL_MEDICINE",
                capacity=50,
                occupied=33,
                cleaning=2,
                beds_per_nurse=6,
                nurses_required=9,
                nurses_available=9,
                oxygen_capable=True,
                acuity_weight=2,
                los_hours=96,
            ),
            WardPlan(
                id="TN-RNP-TH-WLJ-W02",
                name="Obstetrics & Gynaecology",
                specialty="OBSTETRICS",
                capacity=25,
                occupied=16,
                beds_per_nurse=5,
                nurses_required=5,
                nurses_available=5,
                oxygen_capable=True,
                acuity_weight=3,
                los_hours=54,
            ),
            WardPlan(
                id="TN-RNP-TH-WLJ-W03",
                name="Isolation Block",
                specialty="ISOLATION",
                capacity=15,
                occupied=6,
                isolation_reserved=3,
                beds_per_nurse=4,
                nurses_required=4,
                nurses_available=4,
                oxygen_capable=True,
                isolation_capable=True,
                requires_oxygen=True,
                oxygen_points=15,
                acuity_weight=4,
                los_hours=120,
            ),
        ],
    ),
    HospitalPlan(
        id="TN-RNP-CHC-SLG",
        name="Community Health Centre, Sholinghur",
        district="Ranipet",
        facility_type="CHC",
        latitude=13.1180,
        longitude=79.4230,
        is_primary=False,
        cleaning_teams=1,
        float_nurses=0,
        wards=[
            WardPlan(
                id="TN-RNP-CHC-SLG-W01",
                name="General Ward",
                specialty="GENERAL_MEDICINE",
                capacity=40,
                occupied=31,
                cleaning=1,
                maintenance=2,
                beds_per_nurse=8,
                nurses_required=5,
                nurses_available=4,
                acuity_weight=1,
                los_hours=84,
            ),
            WardPlan(
                id="TN-RNP-CHC-SLG-W02",
                name="Maternity",
                specialty="OBSTETRICS",
                capacity=20,
                occupied=12,
                beds_per_nurse=5,
                nurses_required=4,
                nurses_available=4,
                oxygen_capable=True,
                acuity_weight=3,
                los_hours=48,
            ),
        ],
    ),
    HospitalPlan(
        id="TN-VLR-GMCH",
        name="Government Medical College Hospital, Vellore",
        district="Ranipet",
        facility_type="MEDICAL_COLLEGE",
        latitude=12.9165,
        longitude=79.1325,
        is_primary=False,
        cleaning_teams=4,
        float_nurses=3,
        spare_oxygen_points=6,
        spare_monitors=2,
        ventilators_total=26,
        ventilators_available=9,
        wards=[
            WardPlan(
                id="TN-VLR-GMCH-W01",
                name="General Medicine",
                specialty="GENERAL_MEDICINE",
                capacity=110,
                occupied=88,
                cleaning=3,
                beds_per_nurse=6,
                nurses_required=19,
                nurses_available=19,
                oxygen_capable=True,
                acuity_weight=2,
                los_hours=104,
            ),
            WardPlan(
                id="TN-VLR-GMCH-W02",
                name="General Surgery",
                specialty="SURGERY",
                capacity=60,
                occupied=44,
                cleaning=1,
                beds_per_nurse=6,
                nurses_required=10,
                nurses_available=10,
                oxygen_capable=True,
                acuity_weight=2,
                los_hours=118,
            ),
            WardPlan(
                id="TN-VLR-GMCH-W03",
                name="Intensive Care Unit",
                specialty="CRITICAL_CARE",
                capacity=32,
                occupied=25,
                beds_per_nurse=1,
                nurses_required=32,
                nurses_available=29,
                oxygen_capable=True,
                requires_oxygen=True,
                requires_monitor=True,
                oxygen_points=32,
                monitors=32,
                protected_reserve=3,
                acuity_weight=5,
                los_hours=150,
            ),
            WardPlan(
                id="TN-VLR-GMCH-W04",
                name="Isolation / Infectious Diseases",
                specialty="ISOLATION",
                capacity=18,
                occupied=9,
                beds_per_nurse=4,
                nurses_required=5,
                nurses_available=5,
                oxygen_capable=True,
                isolation_capable=True,
                requires_oxygen=True,
                oxygen_points=18,
                acuity_weight=4,
                los_hours=126,
            ),
        ],
    ),
]

DISTRICT: list[HospitalPlan] = [PRIMARY, *PEERS]
DISTRICT_NAME = "Ranipet"


# --------------------------------------------------------------------------
# Derived demand parameters
# --------------------------------------------------------------------------
# Share of emergency arrivals that result in an inpatient admission.
ADMISSION_SHARE = 0.34


def expected_daily_discharges(hp: HospitalPlan) -> float:
    """Discharges per day implied by current occupancy and ward length of stay.

    The demand history is generated from this rather than from a hand-picked
    number, so admissions and discharges balance: a hospital sitting at stable
    occupancy must admit roughly what it discharges. Without this the forecast
    would project the wards quietly emptying themselves.
    """
    return sum(w.occupied * 24.0 / w.los_hours for w in hp.wards)


def expected_hourly_arrivals(hp: HospitalPlan) -> float:
    """Mean hourly emergency arrivals consistent with that discharge rate."""
    return expected_daily_discharges(hp) / ADMISSION_SHARE / 24.0
