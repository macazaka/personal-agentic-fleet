"""
Per-Laptop Bring-Your-Own (BYO) Google OAuth 2.0 Client Isolation Vault (`SDD-BYO-OAUTH-007`).

Guarantees strict per-laptop credential isolation across Personal Agentic Fleet installations:
  1. Zero shared/bundled developer Google OAuth Client IDs, Client Secrets, or Refresh Tokens.
  2. Each user configures their own Google Cloud OAuth 2.0 Desktop Client (via AFCC Browser UI or CLI),
     stored encrypted at rest (`AES-256-GCM + Windows DPAPI`) in `fleet/data/user/google_oauth_client.json`,
     cryptographically bound to that specific laptop's OS user login.
  3. Automatically migrates any legacy plaintext `fleet/data/credentials.json` or `*client_secret*.json`
     into the encrypted vault and removes the plaintext file so `client_secret` never sits unencrypted on disk.
  4. Loads decrypted `client_config` purely in RAM for `InstalledAppFlow.from_client_config(...)`.

Traces to: `REQ-OAUTH-001`, `REQ-OAUTH-002`, `REQ-OAUTH-003`.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Optional

from fleet.config import DATA_DIR
from fleet.core.crypto_vault import (
    get_encryption_posture_summary,
    is_json_file_encrypted_at_rest,
    read_encrypted_json_file,
    write_encrypted_json_file,
)
from fleet.sdd import req

_PLACEHOLDER_MARKERS = (
    "your_client_id",
    "your_client_secret",
    "your_google_cloud_project",
    "replace_with_your",
    "<client_id>",
    "<client_secret>",
    "example-client-id",
)


def mask_oauth_client_id(client_id: str) -> str:
    """Masks a Google OAuth Client ID for safe UI display without exposing full identifier."""
    cid = str(client_id or "").strip()
    if not cid:
        return ""
    suffix = ".apps.googleusercontent.com"
    core = cid[: -len(suffix)] if cid.endswith(suffix) else cid
    if len(core) <= 8:
        return "****" + (suffix if cid.endswith(suffix) else "")
    return f"{core[:4]}****{core[-4:]}" + (suffix if cid.endswith(suffix) else "")


class GoogleOAuthClientVault:
    """Manages per-laptop isolated, DPAPI+AES-256-GCM encrypted Google OAuth 2.0 Client credentials."""

    def __init__(self, data_dir: Optional[Path] = None) -> None:
        self.data_dir = data_dir if data_dir is not None else DATA_DIR

    @property
    def vault_file(self) -> Path:
        return self.data_dir / "user" / "google_oauth_client.json"

    def _find_legacy_plaintext_files(self) -> List[Path]:
        candidates: List[Path] = []
        std = self.data_dir / "credentials.json"
        if std.is_file():
            candidates.append(std)
        usr_std = self.data_dir / "user" / "credentials.json"
        if usr_std.is_file():
            candidates.append(usr_std)
        for p in sorted(self.data_dir.glob("*client_secret*.json")):
            if p.is_file() and not p.name.endswith(".example"):
                candidates.append(p)
        return candidates

    @staticmethod
    @req("REQ-OAUTH-001")
    def validate_and_normalize_client_config(
        raw_json_or_dict: Optional[Any] = None,
        client_id: str = "",
        client_secret: str = "",
        project_id: str = "",
    ) -> Dict[str, Any]:
        """Validates user-supplied Google OAuth 2.0 Desktop/Web credentials and rejects template placeholders."""
        extracted_cid = str(client_id or "").strip()
        extracted_sec = str(client_secret or "").strip()
        extracted_proj = str(project_id or "").strip() or "personal-agentic-fleet-local"
        redirect_uris: List[str] = ["http://localhost"]

        if raw_json_or_dict:
            parsed = (
                json.loads(raw_json_or_dict)
                if isinstance(raw_json_or_dict, str)
                else raw_json_or_dict
            )
            if not isinstance(parsed, dict):
                raise ValueError("Google OAuth credentials must be a valid JSON object.")
            inner = parsed.get("installed") or parsed.get("web") or parsed
            if not isinstance(inner, dict):
                raise ValueError("Google OAuth JSON must contain an 'installed' or 'web' client object.")
            extracted_cid = str(inner.get("client_id") or extracted_cid).strip()
            extracted_sec = str(inner.get("client_secret") or extracted_sec).strip()
            extracted_proj = str(inner.get("project_id") or extracted_proj).strip() or "personal-agentic-fleet-local"
            raw_redirs = inner.get("redirect_uris")
            if isinstance(raw_redirs, list) and raw_redirs:
                redirect_uris = [str(u) for u in raw_redirs if str(u).strip()] or ["http://localhost"]

        if not extracted_cid or not extracted_sec:
            raise ValueError("Both Google OAuth 'client_id' and 'client_secret' are required.")

        combined_low = f"{extracted_cid} {extracted_sec} {extracted_proj}".lower()
        for marker in _PLACEHOLDER_MARKERS:
            if marker in combined_low:
                raise ValueError(
                    "Placeholder template OAuth values detected. Please create your own Google Cloud "
                    "Desktop OAuth 2.0 Client ID in https://console.cloud.google.com/apis/credentials."
                )

        if len(extracted_cid) < 12 or len(extracted_sec) < 10:
            raise ValueError("Invalid Google OAuth Client ID or Client Secret length.")

        return {
            "installed": {
                "client_id": extracted_cid,
                "project_id": extracted_proj,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
                "client_secret": extracted_sec,
                "redirect_uris": redirect_uris,
            }
        }

    @req("REQ-OAUTH-001", "REQ-OAUTH-003")
    def configure_user_oauth_client(
        self,
        raw_credentials_json: Optional[Any] = None,
        client_id: str = "",
        client_secret: str = "",
        project_id: str = "",
        reset_existing_tokens: bool = True,
    ) -> Dict[str, Any]:
        """Validates and encrypts the user's own Google OAuth client into their per-laptop DPAPI vault."""
        normalized = self.validate_and_normalize_client_config(
            raw_json_or_dict=raw_credentials_json,
            client_id=client_id,
            client_secret=client_secret,
            project_id=project_id,
        )
        self.vault_file.parent.mkdir(parents=True, exist_ok=True)
        write_encrypted_json_file(self.vault_file, normalized)

        # Clean up any legacy plaintext credentials files so no plaintext secret lingers
        for leg in self._find_legacy_plaintext_files():
            try:
                leg.unlink()
            except Exception:
                pass

        if reset_existing_tokens:
            for tok_name in ("gmail_token.json", "youtube_token.json"):
                tok_fp = self.data_dir / tok_name
                if tok_fp.is_file():
                    try:
                        tok_fp.unlink()
                    except Exception:
                        pass

        inst = normalized["installed"]
        return {
            "status": "configured",
            "configured": True,
            "per_laptop_isolated": True,
            "shared_developer_credentials_bundled": False,
            "encrypted_at_rest": is_json_file_encrypted_at_rest(self.vault_file),
            "project_id": inst["project_id"],
            "masked_client_id": mask_oauth_client_id(inst["client_id"]),
            "vault_rel_path": "fleet/data/user/google_oauth_client.json",
            "encryption": get_encryption_posture_summary(),
        }

    @req("REQ-OAUTH-001")
    def load_decrypted_client_config(self, allow_auto_migrate: Optional[bool] = None) -> Optional[Dict[str, Any]]:
        """Loads and decrypts the user's OAuth client config purely in memory (`None` if not yet configured)."""
        in_pytest = bool("pytest" in sys.modules or os.environ.get("PYTEST_CURRENT_TEST"))
        do_migrate = (not in_pytest) if allow_auto_migrate is None else bool(allow_auto_migrate)

        if not self.vault_file.is_file() and do_migrate:
            for leg in self._find_legacy_plaintext_files():
                try:
                    raw_txt = leg.read_text(encoding="utf-8").strip()
                    if not raw_txt:
                        continue
                    loaded = read_encrypted_json_file(leg, default=None)
                    if isinstance(loaded, dict):
                        norm = self.validate_and_normalize_client_config(raw_json_or_dict=loaded)
                        self.vault_file.parent.mkdir(parents=True, exist_ok=True)
                        write_encrypted_json_file(self.vault_file, norm)
                        try:
                            leg.unlink()
                        except Exception:
                            pass
                        return norm
                except Exception:
                    continue

        if self.vault_file.is_file():
            data = read_encrypted_json_file(self.vault_file, default=None)
            if isinstance(data, dict):
                if not is_json_file_encrypted_at_rest(self.vault_file):
                    write_encrypted_json_file(self.vault_file, data)
                if "installed" in data or "web" in data:
                    return data

        for leg in self._find_legacy_plaintext_files():
            data = read_encrypted_json_file(leg, default=None)
            if isinstance(data, dict) and ("installed" in data or "web" in data):
                return data
        return None

    @req("REQ-OAUTH-001", "REQ-OAUTH-003")
    def get_oauth_isolation_status(self, allow_auto_migrate: Optional[bool] = None) -> Dict[str, Any]:
        cfg = self.load_decrypted_client_config(allow_auto_migrate=allow_auto_migrate)
        inner = (cfg.get("installed") or cfg.get("web") or {}) if isinstance(cfg, dict) else {}
        cid = str(inner.get("client_id") or "")
        proj = str(inner.get("project_id") or "")
        enc = self.vault_file.is_file() and is_json_file_encrypted_at_rest(self.vault_file)

        return {
            "status": "ok",
            "configured": bool(cid and inner.get("client_secret")),
            "per_laptop_isolated": True,
            "shared_developer_credentials_bundled": False,
            "encrypted_at_rest": enc,
            "vault_rel_path": "fleet/data/user/google_oauth_client.json",
            "project_id": proj,
            "masked_client_id": mask_oauth_client_id(cid),
            "gmail_token_present": (self.data_dir / "gmail_token.json").is_file(),
            "youtube_token_present": (self.data_dir / "youtube_token.json").is_file(),
            "encryption": get_encryption_posture_summary(),
            "setup_steps": [
                "1. Open https://console.cloud.google.com/ and create your own personal project.",
                "2. Enable 'Gmail API' (and 'YouTube Data API v3' if using workout playlist sync).",
                "3. Under 'OAuth consent screen', add your email and switch Publishing Status to 'In production' (prevents 7-day token expiry).",
                "4. Under 'Credentials' -> '+ Create Credentials' -> 'OAuth client ID' -> choose 'Desktop app'.",
                "5. Paste the downloaded credentials.json (or Client ID + Client Secret) in AFCC -> Email Intelligence -> '🔑 BYO Google OAuth'.",
            ],
        }

    @req("REQ-OAUTH-003")
    def reset_local_oauth_vault(self, wipe_tokens: bool = True) -> Dict[str, Any]:
        """Removes local OAuth client credentials (and optionally local tokens) from this laptop."""
        removed: List[str] = []
        targets = [self.vault_file] + self._find_legacy_plaintext_files()
        if wipe_tokens:
            targets.extend([self.data_dir / "gmail_token.json", self.data_dir / "youtube_token.json"])
        for fp in targets:
            if fp.is_file():
                try:
                    fp.unlink()
                    removed.append(fp.name)
                except Exception:
                    pass
        return {
            "status": "reset",
            "configured": False,
            "per_laptop_isolated": True,
            "removed_files": removed,
        }
