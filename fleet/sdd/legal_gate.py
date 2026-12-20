"""
Legal, OSI Permissive License & CycloneDX SBOM Gate + Mandatory Weekly (`<= 7 Days` / `168 Hours`)
DPAPI HMAC-SHA256 Click-Wrap User-Risk & Zero-Indemnity Disclaimer Engine.
Traces to: `REQ-LEG-001`, `REQ-LEG-002`, `REQ-LEG-003`.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import hmac
import json
from pathlib import Path
import time
from typing import Any, Dict, List, Optional

from fleet.config import BASE_DIR, DATA_DIR, VERSION
from fleet.core.crypto_vault import get_or_create_master_key
from fleet.core.database import FleetDatabase
from fleet.sdd import req

PROJECT_ROOT = BASE_DIR.parent
DEFAULT_DISCLAIMER_PATH = PROJECT_ROOT / "DISCLAIMER.md"
WEEKLY_MAX_AGE_SECONDS = 7 * 24 * 3600  # 604,800 seconds (7 days / 168 hours hard ceiling)
DISCLAIMER_VERSION = "1.0.0"

CONFIRMATION_STATEMENT = (
    "I have read DISCLAIMER.md in full, agree to use Personal Agentic Fleet 100% at my sole and exclusive risk "
    "('AS IS' / 'AS AVAILABLE'), waive all warranties and liabilities, and acknowledge that the Licensor bears "
    "zero indemnification obligation of any kind."
)

OSI_PERMISSIVE_ALLOWLIST: frozenset[str] = frozenset(
    {
        "Apache-2.0",
        "MIT",
        "MIT OR Apache-2.0",
        "Apache-2.0 OR MIT",
        "Apache-2.0 AND BSD-3-Clause",
        "BSD-2-Clause",
        "BSD-3-Clause",
        "ISC",
        "PSF-2.0",
        "OFL-1.1",
        "SIL OFL-1.1",
        "Unlicense",
        "0BSD",
    }
)


class NonPermissiveLicenseError(ValueError):
    """Raised when any dependency violates PAF's 100% permissive OSI commercial-safe license mandate."""


