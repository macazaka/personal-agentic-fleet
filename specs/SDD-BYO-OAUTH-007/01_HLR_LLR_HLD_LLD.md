# Unified HLR → LLR → HLD → LLD Specification — `SDD-BYO-OAUTH-007`
## Per-Laptop Bring-Your-Own (BYO) Google OAuth 2.0 Isolation Vault & Self-Service Setup Wizard

### 1. High-Level Requirements (HLR)
- **Goal**: Guarantee that **zero developer/author Google OAuth settings, Client IDs, Client Secrets, or Refresh Tokens** are ever bundled or shared across installations, and empower every Personal Agentic Fleet user running PAF on their own laptop to configure, encrypt (Windows DPAPI + AES-256-GCM), and manage **their own Google Cloud OAuth 2.0 Desktop Client** directly from the AFCC browser UI or CLI.

### 2. Low-Level Requirements (LLR)
- **`REQ-OAUTH-001` (Zero Shared Credentials & Per-Laptop DPAPI-Encrypted OAuth Client Vault)**:
  - `GoogleOAuthClientVault` (`fleet/integrations/google_oauth_vault.py`) MUST store each user's Google OAuth client configuration inside `fleet/data/user/google_oauth_client.json` encrypted at rest with AES-256-GCM + Windows DPAPI (`write_encrypted_json_file`), bound strictly to that laptop's local OS user.
  - Legacy plaintext `fleet/data/credentials.json` or `*client_secret*.json` files MUST be automatically migrated into encrypted `fleet/data/user/google_oauth_client.json` and loaded in-memory via `InstalledAppFlow.from_client_config(...)` across both Gmail (`gmail_client.py`) and YouTube (`health_api.py`).
  - Placeholder/template values (`YOUR_CLIENT_ID`, `YOUR_CLIENT_SECRET`) MUST be rejected with actionable guidance.
- **`REQ-OAUTH-002` (Hardened Git, SAST & PII/Secret Scanners Against OAuth Leakage)**:
  - `security_scanner.py` and `PIICIPHIScanner` MUST block tracked `credentials.json` / `google_oauth_client.json` files (allowing `credentials.json.example`), `GOCSPX-*` secrets, and live numeric Google OAuth Client IDs (`<digits>-<hash>.apps.googleusercontent.com`) from ever entering Git, specs, or GitHub manifests.
- **`REQ-OAUTH-003` (Self-Service In-Browser BYO Google OAuth Setup API & UI)**:
  - Expose `GET /api/oauth/google/status`, `POST /api/oauth/google/configure` (accepting either full `credentials.json` JSON or `client_id` + `client_secret` + `project_id`), and `POST /api/oauth/google/reset`, wired to `#gmailByoOauthDrawer` in `fleet/agents/gmail/ui/panel.html` and `fleet/web/static/js/emails.js`, plus safe template `fleet/data/credentials.json.example`.
