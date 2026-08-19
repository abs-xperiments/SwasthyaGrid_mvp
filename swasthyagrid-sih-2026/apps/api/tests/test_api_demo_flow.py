"""End-to-end API test of the SIH demo path.

    login -> capacity -> Capacity Shadow -> forecast -> optimise
          -> approve -> capacity actually changes -> audit -> surge -> district

If this file passes, the demo works.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.seed.generator import DEMO_PASSWORD, seed_district
from app.seed.plan import DISTRICT_NAME, PRIMARY

H = PRIMARY.id


@pytest.fixture(scope="module")
def client(test_sessionmaker):
    """Reseed the test schema so approvals start from the known demo state."""
    db = test_sessionmaker()
    try:
        seed_district(db)
        db.commit()
    finally:
        db.close()
    with TestClient(app) as c:
        yield c


def _token(client: TestClient, username: str) -> dict[str, str]:
    r = client.post("/api/v1/auth/login", json={"username": username, "password": DEMO_PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="module")
def admin(client):
    return _token(client, "msuper")


# -- health ----------------------------------------------------------------
def test_health_and_readiness(client):
    assert client.get("/api/v1/health").json()["status"] == "ok"
    ready = client.get("/api/v1/ready").json()
    assert ready["status"] == "ready" and ready["seeded"] and ready["hospitals"] == 5


def test_demo_mode_is_on(client):
    assert client.get("/api/v1/health").json()["demo_mode"] is True


# -- auth ------------------------------------------------------------------
def test_login_rejects_bad_credentials(client):
    r = client.post("/api/v1/auth/login", json={"username": "msuper", "password": "wrong"})
    assert r.status_code == 401


def test_protected_endpoints_require_a_token(client):
    assert client.get(f"/api/v1/dashboard/summary?hospital_id={H}").status_code == 401


# -- capacity --------------------------------------------------------------
def test_dashboard_shows_the_demo_scenario(client, admin):
    s = client.get(f"/api/v1/dashboard/summary?hospital_id={H}", headers=admin).json()
    assert (s["total_beds"], s["occupied"], s["physical_vacant"]) == (500, 417, 83)
    assert (s["effective_capacity"], s["capacity_shadow"]) == (61, 22)
    assert s["demo_data"] is True


def test_capacity_detail_reconciles_and_names_every_blocked_bed(client, admin):
    d = client.get(f"/api/v1/dashboard/capacity?hospital_id={H}", headers=admin).json()
    counts = {b["blocker"]: b["count"] for b in d["blockers"]}
    assert counts["CLEANING"] == 8
    assert counts["STAFFING"] == 6
    assert counts["OXYGEN"] == 4
    assert counts["EQUIPMENT"] == 2
    assert counts["MAINTENANCE"] == 2
    assert sum(counts.values()) == d["capacity_shadow"] == len(d["blocked_beds"])
    # Each blocked bed can be traced to a ward and a human-readable cause.
    for bed in d["blocked_beds"]:
        assert bed["ward_name"] and bed["blocker_label"] and bed["detail"]


def test_ward_beds_expose_raw_state_alongside_the_derived_blocker(client, admin):
    wards = client.get(f"/api/v1/hospitals/{H}/wards", headers=admin).json()
    icu = next(w for w in wards if w["specialty"] == "CRITICAL_CARE")
    beds = client.get(f"/api/v1/wards/{icu['ward_id']}/beds", headers=admin).json()
    assert len(beds) == icu["bed_capacity"]
    blocked = [b for b in beds if b["blocker"]]
    assert len(blocked) == icu["capacity_shadow"]
    assert all(b["blocker"] == "EQUIPMENT" for b in blocked)


# -- forecast --------------------------------------------------------------
def test_forecast_returns_horizons_and_declares_its_quality(client, admin):
    f = client.get(f"/api/v1/forecast?hospital_id={H}", headers=admin).json()
    assert [h["horizon_hours"] for h in f["horizons"]] == [6, 12, 24, 48]
    assert f["quality"]["selected_model"] in ("SEASONAL_NAIVE", "GRADIENT_BOOSTING")
    assert f["quality"]["note"]
    assert any(p["is_actual"] for p in f["series"])
    assert any(not p["is_actual"] for p in f["series"])


# -- optimisation ----------------------------------------------------------
def test_optimisation_run_produces_explainable_recommendations(client, admin):
    r = client.post(
        "/api/v1/optimisation/run",
        json={"hospital_id": H, "scenario": "BASELINE"},
        headers=admin,
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["solver"] == "OR-Tools CP-SAT"
    assert body["solver_status"] == "OPTIMAL"
    assert body["total_gain_beds"] > 0
    assert body["projected_effective_capacity"] > body["current_effective_capacity"]
    assert body["binding_constraints"]
    # Maintenance is reported as unactionable rather than quietly ignored.
    assert body["unactionable"]
    assert all(u["blocker"] == "MAINTENANCE" for u in body["unactionable"])

    for rec in body["recommendations"]:
        assert rec["status"] == "PENDING"
        assert rec["reason"]["solver"] == "CP-SAT"
        assert rec["reason"]["requires_human_approval"] is True
        assert rec["expected_gain_beds"] > 0
        assert rec["explanation"]


def test_nothing_is_auto_executed(client, admin):
    """Running the optimiser must not change hospital state by itself."""
    before = client.get(f"/api/v1/dashboard/summary?hospital_id={H}", headers=admin).json()
    client.post("/api/v1/optimisation/run", json={"hospital_id": H}, headers=admin)
    after = client.get(f"/api/v1/dashboard/summary?hospital_id={H}", headers=admin).json()
    assert before["effective_capacity"] == after["effective_capacity"]


# -- governance ------------------------------------------------------------
def test_viewer_role_cannot_approve(client, admin):
    viewer = _token(client, "viewer")
    recs = client.get(
        f"/api/v1/recommendations?hospital_id={H}&status=PENDING", headers=admin
    ).json()
    r = client.post(
        f"/api/v1/recommendations/{recs[0]['id']}/approve", json={"note": ""}, headers=viewer
    )
    assert r.status_code == 403
    assert "not authorised" in r.json()["detail"]


def test_approval_applies_the_action_and_raises_effective_capacity(client, admin):
    before = client.get(f"/api/v1/dashboard/summary?hospital_id={H}", headers=admin).json()
    recs = client.get(
        f"/api/v1/recommendations?hospital_id={H}&status=PENDING", headers=admin
    ).json()
    rec = next(r for r in recs if r["reason"]["blocker"] == "CLEANING")

    r = client.post(
        f"/api/v1/recommendations/{rec['id']}/approve",
        json={"note": "Confirmed with nursing superintendent"},
        headers=admin,
    )
    assert r.status_code == 200, r.text
    result = r.json()

    assert result["applied"] is True
    assert result["recommendation"]["status"] == "APPROVED"
    assert result["capacity_after"] == result["capacity_before"] + rec["expected_gain_beds"]

    after = client.get(f"/api/v1/dashboard/summary?hospital_id={H}", headers=admin).json()
    assert after["effective_capacity"] > before["effective_capacity"]
    assert after["capacity_shadow"] < before["capacity_shadow"]


def test_a_decision_cannot_be_taken_twice(client, admin):
    recs = client.get(
        f"/api/v1/recommendations?hospital_id={H}&status=APPROVED", headers=admin
    ).json()
    r = client.post(
        f"/api/v1/recommendations/{recs[0]['id']}/approve", json={"note": ""}, headers=admin
    )
    assert r.status_code == 409


def test_rejection_records_the_decision_without_changing_state(client, admin):
    before = client.get(f"/api/v1/dashboard/summary?hospital_id={H}", headers=admin).json()
    recs = client.get(
        f"/api/v1/recommendations?hospital_id={H}&status=PENDING", headers=admin
    ).json()
    r = client.post(
        f"/api/v1/recommendations/{recs[0]['id']}/reject",
        json={"note": "Housekeeping already committed elsewhere"},
        headers=admin,
    )
    assert r.status_code == 200
    assert r.json()["applied"] is False
    assert r.json()["recommendation"]["status"] == "REJECTED"

    after = client.get(f"/api/v1/dashboard/summary?hospital_id={H}", headers=admin).json()
    assert after["effective_capacity"] == before["effective_capacity"]


def test_audit_trail_records_who_decided_what(client, admin):
    events = client.get(f"/api/v1/audit?hospital_id={H}", headers=admin).json()
    actions = {e["action"] for e in events}
    assert {"OPTIMISATION_RUN", "RECOMMENDATION_APPROVED", "RECOMMENDATION_REJECTED"} <= actions

    approved = next(e for e in events if e["action"] == "RECOMMENDATION_APPROVED")
    assert approved["actor"] == "msuper"
    assert approved["actor_role"] == "ADMINISTRATOR"
    assert (
        approved["before_state"]["effective_capacity"]
        < approved["after_state"]["effective_capacity"]
    )
    assert approved["after_state"]["note"]


# -- simulator -------------------------------------------------------------
@pytest.mark.parametrize("pct", [10, 25, 50])
def test_surge_simulator_scales_demand_consistently(client, admin, pct):
    r = client.post(
        "/api/v1/simulator/run",
        json={"hospital_id": H, "surge_pct": pct, "event_type": "DENGUE", "horizon_hours": 12},
        headers=admin,
    )
    assert r.status_code == 200, r.text
    s = r.json()
    assert s["surge_multiplier"] == 1 + pct / 100
    assert s["surged"]["expected_admissions"] >= s["baseline"]["expected_admissions"]
    assert s["solver_status"] == "OPTIMAL"
    assert s["narrative"]
    assert s["recommendations"]


def test_surge_never_consumes_protected_reserves(client, admin):
    s = client.post(
        "/api/v1/simulator/run",
        json={"hospital_id": H, "surge_pct": 50, "event_type": "MASS_CASUALTY"},
        headers=admin,
    ).json()
    assert s["protected_reserve_held"] > 0
    for a in s["allocations"]:
        assert a["capacity_used"] <= a["capacity_available"]


def test_surge_overflow_raises_transfer_reviews_not_transfers(client, admin):
    s = client.post(
        "/api/v1/simulator/run",
        json={"hospital_id": H, "surge_pct": 50, "event_type": "RESPIRATORY"},
        headers=admin,
    ).json()
    if sum(s["unallocated_by_acuity"].values()) > 0:
        for c in s["transfer_candidates"]:
            assert "authorisation" in " ".join(c["constraints_satisfied"]).lower()


def test_unknown_surge_event_is_rejected(client, admin):
    r = client.post(
        "/api/v1/simulator/run",
        json={"hospital_id": H, "surge_pct": 25, "event_type": "ALIEN_INVASION"},
        headers=admin,
    )
    assert r.status_code == 422


# -- district --------------------------------------------------------------
def test_district_overview_compares_all_five_hospitals(client, admin):
    d = client.get(f"/api/v1/districts/{DISTRICT_NAME}/overview", headers=admin).json()
    assert len(d["hospitals"]) == 5
    assert any(h["pressure"] == "CRITICAL" for h in d["hospitals"])
    assert any(h["pressure"] == "NORMAL" for h in d["hospitals"])
    assert d["total_effective_capacity"] > 0


def test_unknown_hospital_returns_404(client, admin):
    assert (
        client.get("/api/v1/dashboard/summary?hospital_id=NOPE", headers=admin).status_code == 404
    )


# -- governance regressions ------------------------------------------------
def test_rerunning_the_optimiser_never_resurrects_a_decided_recommendation(client, admin):
    """Regression: recommendation ids were once reused across runs, so a later run
    overwrote an approved recommendation and reset it to PENDING -- silently erasing
    the record of a decision an accountable operator had already taken."""
    client.post("/api/v1/optimisation/run", json={"hospital_id": H}, headers=admin)
    pending = client.get(
        f"/api/v1/recommendations?hospital_id={H}&status=PENDING", headers=admin
    ).json()
    target = pending[0]["id"]
    client.post(
        f"/api/v1/recommendations/{target}/approve", json={"note": "regression"}, headers=admin
    )

    client.post("/api/v1/optimisation/run", json={"hospital_id": H}, headers=admin)

    after = client.get(f"/api/v1/recommendations?hospital_id={H}", headers=admin).json()
    decided = next(r for r in after if r["id"] == target)
    assert decided["status"] == "APPROVED"


def test_superseded_recommendations_are_kept_not_deleted(client, admin):
    """A previous plan stays visible so operators can see what was proposed before."""
    client.post("/api/v1/optimisation/run", json={"hospital_id": H}, headers=admin)
    client.post("/api/v1/optimisation/run", json={"hospital_id": H}, headers=admin)
    superseded = client.get(
        f"/api/v1/recommendations?hospital_id={H}&status=SUPERSEDED", headers=admin
    ).json()
    assert superseded
    assert all(r["status"] == "SUPERSEDED" for r in superseded)
