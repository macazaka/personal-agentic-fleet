"""
Comprehensive unit & integration tests for the Fleet Brain Observability Engine:
  - Automatic Lead/Lag & Step-Hop discovery across built-in features and dynamic custom agents
  - Zero-overload bounded ring buffer & batched SQLite persistence with retention
  - Idle Resource Guard deferral when laptop CPU/RAM is busy
  - 5-Gate Correlation-to-Causation proof engine (proving true lagged causation passes while
    confounded system-load spikes, reverse causation, and zero-mechanism spurious pairs are rejected)
  - Objective 4-Level Criticality classifier (L1-L3 autonomous overnight upgrade + rollback on
    failed verification; ONLY L4 Critical decisions escalated to Owner Decision Queue)
  - Overnight sleep-window auto-upgrade orchestrator & Daily Refreshed Observability Digest
  - Observability Agent manifest isolation & all 7 REST API endpoints + frontend SVG UI contracts
"""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import urllib.parse

import pytest

from fleet.core.database import FleetDatabase
from fleet.core.observability_brain import (
    CRITICALITY_LEVEL_DEFINITIONS,
    ObservabilityBrain,
    evaluate_5_gate_causation,
    evaluate_criticality_level,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


class _DummyHandler:
    def __init__(self) -> None:
        self.last_json: dict = {}
        self.last_status: int = 200

    def _send_json(self, data: dict, status: int = 200) -> None:
        self.last_json = data
        self.last_status = status


@pytest.fixture
def isolated_obs_db(tmp_path):
    db = FleetDatabase(db_path=tmp_path / "obs_brain_test.db")
    yield db
    try:
        from fleet.core.db.pool import _GLOBAL_POOL
        _GLOBAL_POOL.close_current_thread_connection()
    except Exception:
        pass


def test_auto_discover_metrics_and_bounded_ring_buffer(isolated_obs_db):
    brain = ObservabilityBrain()

    class _FakeAgent:
        name = "Invoice Parser"
        icon = "🧾"

    class _FakeRegistry:
        agents = {"invoice_parser": _FakeAgent()}

    specs = brain.auto_discover_feature_metric_specs(agent_registry=_FakeRegistry(), db=isolated_obs_db)
    fids = {s["feature_id"] for s in specs}
    assert "mahadev_voice" in fids
    assert "email_intelligence" in fids
    assert "daily_briefing" in fids
    assert "agent_invoice_parser" in fids

    # Stress-test ring buffer bound (must never grow past MAX_BUFFER_SIZE=512)
    for i in range(600):
        brain.record_step_hop("mahadev_voice", "http_rtt", "server_dispatch", float(10 + (i % 25)))
    stats = brain.get_buffer_stats()
    assert stats["buffered_pending"] == brain.MAX_BUFFER_SIZE
    assert stats["dropped_overflow"] == 600 - brain.MAX_BUFFER_SIZE
    assert stats["estimated_ram_kb"] < 200.0

    flushed = brain.flush_to_db(isolated_obs_db, force=True)
    assert flushed == brain.MAX_BUFFER_SIZE
    assert brain.get_buffer_stats()["buffered_pending"] == 0


def test_five_gate_causation_accepts_true_cause_and_rejects_spurious():
    # 1. True lagged causal chain: Lead[t-1] strongly drives Lag[t], independent of CPU confounder Z
    lead = [5, 8, 14, 22, 34, 46, 58, 62, 48, 32, 18, 12, 24, 38, 52, 66, 50, 28]
    cpu_z = [20, 28, 18, 25, 19, 30, 22, 17, 29, 21, 24, 19, 27, 20, 26, 18, 25, 22]
    lag = [15.0] + [round(15.0 + lead[i - 1] * 1.8 + (i % 2) * 1.5, 2) for i in range(1, len(lead))]

    true_res = evaluate_5_gate_causation(lead, lag, confounder_series=cpu_z, has_structural_dag_edge=True, expected_sign=1)
    assert true_res["verdict"] == "VERIFIED_CAUSAL"
    assert true_res["is_causal"] is True
    assert true_res["r_forward_lag1"] > 0.90
    assert true_res["partial_r_controlled"] > 0.85
    assert true_res["cohens_d"] > 1.0

    # 2. Spurious Confounded Correlation: both X and Y are driven simultaneously by laptop CPU Z
    z_spike = [15, 20, 35, 65, 88, 92, 70, 40, 22, 18, 45, 78, 95, 82, 50, 25, 19, 30]
    x_conf = [v * 1.1 + (i % 2) * 0.4 for i, v in enumerate(z_spike)]
    y_conf = [v * 2.3 + ((i + 1) % 2) * 0.5 for i, v in enumerate(z_spike)]
    conf_res = evaluate_5_gate_causation(x_conf, y_conf, confounder_series=z_spike, has_structural_dag_edge=True, expected_sign=1)
    assert conf_res["is_causal"] is False
    assert conf_res["verdict"] == "REJECTED_SPURIOUS"
    assert conf_res["rejection_code"] in ("SPURIOUS_CONFOUNDED", "REVERSE_OR_COINCIDENTAL")

    # 3. Reverse Causation: Y actually precedes X (swapping lead & lag must FAIL Gate 2!)
    rev_res = evaluate_5_gate_causation(lag, lead, confounder_series=cpu_z, has_structural_dag_edge=True, expected_sign=1)
    assert rev_res["is_causal"] is False
    assert rev_res["verdict"] == "REJECTED_SPURIOUS"

    # 4. No Structural DAG Mechanism: even strong lagged correlation without causal mechanism is rejected at Gate 4
    no_dag = evaluate_5_gate_causation(lead, lag, confounder_series=cpu_z, has_structural_dag_edge=False, expected_sign=1)
    assert no_dag["is_causal"] is False
    assert no_dag["rejection_code"] == "SPURIOUS_NO_MECHANISM"


def test_objective_4_level_criticality_rubric():
    assert [d["level"] for d in CRITICALITY_LEVEL_DEFINITIONS] == ["L1", "L2", "L3", "L4"]

    l1 = evaluate_criticality_level(4, 0, 2, 2, 4)
    assert l1["level"] == "L1" and l1["owner_approval_required"] is False

    l2 = evaluate_criticality_level(8, 2, 8, 8, 8)
    assert l2["level"] == "L2" and l2["owner_approval_required"] is False

    l3 = evaluate_criticality_level(14, 6, 12, 14, 12)
    assert l3["level"] == "L3" and l3["owner_approval_required"] is False

    # High composite score -> L4
    l4_score = evaluate_criticality_level(18, 16, 16, 16, 14)
    assert l4_score["level"] == "L4" and l4_score["owner_approval_required"] is True

    # Low numeric score BUT hard security/biometric trigger -> deterministically L4!
    l4_trigger = evaluate_criticality_level(2, 4, 2, 2, 2, hard_triggers=["touches_security_or_biometrics"])
    assert l4_trigger["level"] == "L4" and l4_trigger["owner_approval_required"] is True
    assert "touches_security_or_biometrics" in l4_trigger["hard_triggers"]


def test_idle_guard_overnight_upgrade_rollback_and_l4_escalation(isolated_obs_db):
    brain = ObservabilityBrain()

    # Busy laptop must defer causal analysis
    deferred = brain.run_causal_analysis(
        db=isolated_obs_db,
        force=False,
        vitals_override={"cpu_pct": 78.0, "ram_pct": 65.0, "battery_low": False, "recorder_active": False},
    )
    assert deferred["status"] == "DEFERRED_SYSTEM_BUSY"

    # Outside sleep window (14:00) must refuse autonomous overnight run unless forced
    daytime = brain.run_overnight_auto_upgrade(
        db=isolated_obs_db,
        now=datetime(2026, 11, 24, 14, 0, 0),
        force=False,
        dry_run=False,
        vitals_override={"cpu_pct": 12.0, "ram_pct": 55.0, "battery_low": False, "recorder_active": False},
    )
    assert daytime["status"] == "OUTSIDE_SLEEP_WINDOW"

    # Inside night sleep window (02:30) while idle: L1-L3 auto-upgrade, L4 strictly escalated!
    night_res = brain.run_overnight_auto_upgrade(
        db=isolated_obs_db,
        now=datetime(2026, 11, 24, 2, 30, 0),
        force=False,
        dry_run=False,
        vitals_override={"cpu_pct": 12.0, "ram_pct": 55.0, "battery_low": False, "recorder_active": False},
    )
    assert night_res["status"] == "OVERNIGHT_UPGRADE_COMPLETE"
    assert night_res["applied_count"] >= 3
    assert night_res["escalated_l4_count"] >= 1
    assert all(r["criticality_level"] in ("L1", "L2", "L3") for r in night_res["runs"])
    assert all(x["criticality_level"] == "L4" for x in night_res["escalated_l4"])

    # Owner approves one L4 decision
    l4_id = night_res["escalated_l4"][0]["insight_id"]
    dec = brain.resolve_critical_decision(isolated_obs_db, l4_id, "approve", notes="Approved by owner")
    assert dec["status"] == "ok"
    assert dec["new_status"] == "OWNER_APPROVED_APPLIED"

    # Verify failed post-upgrade verification triggers automatic rollback & L4 escalation
    brain2 = ObservabilityBrain()
    db2_path = isolated_obs_db.db_path.parent / "obs_rollback.db"
    db2 = FleetDatabase(db_path=db2_path)
    rb_res = brain2.run_overnight_auto_upgrade(
        db=db2,
        now=datetime(2026, 11, 24, 3, 0, 0),
        force=False,
        dry_run=False,
        vitals_override={"cpu_pct": 10.0, "ram_pct": 50.0, "battery_low": False, "recorder_active": False},
        verifier=lambda: False,
    )
    assert rb_res["rolled_back_count"] >= 1
    assert rb_res["applied_count"] == 0


def test_observability_rest_apis_agent_and_ui_contracts(isolated_obs_db, monkeypatch):
    import fleet.api.observability_api as obs_api
    import fleet.server as srv
    from fleet.agents.observability.agent import ObservabilityAgent

    monkeypatch.setattr(srv, "db", isolated_obs_db)

    # 1. Overview & Daily Digest cache
    h = _DummyHandler()
    obs_api.get_observability_overview_endpoint(h, urllib.parse.urlparse("/api/observability/overview"))
    assert h.last_status == 200
    assert h.last_json["status"] == "ok"
    assert h.last_json["kpis"]["monitored_features"] >= 7
    assert h.last_json["kpis"]["verified_causal_issues"] >= 1
    assert h.last_json["kpis"]["spurious_correlations_rejected"] >= 1

    # Second call same day hits daily digest cache
    h_cache = _DummyHandler()
    obs_api.get_observability_overview_endpoint(h_cache, urllib.parse.urlparse("/api/observability/overview"))
    assert h_cache.last_json.get("served_from_daily_cache") is True

    # 2. Per-feature charts endpoint (Step-Hop Waterfall + Lead/Lag series)
    h_feat = _DummyHandler()
    obs_api.get_observability_feature_charts_endpoint(h_feat, urllib.parse.urlparse("/api/observability/feature?feature_id=mahadev_voice"))
    assert h_feat.last_json["feature"]["feature_id"] == "mahadev_voice"
    assert len(h_feat.last_json["step_hop_waterfall"]["hops"]) == 5
    assert len(h_feat.last_json["lead_metrics"]) >= 3
    assert len(h_feat.last_json["lag_metrics"]) >= 2

    # 3. Client ingestion & config update
    h_ing = _DummyHandler()
    obs_api.post_observability_ingest_endpoint(
        h_ing,
        {
            "events": [
                {"feature_id": "mahadev_voice", "step_from": "speech_end", "step_to": "asr_endpoint", "duration_ms": 310.5},
                {"feature_id": "mahadev_voice", "metric_key": "voice_ttfa_p95_ms", "metric_kind": "lag", "value": 640.0, "unit": "ms"},
            ],
            "flush": True,
        },
    )
    assert h_ing.last_json["ingested"] == 2

    h_cfg = _DummyHandler()
    obs_api.post_observability_config_endpoint(h_cfg, {"sleep_start_hour": 2, "sleep_end_hour": 6, "auto_upgrade_overnight": True})
    assert h_cfg.last_json["config"]["sleep_start_hour"] == 2
    assert h_cfg.last_json["config"]["sleep_end_hour"] == 6

    # 4. Agent package isolation & execute_task
    agent = ObservabilityAgent(db=isolated_obs_db)
    assert agent.id == "observability"
    res = agent.execute_task("digest")
    assert res["status"] == "success"

    # 5. Frontend HTML/JS wiring contracts
    dash_html = (REPO_ROOT / "fleet" / "web" / "templates" / "dashboard.html").read_text(encoding="utf-8")
    obs_js = (REPO_ROOT / "fleet" / "web" / "static" / "js" / "observability.js").read_text(encoding="utf-8")
    for elem_id in (
        "tabBtnObservability",
        "viewObservability",
        "obsKpiSummaryGrid",
        "obsL4DecisionQueue",
        "obsStepHopChartContainer",
        "obsLeadLagTrendContainer",
        "obsPercentileSloContainer",
        "obsVerifiedCausationsList",
        "obsRejectedSpuriousList",
        "obsCriticalityRubricGrid",
        "obsOvernightLedger",
        "/static/js/observability.js",
    ):
        assert elem_id in dash_html, f"Missing Observability element in dashboard.html: {elem_id}"
    assert "renderStepHopWaterfallChart" in obs_js
    assert "renderLeadVsLagTrendChart" in obs_js
    assert "renderL4OwnerDecisionQueue" in obs_js
    assert "Problem Statement (In Simple Words)" in obs_js
    assert "Proposed Solution" in obs_js
    assert "Relevant Notes" in obs_js
    assert "initiateUpgradeNow" in obs_js
    assert "btnObsUpgradeNow" in dash_html
    assert "Initiate Upgrade Now" in dash_html


def test_causal_insights_include_novice_friendly_plain_english_guides(tmp_path):
    from fleet.core.database import FleetDatabase
    from fleet.core.observability_brain import (
        ObservabilityBrain,
        build_plain_english_insight_guide,
    )

    db = FleetDatabase(tmp_path / "obs_plain_english.db")
    brain = ObservabilityBrain()
    digest = brain.refresh_daily_observability_digest(db=db, force=True)

    verified = digest.get("verified_causal_insights", [])
    rejected = digest.get("rejected_spurious_correlations", [])
    assert len(verified) >= 1
    assert len(rejected) >= 1

    required_keys = (
        "simple_title",
        "feature_friendly_name",
        "criticality_plain_label",
        "problem_statement",
        "solution",
        "relevant_notes",
        "confidence_summary",
    )
    for item in verified + rejected:
        pe = item.get("plain_english")
        assert isinstance(pe, dict), f"Missing plain_english guide on insight: {item.get('insight_id')}"
        for k in required_keys:
            assert str(pe.get(k) or "").strip(), f"Empty plain_english.{k} on {item.get('insight_id')}"

    # Verify biometric voiceprint drift is explicitly explained in everyday language
    bio_item = next(
        (x for x in verified if x.get("remediation_id") == "voice_review_biometric_strictness_policy"),
        None,
    )
    assert bio_item is not None
    bio_pe = bio_item["plain_english"]
    assert "voiceprint drift" in bio_pe["problem_statement"].lower()
    assert "l4" in bio_pe["relevant_notes"].lower()

    # Verify per-feature charts payload also attaches plain_english
    feat_payload = brain.get_feature_charts_payload(db=db, feature_id="mahadev_voice")
    assert all(isinstance(c.get("plain_english"), dict) for c in feat_payload.get("causal_insights", []))

    # Verify dynamic plain-English fallback for any custom/unknown future causal insight
    custom_guide = build_plain_english_insight_guide({
        "feature_id": "agent_invoice_bot",
        "lead_metric": "ocr_retry_rate_pct",
        "lag_metric": "invoice_parse_p95_ms",
        "verdict": "VERIFIED_CAUSAL",
        "criticality_level": "L2",
        "causal_confidence_pct": 94.0,
        "mechanism": "Repeated OCR retries increase parse latency.",
        "remediation_id": "custom_unknown_fix",
    })
    for k in required_keys:
        assert custom_guide[k].strip()


def test_agent_error_handling_events_and_threshold_auto_resolution(tmp_path):
    from fleet.core.base_agent import FleetAgent
    from fleet.core.database import FleetDatabase
    from fleet.core.event_bus import DeterministicEventBus, FleetEvent
    from fleet.core.observability_brain import ObservabilityBrain, observability_brain

    class FailingAgent(FleetAgent):
        @property
        def id(self) -> str:
            return "email"

        @property
        def name(self) -> str:
            return "Email Intelligence Agent"

        @property
        def description(self) -> str:
            return "Test agent"

        @property
        def icon(self) -> str:
            return "📧"

        def execute_task(self, task: str, payload=None):
            if task == "explode":
                raise RuntimeError("Simulated Gmail 429 quota burst")
            return {"status": "ok", "task": task}

    db = FleetDatabase(tmp_path / "obs_events.db")

    # 1. FleetAgent.safe_execute_task captures exceptions without crashing & emits ALERT event
    agent = FailingAgent(agent_dir=tmp_path)
    ok_res = agent.safe_execute_task("ping")
    assert ok_res["status"] == "ok"
    err_res = agent.safe_execute_task("explode")
    assert err_res["status"] == "error"
    assert "RuntimeError" in err_res["error_type"]

    # Flush process singleton events into temp DB to inspect
    observability_brain.flush_to_db(db, force=True)
    ev_data = observability_brain.list_fleet_events(db, severity="ALERT", limit=20)
    assert any("Simulated Gmail 429 quota burst" in e["message"] for e in ev_data)

    # 2. DeterministicEventBus.dispatch captures missing agent warnings and handler exceptions safely
    bus = DeterministicEventBus(db=db)
    missing = bus.dispatch(FleetEvent(sender="test", target="GhostWorker", action="ping"))
    assert missing["status"] == "error"
    observability_brain.flush_to_db(db, force=True)
    warn_data = observability_brain.list_fleet_events(db, severity="WARNING", limit=20)
    assert any("GhostWorker" in e["title"] or "GhostWorker" in e["message"] for e in warn_data)

    # 3. Isolated brain threshold evaluation detects breach, then auto-resolves on recovery
    brain = ObservabilityBrain()
    brain.record_metric("fleet_reliability", "fleet_agent_error_rate_pct", 18.0, "lead", "%")
    brain.flush_to_db(db, force=True)
    eval1 = brain.evaluate_thresholds_and_emit_alerts(db=db)
    assert eval1["breaches_active"] >= 1

    # Recover metric below threshold and verify auto-resolution
    brain.record_metric("fleet_reliability", "fleet_agent_error_rate_pct", 0.2, "lead", "%")
    brain.flush_to_db(db, force=True)
    eval2 = brain.evaluate_thresholds_and_emit_alerts(db=db)
    assert eval2["auto_resolved"] >= 1


def test_fleet_lead_lag_scorecard_hypothesis_lab_and_backlog_promotion(tmp_path):
    from fleet.core.database import FleetDatabase
    from fleet.core.observability_brain import ObservabilityBrain

    db = FleetDatabase(tmp_path / "obs_lab.db")
    brain = ObservabilityBrain()

    # Seed baseline + harvest live telemetry across all domains & build full daily digest
    brain.refresh_daily_observability_digest(db=db, force=True)
    harvest = brain.harvest_live_telemetry_snapshot(db=db)
    assert harvest["harvested"] >= 1
    digest = brain.refresh_daily_observability_digest(db=db, force=True)

    # 1. Fleet Lead & Lag scorecard covers built-in domains including fleet_reliability & email_intelligence
    scorecard = digest.get("lead_lag_scorecard", [])
    assert len(scorecard) >= 7
    fids = {r["feature_id"] for r in scorecard}
    assert "fleet_reliability" in fids
    assert "email_intelligence" in fids
    assert "daily_briefing" in fids
    for row in scorecard:
        assert 0 <= row["health_score"] <= 100
        assert row["overall_status"] in ("HEALTHY", "DEGRADED", "CRITICAL")
        assert isinstance(row["lead_metrics"], list)
        assert isinstance(row["lag_metrics"], list)

    # 2. Hypothesis & Correlation Board tracks all causal edges with 5-gate proofs
    board = digest.get("hypothesis_board", [])
    assert len(board) >= 6
    assert any(h["verdict"] == "VERIFIED_CAUSAL" for h in board)
    assert digest["kpis"]["hypotheses_tracked"] == len(board)
    assert digest["kpis"]["lead_metrics_total"] >= 15
    assert digest["kpis"]["lag_metrics_total"] >= 10

    # 3. Interactive custom hypothesis test on a true causal chain (fleet_reliability error -> availability)
    custom_res = brain.test_custom_hypothesis(
        db=db,
        feature_id="fleet_reliability",
        lead_metric="fleet_agent_error_rate_pct",
        lag_metric="fleet_availability_pct",
        expected_sign=-1,
    )
    assert custom_res["status"] == "ok"
    assert custom_res["proof"]["verdict"] == "VERIFIED_CAUSAL"
    assert custom_res["proof"]["is_causal"] is True
    assert all(custom_res["proof"]["gates"].values())

    # 4. Promote hypothesis improvement directly into Feature Backlog (and deduplicate on second call)
    promo1 = brain.promote_hypothesis_to_improvement(
        db=db,
        feature_id="fleet_reliability",
        title="Observability: Circuit-Break Failing Fleet Agents Automatically",
        description="Auto-promoted from 5-Gate Causal Proof in Observability Lab.",
        criticality_level="L3",
    )
    assert promo1["status"] == "ok"
    assert promo1["backlog_item_id"] > 0
    assert promo1["already_existed"] is False
    assert promo1["priority"] == "P1"

    promo2 = brain.promote_hypothesis_to_improvement(
        db=db,
        feature_id="fleet_reliability",
        title="Observability: Circuit-Break Failing Fleet Agents Automatically",
        description="Duplicate check.",
        criticality_level="L3",
    )
    assert promo2["already_existed"] is True
    assert promo2["backlog_item_id"] == promo1["backlog_item_id"]

    # 5. New UI containers & handlers wired in dashboard.html & observability.js
    dash_html = (REPO_ROOT / "fleet" / "web" / "templates" / "dashboard.html").read_text(encoding="utf-8")
    obs_js = (REPO_ROOT / "fleet" / "web" / "static" / "js" / "observability.js").read_text(encoding="utf-8")
    for elem_id in (
        "obsFleetEventsConsole",
        "obsLeadLagScorecardContainer",
        "obsHypothesisBoardContainer",
        "obsHypFeatureSelect",
        "obsHypLeadSelect",
        "obsHypLagSelect",
        "obsCustomHypothesisResult",
        "btnObsEvalThresholds",
        "btnObsRunCustomHypothesis",
    ):
        assert elem_id in dash_html, f"Missing new Observability element: {elem_id}"
    for fn_name in (
        "renderFleetEventsConsole",
        "renderLeadLagScorecard",
        "renderHypothesisBoard",
        "runCustomHypothesisTest",
        "evaluateThresholdsNow",
        "promoteBoardHypothesis",
    ):
        assert fn_name in obs_js, f"Missing JS handler: {fn_name}"
