# Lite-SDD Micro-Spec: `GH-CI-50150606259`

- **Trigger**: Discovered proactively by `SDDGitHubDevOpsGate` (`POST /api/sdd/github/sync`) on `macazaka/personal-agentic-fleet@4666393` (`23/25` checks green; `ubuntu-24.04` & `windows-2022` failed on `tests/test_remote_chat.py::test_telegram_bot_and_whatsapp_cloud_webhook_and_vault_masking`).
- **Root Cause**: `test_remote_chat.py` asserted `is_telethon_available() is True` and `wa.is_baileys_installed() is True`, which depend on user-opted-in packages inside git-ignored `fleet/data/user/` absent on clean GitHub Actions runners.
- **`REQ-GHCI-001`**:
  1. Extract GitHub check-run `/annotations` automatically in `SDDGitHubDevOpsGate` so exact pytest failure lines appear in AFCC SDD Cockpit.
  2. Guard optional user-vault bridge availability assertions in `test_remote_chat.py` (and native `.pyd` vs. `python_fallback` parity in SDD tests) so both local workstation runs and clean GitHub Actions Ubuntu/Windows runners pass 100% green.