class LegalComplianceGate:
    """Enforces 6-surface disclaimer presence, <=7-day HMAC click-wrap acknowledgment, and OSI SBOM hygiene."""

    def __init__(
        self,
        db: Optional[FleetDatabase] = None,
        disclaimer_path: Optional[Path] = None,
    ) -> None:
        self.db = db or FleetDatabase()
        self.disclaimer_path = disclaimer_path or DEFAULT_DISCLAIMER_PATH

    def _read_disclaimer(self) -> tuple[str, str]:
        if not self.disclaimer_path.is_file():
            return "", ""
        txt = self.disclaimer_path.read_text(encoding="utf-8")
        sha = hashlib.sha256(txt.encode("utf-8")).hexdigest()
        return txt, sha

    @staticmethod
    def _sign_ack(
        version: str,
        sha256_hex: str,
        ack_utc: str,
        exp_utc: str,
        statement: str,
    ) -> str:
        key = get_or_create_master_key()
        msg = f"paf-legal-v1|{version}|{sha256_hex}|{ack_utc}|{exp_utc}|{statement}".encode("utf-8")
        return hmac.new(key, msg, hashlib.sha256).hexdigest()

    @req("REQ-LEG-002")
    def get_acknowledgment_status(self, now_ts: Optional[float] = None) -> Dict[str, Any]:
        eff_now = float(now_ts) if now_ts is not None else time.time()
        disclaimer_md, current_sha = self._read_disclaimer()
        latest = self.db.get_latest_legal_acknowledgment()

        if not latest:
            return {
                "status": "ok",
                "is_valid": False,
                "reason": "never_acknowledged",
                "max_interval_days": 7,
                "seconds_remaining": 0,
                "days_remaining": 0.0,
                "disclaimer_version": DISCLAIMER_VERSION,
                "disclaimer_sha256": current_sha,
                "confirmation_statement": CONFIRMATION_STATEMENT,
                "disclaimer_markdown": disclaimer_md,
            }

        ack_utc = str(latest.get("acknowledged_at_utc") or "")
        exp_utc = str(latest.get("expires_at_utc") or "")
        row_sha = str(latest.get("disclaimer_sha256") or "")
        row_ver = str(latest.get("disclaimer_version") or DISCLAIMER_VERSION)
        row_stmt = str(latest.get("confirmation_statement") or "")
        row_sig = str(latest.get("hmac_signature") or "")

        expected_sig = self._sign_ack(row_ver, row_sha, ack_utc, exp_utc, row_stmt)
        if not hmac.compare_digest(expected_sig, row_sig):
            return {
                "status": "ok",
                "is_valid": False,
                "reason": "hmac_tampered",
                "max_interval_days": 7,
                "seconds_remaining": 0,
                "days_remaining": 0.0,
                "disclaimer_version": DISCLAIMER_VERSION,
                "disclaimer_sha256": current_sha,
                "confirmation_statement": CONFIRMATION_STATEMENT,
                "disclaimer_markdown": disclaimer_md,
            }

        if row_sha != current_sha:
            return {
                "status": "ok",
                "is_valid": False,
                "reason": "version_changed",
                "max_interval_days": 7,
                "seconds_remaining": 0,
                "days_remaining": 0.0,
                "disclaimer_version": DISCLAIMER_VERSION,
                "disclaimer_sha256": current_sha,
                "confirmation_statement": CONFIRMATION_STATEMENT,
                "disclaimer_markdown": disclaimer_md,
            }

        try:
            ack_epoch = datetime.fromisoformat(ack_utc).timestamp()
            exp_epoch = datetime.fromisoformat(exp_utc).timestamp()
        except Exception:
            ack_epoch = 0.0
            exp_epoch = 0.0

        # Hard enforce <= 7 days (604,800s) from acknowledged_at_utc regardless
        effective_exp = min(exp_epoch, ack_epoch + WEEKLY_MAX_AGE_SECONDS)
        remaining = effective_exp - eff_now
        if remaining <= 0:
            return {
                "status": "ok",
                "is_valid": False,
                "reason": "weekly_expired",
                "max_interval_days": 7,
                "seconds_remaining": 0,
                "days_remaining": 0.0,
                "acknowledged_at_utc": ack_utc,
                "expires_at_utc": exp_utc,
                "disclaimer_version": DISCLAIMER_VERSION,
                "disclaimer_sha256": current_sha,
                "confirmation_statement": CONFIRMATION_STATEMENT,
                "disclaimer_markdown": disclaimer_md,
            }

        return {
            "status": "ok",
            "is_valid": True,
            "reason": "valid",
            "max_interval_days": 7,
            "seconds_remaining": int(remaining),
            "days_remaining": round(remaining / 86400.0, 2),
            "acknowledged_at_utc": ack_utc,
            "expires_at_utc": exp_utc,
            "expires_at_epoch_ms": int(effective_exp * 1000),
            "disclaimer_version": DISCLAIMER_VERSION,
            "disclaimer_sha256": current_sha,
            "confirmation_statement": CONFIRMATION_STATEMENT,
            "disclaimer_markdown": disclaimer_md,
        }

    @req("REQ-LEG-002")
    def record_acknowledgment(
        self,
        accepted: bool,
        client_surface: str = "afcc_web",
        now_ts: Optional[float] = None,
    ) -> Dict[str, Any]:
        if not accepted:
            raise ValueError("Explicit acceptance of Use-At-Your-Own-Risk & Zero-Indemnity terms is mandatory")
        eff_now = float(now_ts) if now_ts is not None else time.time()
        _, current_sha = self._read_disclaimer()
        ack_dt = datetime.fromtimestamp(eff_now, tz=timezone.utc)
        exp_dt = datetime.fromtimestamp(eff_now + WEEKLY_MAX_AGE_SECONDS, tz=timezone.utc)
        ack_iso = ack_dt.isoformat()
        exp_iso = exp_dt.isoformat()
        sig = self._sign_ack(DISCLAIMER_VERSION, current_sha, ack_iso, exp_iso, CONFIRMATION_STATEMENT)

        self.db.insert_legal_acknowledgment(
            disclaimer_version=DISCLAIMER_VERSION,
            disclaimer_sha256=current_sha,
            acknowledged_at_utc=ack_iso,
            expires_at_utc=exp_iso,
            confirmation_statement=CONFIRMATION_STATEMENT,
            client_surface=client_surface,
            hmac_signature=sig,
        )
        return self.get_acknowledgment_status(now_ts=eff_now)

    @req("REQ-LEG-001")
    def verify_six_disclaimer_surfaces(self) -> Dict[str, Any]:
        checks = {
            "root_disclaimer_md": (PROJECT_ROOT / "DISCLAIMER.md").is_file(),
            "readme_md_notice": "DISCLAIMER.md" in (PROJECT_ROOT / "README.md").read_text(encoding="utf-8", errors="ignore"),
            "notice_file_ref": "DISCLAIMER.md" in (PROJECT_ROOT / "NOTICE").read_text(encoding="utf-8", errors="ignore"),
            "offline_wiki_corpus": "DISCLAIMER.md" in (BASE_DIR / "core" / "offline_wiki.py").read_text(encoding="utf-8", errors="ignore"),
            "cli_server_banner": "USE AT YOUR OWN RISK" in (BASE_DIR / "server.py").read_text(encoding="utf-8", errors="ignore"),
            "afcc_dashboard_footer_and_modal": "afccLegalPermanentFooter"
            in (BASE_DIR / "web" / "templates" / "dashboard.html").read_text(encoding="utf-8", errors="ignore"),
        }
        return {
            "all_surfaces_compliant": all(checks.values()),
            "surfaces": checks,
        }

    @req("REQ-LEG-003")
    def assert_osi_permissive_licenses(self, components: List[Dict[str, str]]) -> Dict[str, Any]:
        violations: List[Dict[str, str]] = []
        for comp in components:
            lic = str(comp.get("license") or "").strip()
            if lic not in OSI_PERMISSIVE_ALLOWLIST:
                violations.append({"name": str(comp.get("name") or "unknown"), "license": lic})
        if violations:
            raise NonPermissiveLicenseError(f"Blocked non-permissive/unapproved licenses: {violations}")
        return {"verified_components": len(components), "violations": []}

    @req("REQ-LEG-003")
    def export_cyclonedx_sbom(self, out_path: Optional[Path] = None) -> Dict[str, Any]:
        components = [
            {"name": "python-stdlib", "version": "3.14.7", "license": "PSF-2.0", "scope": "runtime"},
            {"name": "paf_sdd_core", "version": "0.1.0", "license": "Apache-2.0", "scope": "native-rust-pyo3"},
            {"name": "pyo3", "version": "0.24", "license": "MIT OR Apache-2.0", "scope": "native-rust-dep"},
            {"name": "serde", "version": "1.0", "license": "MIT OR Apache-2.0", "scope": "native-rust-dep"},
            {"name": "serde_json", "version": "1.0", "license": "MIT OR Apache-2.0", "scope": "native-rust-dep"},
            {"name": "sha2", "version": "0.10", "license": "MIT OR Apache-2.0", "scope": "native-rust-dep"},
        ]
        self.assert_osi_permissive_licenses(components)
        sbom = {
            "bomFormat": "CycloneDX",
            "specVersion": "1.5",
            "version": 1,
            "metadata": {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "component": {"name": "personal-agentic-fleet", "version": VERSION, "licenses": [{"license": {"id": "Apache-2.0"}}]},
            },
            "components": components,
        }
        target = out_path or (DATA_DIR / "sbom_cyclonedx.json")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(sbom, indent=2) + "\n", encoding="utf-8")
        return sbom
