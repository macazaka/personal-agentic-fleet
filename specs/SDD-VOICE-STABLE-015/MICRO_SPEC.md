# Lite-SDD Micro-Spec (`SDD-VOICE-STABLE-015`)

## Root Cause
During active speech (`110 ms` DSP cadence), `#voiceDspStatusBadge` expanded from `SNR 8dB • 65-3800Hz` (`19` chars) to `SNR 10dB • F0 183Hz • VTL 15.23cm` (`33` chars) inside a `flex-wrap: wrap` container, forcing `#voiceBiometricMatchBadge` (`Locked: 114Hz`) to wrap and unwrap onto a second row (`±24 px` vertical bounce at `9 Hz`), compounded by `#voiceVadLockProgressBar` toggling `display: none <-> block` (`±9 px`) and `#voiceBiometricMatchBadge` expanding to 70+ chars on verification.

## Requirement (`REQ-VSTB-001`)
- **`REQ-VSTB-001`**: Lock `#voiceCompactHudSummaryBar`, `#voiceLiveSpectrumCanvas` (`168x22px`, `flex: 0 0 168px`), `#voiceHudTelemetryPillsRow` (`flex-wrap: nowrap`, `min-height: 22px`, `max-height: 22px`, `tabular-nums`), constant-width monospace DSP telemetry (`SNR XXdB • F0 XXXHz • VTL XX.Xcm`), compact `#voiceBiometricMatchBadge` text (full detail in `title` tooltip), and `opacity`/`visibility`-toggled `#voiceVadLockProgressBar` (`0 px` vertical layout shift during live speech).
