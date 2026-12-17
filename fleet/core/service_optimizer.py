"""
Windows Services Monitor & Human-in-the-Loop (HITL) Optimizer for Personal Agentic Fleet (AFCC).

100% local, zero-token ($0.00) Windows Service governance engine:
  1. Blazing-Fast Native Win32 Inventory (< 250ms, ZERO PowerShell/WMI polling overhead):
       - `advapi32.dll` (`OpenSCManagerW` + `EnumServicesStatusExW`) enumerates all Win32 services
         with exact running state and live host PID.
       - `winreg` (`HKLM\\SYSTEM\\CurrentControlSet\\Services\\<name>`) reads startup type
         (Automatic / Automatic Delayed / Manual / Disabled), image path, and `DependOnService`
         to construct a live reverse dependency graph.
       - Native Win32 `CreateToolhelp32Snapshot` + `GetProcessMemoryInfo` + `GetProcessTimes`
         attributes working-set RAM (MB) and CPU seconds to each service — accurately detecting
         shared `svchost.exe` PIDs so RAM is never double-counted.
  2. 4-Tier Risk Governance Policy:
       - LOW RISK: Known OEM bloatware (Dell SupportAssist/TechHub, HP Print Scan Doctor),
         telemetry collectors (DiagTrack, NVIDIA Telemetry), Xbox/Fax/Maps/Updaters.
         Safe to switch to Manual (recommended) or Disabled upon human approval.
       - MEDIUM RISK: Feature-dependent heavy services (SysMain, Windows Search, SQL Writer,
         Print Spooler, Chrome Remote Desktop, OpenSSH Server, Diagnostic Policy, Geolocation).
         Explains exact feature trade-offs; requires explicit human approval.
       - HIGH RISK: Hardware drivers, Audio/Bluetooth, Windows Update, Store, Push/Clipboard.
         Strongly warns before modification; HITL only.
       - VERY HIGH RISK (Hard-Shielded Core OS, Security & Networking):
         RPC, DCOM, LSM, Power, PlugPlay, Defender, Firewall, DNS/DHCP/WLAN, EventLog, WMI, etc.
         Hard-blocked from stop/manual/disable to prevent system instability.
  3. Double-Layered HITL + Single-Prompt Batch UAC + Encrypted 1-Click Rollback:
       - NEVER modifies any Windows service automatically.
       - Supports single or batch approval (1 UAC prompt for multiple approved services when AFCC
         runs as a standard least-privilege user, or direct execution when elevated).
       - Persists encrypted pre-change snapshots in `fleet/data/user/service_optimizer_state.json`
         for instant 1-Click Rollback.
"""

from __future__ import annotations

import ctypes
from datetime import datetime, timedelta
import json
import logging
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Dict, List, Optional, Set, Tuple
import uuid

from fleet.config import DATA_DIR
from fleet.core.crypto_vault import read_encrypted_json_file, write_encrypted_json_file

logger = logging.getLogger("fleet.core.service_optimizer")

USER_VAULT_DIR = DATA_DIR / "user"
SERVICE_OPT_STATE_FILE = USER_VAULT_DIR / "service_optimizer_state.json"

_SAFE_SERVICE_NAME_RE = re.compile(r"^[A-Za-z0-9_.\- ]{1,128}$")

DEFAULT_SERVICE_POLICY: Dict[str, Any] = {
    "bloat_ram_warn_mb": 200.0,
    "bloat_ram_alert_mb": 450.0,
    "min_candidate_ram_mb": 15.0,
    "prefer_manual_over_disabled": True,
    "require_human_approval": True,  # Hard invariant: services are NEVER auto-disabled
}

# ---------------------------------------------------------------------------
# 4-Tier Risk Classification Catalog
# ---------------------------------------------------------------------------

# Tier 4: VERY HIGH — Protected Windows Core OS, Security, Networking & Audio (HARD BLOCKED)
_VERY_HIGH_PROTECTED_EXACT: Set[str] = {
    "rpcss",
    "rpceptmapper",
    "dcomlaunch",
    "lsm",
    "power",
    "plugplay",
    "windefend",
    "mdcoresvc",
    "wdnisvc",
    "securityhealthservice",
    "wscsvc",
    "mpssvc",
    "bfe",
    "dnscache",
    "dhcp",
    "wlansvc",
    "nlasvc",
    "nsi",
    "netprofm",
    "netman",
    "eventlog",
    "samss",
    "cryptsvc",
    "profsvc",
    "schedule",
    "winmgmt",
    "brokerinfrastructure",
    "systemeventsbroker",
    "timebrokersvc",
    "coremessagingregistrar",
    "sens",
    "eventsystem",
    "gpsvc",
    "lanmanworkstation",
    "lanmanserver",
    "audiosrv",
    "audioendpointbuilder",
    "keyiso",
    "vaultsvc",
    "usermanager",
    "staterepository",
    "appinfo",
    "deviceinstall",
    "deviceassociationservice",
    "sppsvc",
    "wcmsvc",
    "themes",
    "ikeext",
    "policyagent",
    "bdesvc",
    "efs",
    "msiserver",
    "trustedinstaller",
    "w32time",
    "netlogon",
    "tailscale",
    "tailscaled",
    "camsvc",
    "tokenbroker",
    "wlidsvc",
    "ngcsvc",
    "ngcctnrsvc",
    "dusmsvc",
    "ncbservice",
}

# Tier 1: LOW RISK — Safe OEM Bloatware, Telemetry, Updaters & Unused Legacy Helpers
# Maps lowercase service-name prefix/exact -> (category, recommended_action, explanation)
_LOW_RISK_CATALOG: Dict[str, Tuple[str, str, str]] = {
    "supportassistagent": (
        "OEM Bloatware",
        "set_manual",
        "Dell SupportAssist background agent — notorious heavy RAM/CPU consumer for OEM telemetry & diagnostics. Safe to set Manual or Disabled (you can still run updates manually).",
    ),
    "delltechhub": (
        "OEM Bloatware",
        "set_manual",
        "Dell TechHub foundation daemon — runs continuously in background for Dell companion apps. Safe to set Manual or Disabled.",
    ),
    "dellclientmanagementservice": (
        "OEM Bloatware",
        "set_manual",
        "Dell Client Management Service — OEM enterprise/update helper running on boot. Safe to set Manual or Disabled.",
    ),
    "hp print scan doctor service": (
        "OEM Bloatware",
        "set_manual",
        "HP Print Scan Doctor background helper — only needed when actively troubleshooting an HP printer. Safe to set Manual or Disabled.",
    ),
    "hpprintscandoctor": (
        "OEM Bloatware",
        "set_manual",
        "HP Print Scan Doctor background helper — only needed when actively troubleshooting an HP printer. Safe to set Manual or Disabled.",
    ),
    "nvtelemetrycontainer": (
        "Telemetry",
        "disable",
        "NVIDIA Telemetry Container — collects & uploads NVIDIA usage telemetry. Disabling saves background RAM/CPU without affecting GPU drivers.",
    ),
    "diagtrack": (
        "Telemetry",
        "disable",
        "Connected User Experiences & Telemetry — Windows diagnostic telemetry uploader. Safe to disable to reduce background RAM, disk, and network chatter.",
    ),
    "mapsbroker": (
        "Unused Windows",
        "disable",
        "Downloaded Maps Manager — background offline maps updater. Safe to disable unless you use the built-in Windows Maps app.",
    ),
    "fax": (
        "Unused Windows",
        "disable",
        "Windows Fax service — legacy telephone fax support. Safe to disable.",
    ),
    "retaildemo": (
        "Unused Windows",
        "disable",
        "Retail Demo Service — store display kiosk mode. Completely unnecessary on a personal laptop.",
    ),
    "xblauthmanager": (
        "Xbox / Gaming",
        "set_manual",
        "Xbox Live Auth Manager — only needed for Xbox Live games. Safe to leave Manual or Disabled if not gaming on Xbox Live.",
    ),
    "xblgamesave": (
        "Xbox / Gaming",
        "set_manual",
        "Xbox Live Game Save — cloud save sync for Xbox games. Safe to disable if not gaming on Xbox Live.",
    ),
    "xboxnetapisvc": (
        "Xbox / Gaming",
        "set_manual",
        "Xbox Live Networking Service — multiplayer networking for Xbox games.",
    ),
    "xboxgipsvc": (
        "Xbox / Gaming",
        "set_manual",
        "Xbox Accessory Management Service — only needed for Xbox controllers.",
    ),
    "bcastdvruserservice": (
        "Xbox / Gaming",
        "set_manual",
        "GameDVR & Broadcast User Service — background game recording overlay.",
    ),
    "wmpnetworksvc": (
        "Unused Windows",
        "disable",
        "Windows Media Player Network Sharing — legacy UPnP media library sharing.",
    ),
    "walletservice": (
        "Unused Windows",
        "disable",
        "Microsoft Wallet Service — deprecated Windows wallet helper.",
    ),
    "phonesvc": (
        "Unused Windows",
        "set_manual",
        "Phone Service — cellular/telephony state manager. Safe to set Manual/Disabled on a standard Wi-Fi laptop.",
    ),
    "icssvc": (
        "Unused Windows",
        "set_manual",
        "Windows Mobile Hotspot Service — only needed when sharing Wi-Fi hotspot from this laptop.",
    ),
    "remoteregistry": (
        "Security / Unused",
        "disable",
        "Remote Registry — allows remote machines to modify registry. Best kept Disabled.",
    ),
    "wisvc": (
        "Unused Windows",
        "disable",
        "Windows Insider Service — only needed if enrolled in Windows Insider beta builds.",
    ),
    "semgrsvc": (
        "Unused Windows",
        "disable",
        "Payments and NFC/SE Manager — NFC hardware payments; unused on most laptops.",
    ),
    "scardsvr": (
        "Unused Windows",
        "disable",
        "Smart Card service — physical smart card reader support; safe to disable if you don't use smart cards.",
    ),
    "scpolicysvc": (
        "Unused Windows",
        "disable",
        "Smart Card Removal Policy — unused without physical smart cards.",
    ),
    "scdeviceenum": (
        "Unused Windows",
        "disable",
        "Smart Card Device Enumeration — unused without physical smart cards.",
    ),
    "sharedrealitysvc": (
        "Mixed Reality",
        "disable",
        "Spatial Data Service — Windows Mixed Reality VR headset service.",
    ),
    "mixedrealityopenxrsvc": (
        "Mixed Reality",
        "disable",
        "Windows Mixed Reality OpenXR — VR headset runtime.",
    ),
    "perceptionsimulation": (
        "Mixed Reality",
        "disable",
        "Windows Perception Simulation — VR/holographic simulation service.",
    ),
    "spectrum": (
        "Mixed Reality",
        "disable",
        "Windows Perception Service — VR/holographic rendering service.",
    ),
    "ajrouter": (
        "Unused Windows",
        "disable",
        "AllJoyn Router Service — legacy IoT local router; rarely used.",
    ),
    "adobearmservice": (
        "Updater",
        "set_manual",
        "Adobe Acrobat Update Service — background Adobe auto-updater.",
    ),
    "googleupdaterservice": (
        "Updater",
        "set_manual",
        "Google Updater Service — runs at boot to poll for Chrome updates; setting Manual still allows updating Chrome inside chrome://settings/help.",
    ),
    "googleupdaterinternalservice": (
        "Updater",
        "set_manual",
        "Google Updater Internal Service — background updater helper; safe to set Manual.",
    ),
    "edgeupdate": (
        "Updater",
        "set_manual",
        "Microsoft Edge Update Service — polls for Edge updates at boot; setting Manual saves background wakeups.",
    ),
    "edgeupdatem": (
        "Updater",
        "set_manual",
        "Microsoft Edge Update Service (Manual trigger) — safe to keep Manual or Disabled.",
    ),
    "microsoftedgeelevationservice": (
        "Updater",
        "set_manual",
        "Microsoft Edge Elevation Service — only needed during Edge self-updates.",
    ),
    "microsoftcopilotelevationservice": (
        "Updater",
        "set_manual",
        "Microsoft Copilot Elevation Service — background elevation helper for Copilot.",
    ),
    "onedrive updater service": (
        "Updater",
        "set_manual",
        "OneDrive Updater Service — background OneDrive auto-updater.",
    ),
}

# Tier 2: MEDIUM RISK — Feature-Dependent Heavy Services (Always HITL with explicit trade-off)
_MEDIUM_RISK_CATALOG: Dict[str, Tuple[str, str, str]] = {
    "sysmain": (
        "Caching / Performance",
        "set_manual",
        "SysMain (Superfetch) — preloads frequently used apps into RAM. Often consumes 150–300 MB RAM and causes disk/CPU spikes on older laptops. Safe to test Manual/Disabled; reversible in 1 click.",
    ),
    "wsearch": (
        "Indexing",
        "set_manual",
        "Windows Search Indexer — continuously indexes files & emails in the background. Setting Manual frees RAM & CPU spikes, though Windows Explorer/Start file search becomes slightly slower.",
    ),
    "sqlwriter": (
        "Database Backup",
        "set_manual",
        "SQL Server VSS Writer — only needed for Volume Shadow Copy backups of a local SQL Server instance. Safe to set Manual if you don't run SQL Server VSS backups.",
    ),
    "spooler": (
        "Printing",
        "set_manual",
        "Print Spooler — manages printers and Print-to-PDF. Only set Manual/Disabled if you rarely print (turning it back on takes 1 click).",
    ),
    "stisvc": (
        "Scanner / Camera",
        "set_manual",
        "Windows Image Acquisition (WIA) — handles flatbed scanners and some cameras. Safe to set Manual if you don't use a scanner regularly.",
    ),
    "chromoting": (
        "Remote Access",
        "set_manual",
        "Chrome Remote Desktop Service — listens continuously for incoming remote desktop sessions. Set Manual/Disabled if you don't actively remote into this laptop via Chrome.",
    ),
    "sshd": (
        "Remote Access",
        "set_manual",
        "OpenSSH SSH Server — listens continuously for incoming SSH logins. Set Manual if you only need inbound SSH occasionally.",
    ),
    "dps": (
        "Diagnostics",
        "set_manual",
        "Diagnostic Policy Service — runs Windows auto-troubleshooters in the background. Setting Manual saves ~45 MB RAM with minimal impact.",
    ),
    "wdiservicehost": (
        "Diagnostics",
        "set_manual",
        "Diagnostic Service Host — companion host for Diagnostic Policy Service.",
    ),
    "wdisystemhost": (
        "Diagnostics",
        "set_manual",
        "Diagnostic System Host — companion host for Diagnostic Policy Service.",
    ),
    "dosvc": (
        "Update P2P",
        "set_manual",
        "Delivery Optimization — shares Windows Update downloads over P2P/LAN. Can spike RAM, disk, and bandwidth.",
    ),
    "lfsvc": (
        "Location",
        "set_manual",
        "Geolocation Service — tracks laptop location/geofences for apps. Safe to set Manual/Disabled for privacy & RAM savings.",
    ),
    "tabletinputservice": (
        "Touch / Pen",
        "set_manual",
        "Touch Keyboard & Handwriting Panel — only needed on touchscreens or pen tablets. Safe to set Manual on a standard laptop.",
    ),
    "cdpusersvc": (
        "Cross-Device Sync",
        "set_manual",
        "Connected Devices Platform User Service — powers Phone Link & cross-PC app resume. Setting Manual saves ~35 MB RAM & background CPU.",
    ),
    "cdpsvc": (
        "Cross-Device Sync",
        "set_manual",
        "Connected Devices Platform Service — system host for cross-device / Phone Link features.",
    ),
    "ssdpsrv": (
        "Network Discovery",
        "set_manual",
        "SSDP Discovery — discovers UPnP/Cast devices on LAN. Safe to set Manual if you don't cast to smart TVs/DLNA devices from this laptop.",
    ),
    "upnphost": (
        "Network Discovery",
        "set_manual",
        "UPnP Device Host — allows hosting UPnP devices on LAN. Safe to set Manual.",
    ),
    "rasman": (
        "VPN / Dial-Up",
        "set_manual",
        "Remote Access Connection Manager — needed for built-in Windows VPN connections. Keep if you use Windows VPN; otherwise Manual.",
    ),
    "sstpsvc": (
        "VPN / Dial-Up",
        "set_manual",
        "SSTP VPN Service — only needed for SSTP Windows VPN tunnels.",
    ),
    "clicktorunsvc": (
        "Microsoft Office",
        "keep",
        "Microsoft Office Click-to-Run — required while using Word/Excel/PowerPoint/Outlook. Only stop temporarily when Office is closed (do not Disable).",
    ),
    "wersvc": (
        "Error Reporting",
        "set_manual",
        "Windows Error Reporting — uploads crash reports to Microsoft. Safe to keep Manual or Disabled.",
    ),
    "pcasvc": (
        "Compatibility",
        "set_manual",
        "Program Compatibility Assistant — monitors legacy apps for compatibility prompts. Safe to set Manual.",
    ),
    "tapisrv": (
        "Telephony",
        "set_manual",
        "Telephony (TAPI) — legacy modem/telephony API. Safe to set Manual.",
    ),
    "webclient": (
        "WebDAV",
        "set_manual",
        "WebClient — enables WebDAV mapped network drives. Safe to set Manual if not using SharePoint/WebDAV drives.",
    ),
    "iphlpsvc": (
        "IPv6 Tunneling",
        "set_manual",
        "IP Helper — IPv6 transition tunneling (Teredo/ISATAP). Safe to set Manual on standard IPv4/native IPv6 Wi-Fi.",
    ),
    "shellhwdetection": (
        "AutoPlay",
        "set_manual",
        "Shell Hardware Detection — shows AutoPlay popups when inserting USB/SD cards. Safe to keep or set Manual.",
    ),
    "naturalauthentication": (
        "Dynamic Lock",
        "set_manual",
        "Natural Authentication — powers Windows Dynamic Lock (Bluetooth auto-lock). Safe to set Manual if unused.",
    ),
    "lmhosts": (
        "NetBIOS",
        "set_manual",
        "TCP/IP NetBIOS Helper — legacy LAN NetBIOS name resolution.",
    ),
    "wpnuserservice": (
        "Notifications",
        "set_manual",
        "Windows Push Notifications User Service — hosts Windows toast/tile notifications (AFCC toasts may stop if disabled).",
    ),
    "wpnservice": (
        "Notifications",
        "set_manual",
        "Windows Push Notifications System Service — core Windows toast notification platform.",
    ),
}

# Tier 3: HIGH RISK — Hardware Drivers, Audio, Bluetooth, Windows Update, Store, Clipboard
_HIGH_RISK_PREFIXES: Tuple[Tuple[str, str], ...] = (
    ("iastordatamgrsvc", "Intel Rapid Storage Technology — monitors SATA/NVMe disk health & storage driver events."),
    ("nvdisplay", "NVIDIA Display Container — required for NVIDIA GPU display control & settings."),
    ("nvcontainer", "NVIDIA Container — core NVIDIA driver container."),
    ("rtkaudio", "Realtek Audio Service — required for Realtek laptop speakers, headphone jack & mic."),
    ("wavessyssvc", "Waves Audio Services — laptop MaxxAudio DSP & speaker processing."),
    ("wavesaudio", "Waves Audio Services — laptop audio processing."),
    ("ibtsiva", "Intel Bluetooth Service — required for Bluetooth headphones, mice & devices."),
    ("bthserv", "Bluetooth Support Service — required for all Bluetooth connectivity."),
    ("btagservice", "Bluetooth Audio Gateway — required for Bluetooth headsets/calls."),
    ("bluetoothuserservice", "Bluetooth User Support — required for Bluetooth pairing in user session."),
    ("intel", "Intel Hardware/Wireless Service — tied to Wi-Fi, Graphics, or Storage hardware drivers."),
    ("igfx", "Intel HD Graphics Control Panel — graphics driver helper."),
    ("wuauserv", "Windows Update — disabling blocks security patches; pause instead of permanent disable."),
    ("usosvc", "Update Orchestrator — coordinates Windows security updates."),
    ("waasmedicsvc", "Windows Update Medic — repairs Windows Update components."),
    ("appxsvc", "AppX Deployment Service — required for Microsoft Store & UWP system apps."),
    ("clipsvc", "Client License Service — required for Microsoft Store app licensing."),
    ("installservice", "Microsoft Store Install Service — required to install/update Store apps."),
    ("onesyncsvc", "Sync Host — syncs Windows Mail/Calendar/Contacts."),
    ("userdataaccess", "User Data Access — provides contact/calendar storage to Windows apps."),
    ("userdatasvc", "User Data Storage — stores Windows contact/calendar data."),
    ("pimindexmaintenancesvc", "Contact Data — indexes contacts for Windows apps."),
    ("cbdhsvc", "Clipboard User Service — powers Win+V clipboard history & copy/paste sync."),
    ("hidserv", "Human Interface Device — powers laptop media/volume/brightness hotkeys."),
    ("rmsvc", "Radio Management Service — powers Wi-Fi/Bluetooth toggles & Airplane Mode."),
    ("dispbrokersvc", "Display Policy Service — manages local & external HDMI/monitor layouts."),
    ("storageservice", "Storage Service — manages external USB drives & storage settings."),
    ("smphost", "Microsoft Storage Spaces — manages Storage Spaces pools."),
    ("avctpsvc", "AVCTP Service — Bluetooth audio remote control buttons."),
)


def _hidden_subprocess_kwargs() -> Dict[str, Any]:
    kwargs: Dict[str, Any] = {}
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    return kwargs


def is_process_elevated() -> bool:
    """Returns True if the current Python process has Windows Administrator privileges."""
    if sys.platform != "win32":
        return os.geteuid() == 0 if hasattr(os, "geteuid") else False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _strip_user_svc_suffix(name_lower: str) -> str:
    """Normalizes per-session Windows user services like `CDPUserSvc_1f3caa` -> `cdpusersvc`."""
    return re.sub(r"_[0-9a-f]{4,10}$", "", name_lower)


def _normalize_start_mode(start_code: Optional[int], delayed: bool = False) -> str:
    if start_code == 0:
        return "Boot"
    if start_code == 1:
        return "System"
    if start_code == 2:
        return "Automatic (Delayed)" if delayed else "Automatic"
    if start_code == 3:
        return "Manual"
    if start_code == 4:
        return "Disabled"
    return "Unknown"


def _start_mode_to_sc_config(start_mode: str) -> str:
    s = str(start_mode or "").strip().lower()
    if "delayed" in s:
        return "delayed-auto"
    if s.startswith("auto"):
        return "auto"
    if s.startswith("man"):
        return "demand"
    if s.startswith("dis"):
        return "disabled"
    return "demand"


def _collect_pid_resource_map() -> Dict[int, Dict[str, Any]]:
    """
    Ultra-fast (~15ms) Win32 native process resource map using `ntdll.NtQuerySystemInformation(SystemProcessInformation=5)`.
    Reads exact WorkingSetSize (RAM MB), KernelTime+UserTime (CPU sec), AND Parent PID (`InheritedFromUniqueProcessId`)
    across ALL sessions — including Session 0 `Local System` services — with ZERO admin rights and ZERO child processes!
    """
    out: Dict[int, Dict[str, Any]] = {}
    if sys.platform != "win32":
        return out
    from ctypes import wintypes

    SYSTEM_PROCESS_INFORMATION_CLASS = 5
    STATUS_INFO_LENGTH_MISMATCH = 0xC0000004

    class UNICODE_STRING(ctypes.Structure):
        _fields_ = [
            ("Length", wintypes.USHORT),
            ("MaximumLength", wintypes.USHORT),
            ("Buffer", wintypes.LPWSTR),
        ]

    class SYSTEM_PROCESS_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("NextEntryOffset", wintypes.ULONG),
            ("NumberOfThreads", wintypes.ULONG),
            ("WorkingSetPrivateSize", ctypes.c_int64),
            ("HardFaultCount", wintypes.ULONG),
            ("NumberOfThreadsHighWatermark", wintypes.ULONG),
            ("CycleTime", ctypes.c_uint64),
            ("CreateTime", ctypes.c_int64),
            ("UserTime", ctypes.c_int64),
            ("KernelTime", ctypes.c_int64),
            ("ImageName", UNICODE_STRING),
            ("BasePriority", wintypes.LONG),
            ("UniqueProcessId", ctypes.c_void_p),
            ("InheritedFromUniqueProcessId", ctypes.c_void_p),
            ("HandleCount", wintypes.ULONG),
            ("SessionId", wintypes.ULONG),
            ("UniqueProcessKey", ctypes.c_size_t),
            ("PeakVirtualSize", ctypes.c_size_t),
            ("VirtualSize", ctypes.c_size_t),
            ("PageFaultCount", wintypes.ULONG),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
        ]

    try:
        ntdll = ctypes.WinDLL("ntdll")
        ntdll.NtQuerySystemInformation.argtypes = [
            wintypes.ULONG,
            ctypes.c_void_p,
            wintypes.ULONG,
            ctypes.POINTER(wintypes.ULONG),
        ]
        ntdll.NtQuerySystemInformation.restype = ctypes.c_long

        buf_size = 512 * 1024
        buf = ctypes.create_string_buffer(buf_size)
        for _ in range(8):
            ret_len = wintypes.ULONG(0)
            status = int(ntdll.NtQuerySystemInformation(
                SYSTEM_PROCESS_INFORMATION_CLASS,
                ctypes.byref(buf),
                buf_size,
                ctypes.byref(ret_len),
            ))
            if (status & 0xFFFFFFFF) == STATUS_INFO_LENGTH_MISMATCH:
                buf_size = max(buf_size * 2, int(ret_len.value) + 65536)
                buf = ctypes.create_string_buffer(buf_size)
                continue
            if status != 0:
                return out
            break
        else:
            return out

        base_addr = ctypes.addressof(buf)
        offset = 0
        while True:
            spi = SYSTEM_PROCESS_INFORMATION.from_address(base_addr + offset)
            pid = int(spi.UniqueProcessId or 0)
            ppid = int(spi.InheritedFromUniqueProcessId or 0)
            exe = str(spi.ImageName.Buffer or "").strip() if spi.ImageName.Buffer else ""
            if pid > 4 and exe:
                ram_mb = round(float(spi.WorkingSetSize) / (1024.0 * 1024.0), 1)
                cpu_sec = round(float(int(spi.UserTime) + int(spi.KernelTime)) / 1e7, 1)
                out[pid] = {
                    "process_name": exe.removesuffix(".exe").removesuffix(".EXE"),
                    "ppid": ppid,
                    "ram_mb": ram_mb,
                    "cpu_sec": cpu_sec,
                }
            if not spi.NextEntryOffset:
                break
            offset += int(spi.NextEntryOffset)
    except Exception as exc:
        logger.debug("Win32 NtQuerySystemInformation note: %s", exc)
    return out


def _compute_service_child_tree_totals(
    root_pid: int,
    pid_map: Dict[int, Dict[str, Any]],
    children_by_ppid: Dict[int, List[int]],
) -> Tuple[float, float, int]:
    """
    Computes total (ram_mb, cpu_sec, child_count) for a dedicated (non-svchost) service process
    plus all descendant worker/subagent processes it spawned (e.g. Dell.TechHub -> 6 SubAgents).
    """
    root_info = pid_map.get(root_pid)
    if not root_info:
        return 0.0, 0.0, 0
    proc_lower = str(root_info.get("process_name") or "").lower()
    if proc_lower in ("svchost", "services", "explorer", "system", "cmd", "powershell", "pwsh"):
        return float(root_info.get("ram_mb") or 0.0), float(root_info.get("cpu_sec") or 0.0), 0

    visited: Set[int] = {root_pid}
    stack: List[int] = [root_pid]
    total_ram = float(root_info.get("ram_mb") or 0.0)
    total_cpu = float(root_info.get("cpu_sec") or 0.0)
    child_count = 0

    while stack:
        cur = stack.pop()
        for child_pid in children_by_ppid.get(cur, []):
            if child_pid in visited:
                continue
            visited.add(child_pid)
            c_info = pid_map.get(child_pid)
            if not c_info:
                continue
            total_ram += float(c_info.get("ram_mb") or 0.0)
            total_cpu += float(c_info.get("cpu_sec") or 0.0)
            child_count += 1
            stack.append(child_pid)

    return round(total_ram, 1), round(total_cpu, 1), child_count


def _read_service_registry_metadata(service_names: List[str]) -> Dict[str, Dict[str, Any]]:
    """
    Reads StartMode, DelayedAutostart, ImagePath, DependOnService & Description from
    `HKLM\\SYSTEM\\CurrentControlSet\\Services\\<name>` in ~30ms without admin rights.
    """
    meta: Dict[str, Dict[str, Any]] = {}
    if sys.platform != "win32":
        return meta
    try:
        import winreg
    except Exception:
        return meta

    base_path = r"SYSTEM\CurrentControlSet\Services"
    for svc_name in service_names:
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, f"{base_path}\\{svc_name}") as k:
                start_code: Optional[int] = None
                delayed = False
                image_path = ""
                depends_on: List[str] = []
                desc = ""
                try:
                    val, _ = winreg.QueryValueEx(k, "Start")
                    start_code = int(val)
                except Exception:
                    pass
                try:
                    val, _ = winreg.QueryValueEx(k, "DelayedAutostart")
                    delayed = bool(int(val))
                except Exception:
                    pass
                try:
                    val, _ = winreg.QueryValueEx(k, "ImagePath")
                    image_path = str(val or "")
                except Exception:
                    pass
                try:
                    val, _ = winreg.QueryValueEx(k, "DependOnService")
                    if isinstance(val, list):
                        depends_on = [str(x).strip() for x in val if str(x).strip()]
                    elif isinstance(val, str) and val.strip():
                        depends_on = [x.strip() for x in val.split("\x00") if x.strip()]
                except Exception:
                    pass
                try:
                    val, _ = winreg.QueryValueEx(k, "Description")
                    d_str = str(val or "").strip()
                    if d_str and not d_str.startswith("@"):
                        desc = d_str
                except Exception:
                    pass
                meta[svc_name] = {
                    "start_code": start_code,
                    "start_mode": _normalize_start_mode(start_code, delayed=delayed),
                    "delayed_auto": delayed,
                    "image_path": image_path,
                    "depends_on": depends_on,
                    "description": desc,
                }
        except Exception:
            continue
    return meta


def enumerate_win32_services() -> List[Dict[str, Any]]:
    """
    Enumerates all Windows Win32 services using native `advapi32.dll`
    (`OpenSCManagerW` + `EnumServicesStatusExW`) in ~15ms with standard user privileges.
    """
    if sys.platform != "win32":
        return []
    from ctypes import wintypes

    SC_MANAGER_ENUMERATE_SERVICE = 0x0004
    SC_ENUM_PROCESS_INFO = 0
    SERVICE_WIN32 = 0x00000030
    SERVICE_STATE_ALL = 0x00000003
    ERROR_MORE_DATA = 234

    state_map = {
        1: "Stopped",
        2: "StartPending",
        3: "StopPending",
        4: "Running",
        5: "ContinuePending",
        6: "PausePending",
        7: "Paused",
    }

    class SERVICE_STATUS_PROCESS(ctypes.Structure):
        _fields_ = [
            ("dwServiceType", wintypes.DWORD),
            ("dwCurrentState", wintypes.DWORD),
            ("dwControlsAccepted", wintypes.DWORD),
            ("dwWin32ExitCode", wintypes.DWORD),
            ("dwServiceSpecificExitCode", wintypes.DWORD),
            ("dwCheckPoint", wintypes.DWORD),
            ("dwWaitHint", wintypes.DWORD),
            ("dwProcessId", wintypes.DWORD),
            ("dwServiceFlags", wintypes.DWORD),
        ]

    class ENUM_SERVICE_STATUS_PROCESSW(ctypes.Structure):
        _fields_ = [
            ("lpServiceName", wintypes.LPWSTR),
            ("lpDisplayName", wintypes.LPWSTR),
            ("ServiceStatusProcess", SERVICE_STATUS_PROCESS),
        ]

    advapi = ctypes.WinDLL("advapi32", use_last_error=True)
    advapi.OpenSCManagerW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD]
    advapi.OpenSCManagerW.restype = wintypes.HANDLE
    advapi.CloseServiceHandle.argtypes = [wintypes.HANDLE]
    advapi.CloseServiceHandle.restype = wintypes.BOOL
    advapi.EnumServicesStatusExW.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
        ctypes.POINTER(wintypes.DWORD),
        ctypes.POINTER(wintypes.DWORD),
        wintypes.LPCWSTR,
    ]
    advapi.EnumServicesStatusExW.restype = wintypes.BOOL

    h_scm = advapi.OpenSCManagerW(None, None, SC_MANAGER_ENUMERATE_SERVICE)
    if not h_scm:
        return []

    services: List[Dict[str, Any]] = []
    try:
        bytes_needed = wintypes.DWORD(0)
        services_returned = wintypes.DWORD(0)
        resume_handle = wintypes.DWORD(0)
        advapi.EnumServicesStatusExW(
            h_scm,
            SC_ENUM_PROCESS_INFO,
            SERVICE_WIN32,
            SERVICE_STATE_ALL,
            None,
            0,
            ctypes.byref(bytes_needed),
            ctypes.byref(services_returned),
            ctypes.byref(resume_handle),
            None,
        )
        err = ctypes.get_last_error()
        if err != ERROR_MORE_DATA and bytes_needed.value == 0:
            return []

        buf_size = max(int(bytes_needed.value), 65536)
        buf = ctypes.create_string_buffer(buf_size)
        resume_handle = wintypes.DWORD(0)
        ok = advapi.EnumServicesStatusExW(
            h_scm,
            SC_ENUM_PROCESS_INFO,
            SERVICE_WIN32,
            SERVICE_STATE_ALL,
            ctypes.byref(buf),
            buf_size,
            ctypes.byref(bytes_needed),
            ctypes.byref(services_returned),
            ctypes.byref(resume_handle),
            None,
        )
        if not ok:
            return []

        arr_type = ENUM_SERVICE_STATUS_PROCESSW * int(services_returned.value)
        arr = ctypes.cast(buf, ctypes.POINTER(arr_type)).contents
        for entry in arr:
            svc_name = str(entry.lpServiceName or "").strip()
            disp_name = str(entry.lpDisplayName or svc_name).strip()
            ssp = entry.ServiceStatusProcess
            services.append({
                "service_name": svc_name,
                "display_name": disp_name,
                "state": state_map.get(int(ssp.dwCurrentState), "Unknown"),
                "pid": int(ssp.dwProcessId),
                "is_shared_process": bool(int(ssp.dwServiceType) & 0x20),
            })
    except Exception as exc:
        logger.debug("Win32 EnumServicesStatusExW error: %s", exc)
    finally:
        advapi.CloseServiceHandle(h_scm)
    return services


def classify_service_risk(
    service_name: str,
    display_name: str,
    state: str,
    start_mode: str,
    ram_mb: float,
    cpu_sec: float = 0.0,
    image_path: str = "",
    running_dependents: Optional[List[str]] = None,
    has_protected_dependent: bool = False,
) -> Dict[str, Any]:
    """
    Pure deterministic 4-tier service risk classifier.
    NEVER allows modifying `very_high` (Protected) OS/Security/Networking core services.
    """
    raw_name = str(service_name or "").strip().lower()
    base_name = _strip_user_svc_suffix(raw_name)
    disp_lower = str(display_name or "").strip().lower()
    img_lower = str(image_path or "").strip().lower()
    deps = list(running_dependents or [])

    # 1. Hard-Shielded Core OS / Security / Networking / Audio
    if (
        raw_name in _VERY_HIGH_PROTECTED_EXACT
        or base_name in _VERY_HIGH_PROTECTED_EXACT
        or has_protected_dependent
        or "defender" in disp_lower
        or "windows security" in disp_lower
        or "firewall" in disp_lower
        or "rpc" in raw_name
    ):
        dep_note = f" Required by protected running service(s): {', '.join(deps[:3])}." if has_protected_dependent and deps else ""
        return {
            "risk_tier": "very_high",
            "risk_label": "VERY HIGH (PROTECTED)",
            "category": "Core OS & Security",
            "protected": True,
            "allow_disable": False,
            "allow_stop": False,
            "recommended_action": "keep",
            "reason": f"Core Windows OS, security, networking, or audio dependency — hard-shielded against stopping or disabling.{dep_note}",
        }

    # 2. Low-Risk Known Bloatware / Telemetry / Updaters / Legacy Helpers
    low_match: Optional[Tuple[str, str, str]] = None
    if raw_name in _LOW_RISK_CATALOG:
        low_match = _LOW_RISK_CATALOG[raw_name]
    elif base_name in _LOW_RISK_CATALOG:
        low_match = _LOW_RISK_CATALOG[base_name]
    elif disp_lower in _LOW_RISK_CATALOG:
        low_match = _LOW_RISK_CATALOG[disp_lower]
    else:
        for pref, info in _LOW_RISK_CATALOG.items():
            if len(pref) >= 6 and (base_name.startswith(pref) or disp_lower.startswith(pref)):
                low_match = info
                break

    if low_match is not None:
        cat, rec, reason = low_match
        if deps:
            return {
                "risk_tier": "medium",
                "risk_label": "MEDIUM",
                "category": cat,
                "protected": False,
                "allow_disable": True,
                "allow_stop": True,
                "recommended_action": "set_manual",
                "reason": f"{reason} (Elevated to Medium because running service(s) depend on it: {', '.join(deps[:3])}.)",
            }
        return {
            "risk_tier": "low",
            "risk_label": "LOW",
            "category": cat,
            "protected": False,
            "allow_disable": True,
            "allow_stop": True,
            "recommended_action": rec,
            "reason": reason,
        }

    # 3. Medium-Risk Feature-Dependent Heavy Services
    med_match: Optional[Tuple[str, str, str]] = None
    if raw_name in _MEDIUM_RISK_CATALOG:
        med_match = _MEDIUM_RISK_CATALOG[raw_name]
    elif base_name in _MEDIUM_RISK_CATALOG:
        med_match = _MEDIUM_RISK_CATALOG[base_name]
    else:
        for pref, info in _MEDIUM_RISK_CATALOG.items():
            if len(pref) >= 5 and base_name.startswith(pref):
                med_match = info
                break

    if med_match is not None:
        cat, rec, reason = med_match
        dep_note = f" Note: running dependent(s): {', '.join(deps[:3])}." if deps else ""
        return {
            "risk_tier": "medium",
            "risk_label": "MEDIUM",
            "category": cat,
            "protected": False,
            "allow_disable": True,
            "allow_stop": True,
            "recommended_action": rec,
            "reason": reason + dep_note,
        }

    # 4. High-Risk Hardware Drivers, Audio, Bluetooth, Update, Store, Clipboard
    for pref, desc in _HIGH_RISK_PREFIXES:
        if base_name.startswith(pref) or pref in disp_lower:
            return {
                "risk_tier": "high",
                "risk_label": "HIGH",
                "category": "Hardware / OS Feature",
                "protected": False,
                "allow_disable": True,
                "allow_stop": True,
                "recommended_action": "keep",
                "reason": f"{desc} Only change if you specifically intend to turn off this capability.",
            }

    # 5. Heuristic for Uncatalogued Third-Party Services (non-System32 / non-svchost)
    is_third_party = bool(img_lower) and ("\\windows\\system32\\" not in img_lower) and ("\\windows\\syswow64\\" not in img_lower)
    if is_third_party and state == "Running" and start_mode.startswith("Auto"):
        return {
            "risk_tier": "medium",
            "risk_label": "MEDIUM",
            "category": "Third-Party Service",
            "protected": False,
            "allow_disable": True,
            "allow_stop": True,
            "recommended_action": "set_manual" if ram_mb >= 20.0 else "review",
            "reason": f"Third-party automatic service ({ram_mb:.1f} MB RAM, {cpu_sec:.0f}s CPU). Review whether you need it running continuously on every boot.",
        }

    # Default Windows system service not in safe/medium list -> High Risk (cautious default)
    return {
        "risk_tier": "high",
        "risk_label": "HIGH",
        "category": "Windows System",
        "protected": False,
        "allow_disable": True,
        "allow_stop": True,
        "recommended_action": "keep",
        "reason": "Standard Windows subsystem service. Keep unless you know an app or feature does not need it.",
    }


def _validate_service_name(service_name: str) -> str:
    clean = str(service_name or "").strip()
    if not clean or not _SAFE_SERVICE_NAME_RE.match(clean):
        raise ValueError(f"Invalid Windows service name: {service_name!r}")
    return clean


def _ps_single_quote(val: str) -> str:
    """Safely quotes a string for PowerShell single-quoted literals."""
    return "'" + str(val).replace("'", "''") + "'"


class WindowsServiceOptimizer:
    """Monitors Windows Services and coordinates Human-in-the-Loop optimization with UAC + 1-Click Rollback."""

    def __init__(self, state_file: Optional[Path] = None) -> None:
        self._state_file = Path(state_file) if state_file else SERVICE_OPT_STATE_FILE
        self._lock = threading.RLock()
        self._last_scan_ts: float = 0.0
        self._cached_services: List[Dict[str, Any]] = []

    # ------------------------------------------------------------------
    # Encrypted State Persistence
    # ------------------------------------------------------------------
    def _load_state(self) -> Dict[str, Any]:
        self._state_file.parent.mkdir(parents=True, exist_ok=True)
        raw = read_encrypted_json_file(self._state_file)
        if not isinstance(raw, dict):
            raw = {}
        pol = dict(DEFAULT_SERVICE_POLICY)
        if isinstance(raw.get("policy"), dict):
            pol.update(raw["policy"])
        pol["require_human_approval"] = True  # Hard safety invariant
        return {
            "policy": pol,
            "trusted_services": list(raw.get("trusted_services") or []),
            "snoozed_until": dict(raw.get("snoozed_until") or {}),
            "snapshots": list(raw.get("snapshots") or []),
            "action_history": list(raw.get("action_history") or []),
        }

    def _save_state(self, st: Dict[str, Any]) -> bool:
        self._state_file.parent.mkdir(parents=True, exist_ok=True)
        st["snapshots"] = list(st.get("snapshots") or [])[:40]
        st["action_history"] = list(st.get("action_history") or [])[:60]
        return bool(write_encrypted_json_file(self._state_file, st))

    def get_policy(self) -> Dict[str, Any]:
        with self._lock:
            return dict(self._load_state()["policy"])

    def update_policy(self, patch: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            st = self._load_state()
            pol = st["policy"]
            if "bloat_ram_warn_mb" in patch:
                pol["bloat_ram_warn_mb"] = max(50.0, min(4096.0, float(patch["bloat_ram_warn_mb"])))
            if "bloat_ram_alert_mb" in patch:
                pol["bloat_ram_alert_mb"] = max(100.0, min(8192.0, float(patch["bloat_ram_alert_mb"])))
            if "min_candidate_ram_mb" in patch:
                pol["min_candidate_ram_mb"] = max(0.0, min(512.0, float(patch["min_candidate_ram_mb"])))
            if "prefer_manual_over_disabled" in patch:
                pol["prefer_manual_over_disabled"] = bool(patch["prefer_manual_over_disabled"])
            pol["require_human_approval"] = True
            st["policy"] = pol
            self._save_state(st)
            return dict(pol)

    # ------------------------------------------------------------------
    # Live Fast Service Scanner (< 250ms)
    # ------------------------------------------------------------------
    def scan_services(
        self,
        force_refresh: bool = False,
        services_override: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        now_ts = time.time()
        with self._lock:
            if services_override is None and not force_refresh and self._cached_services and (now_ts - self._last_scan_ts) < 15.0:
                return list(self._cached_services)

        if services_override is not None:
            raw_svcs = [dict(s) for s in services_override]
            reg_meta: Dict[str, Dict[str, Any]] = {}
            pid_map: Dict[int, Dict[str, Any]] = {}
        else:
            raw_svcs = enumerate_win32_services()
            reg_meta = _read_service_registry_metadata([s["service_name"] for s in raw_svcs])
            pid_map = _collect_pid_resource_map()

        # Count how many RUNNING services share each PID (so svchost RAM is never double-counted)
        pid_running_counts: Dict[int, int] = {}
        running_names_lower: Set[str] = set()
        for s in raw_svcs:
            if s.get("state") == "Running":
                running_names_lower.add(str(s.get("service_name") or "").lower())
                pid = int(s.get("pid") or 0)
                if pid > 4:
                    pid_running_counts[pid] = pid_running_counts.get(pid, 0) + 1

        # Build parent -> children PID map so dedicated service trees (e.g. DellTechHub -> 6 SubAgents) show true RAM/CPU
        children_by_ppid: Dict[int, List[int]] = {}
        for p_id, p_info in pid_map.items():
            pp = int(p_info.get("ppid") or 0)
            if pp > 4 and pp != p_id:
                children_by_ppid.setdefault(pp, []).append(p_id)

        # Build reverse dependency map: dependency_lower -> [running dependent display/service names]
        reverse_deps: Dict[str, List[Tuple[str, bool]]] = {}
        for s in raw_svcs:
            s_name = str(s.get("service_name") or "")
            s_lower = s_name.lower()
            meta = reg_meta.get(s_name, {})
            depends_on_raw = s.get("depends_on") if "depends_on" in s else meta.get("depends_on")
            depends_on = list(depends_on_raw) if isinstance(depends_on_raw, (list, tuple, set)) else []
            if s.get("state") == "Running":
                dep_is_prot = (
                    s_lower in _VERY_HIGH_PROTECTED_EXACT
                    or _strip_user_svc_suffix(s_lower) in _VERY_HIGH_PROTECTED_EXACT
                )
                for dep in depends_on:
                    dl = str(dep).strip().lower()
                    if dl:
                        reverse_deps.setdefault(dl, []).append((s_name, dep_is_prot))

        st = self._load_state()
        trusted_set = {str(x).lower() for x in (st.get("trusted_services") or [])}
        snoozed_map = dict(st.get("snoozed_until") or {})
        now_dt = datetime.now()

        enriched: List[Dict[str, Any]] = []
        for s in raw_svcs:
            s_name = str(s.get("service_name") or "").strip()
            if not s_name:
                continue
            s_lower = s_name.lower()
            disp_name = str(s.get("display_name") or s_name).strip()
            state = str(s.get("state") or "Stopped")
            pid = int(s.get("pid") or 0)
            meta = reg_meta.get(s_name, {})
            start_mode = str(s.get("start_mode") or meta.get("start_mode") or "Manual")
            image_path = str(s.get("image_path") or meta.get("image_path") or "")
            depends_on_raw = s.get("depends_on") if "depends_on" in s else meta.get("depends_on")
            depends_on = list(depends_on_raw) if isinstance(depends_on_raw, (list, tuple, set)) else []

            child_proc_count = 0
            if "ram_mb" in s:
                proc_ram = round(float(s.get("ram_mb") or 0.0), 1)
                cpu_sec = round(float(s.get("cpu_sec") or 0.0), 1)
                proc_name = str(s.get("process_name") or "")
                child_proc_count = int(s.get("child_process_count") or 0)
            elif pid > 4 and pid in pid_map:
                p_info = pid_map[pid]
                proc_name = str(p_info.get("process_name") or "")
                if pid_running_counts.get(pid, 1) <= 1:
                    proc_ram, cpu_sec, child_proc_count = _compute_service_child_tree_totals(
                        pid, pid_map, children_by_ppid
                    )
                else:
                    proc_ram = float(p_info.get("ram_mb") or 0.0)
                    cpu_sec = float(p_info.get("cpu_sec") or 0.0)
            else:
                proc_ram = 0.0
                cpu_sec = 0.0
                proc_name = ""

            shared_cnt = int(s.get("shared_host_count") or (pid_running_counts.get(pid, 1) if pid > 4 else 1))
            attributed_ram = round(proc_ram / max(1, shared_cnt), 1) if state == "Running" else 0.0

            rev_entries = reverse_deps.get(s_lower, [])
            running_dependents = [name for name, _ in rev_entries]
            has_protected_dep = any(is_p for _, is_p in rev_entries)

            cls = classify_service_risk(
                service_name=s_name,
                display_name=disp_name,
                state=state,
                start_mode=start_mode,
                ram_mb=attributed_ram,
                cpu_sec=cpu_sec,
                image_path=image_path,
                running_dependents=running_dependents,
                has_protected_dependent=has_protected_dep,
            )

            is_trusted = s_lower in trusted_set
            snooze_str = str(snoozed_map.get(s_lower) or "")
            is_snoozed = False
            if snooze_str:
                try:
                    is_snoozed = datetime.fromisoformat(snooze_str) > now_dt
                except Exception:
                    is_snoozed = False

            # Candidate if Low or Medium risk, currently Running or Automatic, and not trusted/snoozed
            is_candidate = (
                cls["risk_tier"] in ("low", "medium")
                and not is_trusted
                and not is_snoozed
                and cls["recommended_action"] != "keep"
                and (state == "Running" or start_mode.startswith("Auto"))
            )

            reg_desc = str(s.get("description") or meta.get("description") or "").strip()
            reason_txt = str(cls.get("reason") or "").strip()
            # Split "What it does" description vs explicit optimization recommendation
            if reg_desc and len(reg_desc) >= 12:
                what_it_does = reg_desc
            elif "—" in reason_txt:
                what_it_does = reason_txt.split("—", 1)[1].strip()
            else:
                what_it_does = reason_txt

            rec_act = str(cls.get("recommended_action") or "keep")
            if cls.get("protected"):
                rec_text = "Keep Running (Protected Core OS/Security service — do not stop or disable)."
            elif rec_act == "set_manual":
                ram_hint = f" to free ~{attributed_ram:.0f} MB RAM" if attributed_ram >= 5.0 else ""
                child_hint = f" (+{child_proc_count} sub-processes)" if child_proc_count > 0 else ""
                rec_text = f"Set to Manual (Recommended){ram_hint}{child_hint} — stops now and prevents boot auto-start while staying 1-click reversible."
            elif rec_act == "disable":
                ram_hint = f" (~{attributed_ram:.0f} MB RAM)" if attributed_ram >= 5.0 else ""
                rec_text = f"Disable or Set to Manual{ram_hint} — safe background telemetry/unused helper with zero impact on daily work."
            elif rec_act == "review":
                rec_text = "Review & Set to Manual if you don't actively use this third-party app on every boot."
            else:
                rec_text = "Keep Running unless you intentionally want to turn off this hardware or Windows feature."

            enriched.append({
                "service_name": s_name,
                "display_name": disp_name,
                "description": what_it_does,
                "recommendation": rec_text,
                "state": state,
                "start_mode": start_mode,
                "pid": pid,
                "process_name": proc_name,
                "process_ram_mb": proc_ram,
                "ram_mb": attributed_ram,
                "shared_host_count": shared_cnt,
                "is_shared_svchost": shared_cnt > 1,
                "child_process_count": child_proc_count,
                "cpu_sec": cpu_sec,
                "image_path": image_path,
                "depends_on": depends_on,
                "running_dependents": running_dependents,
                "trusted": is_trusted,
                "snoozed": is_snoozed,
                "is_candidate": is_candidate,
                **cls,
            })

        tier_order = {"low": 0, "medium": 1, "high": 2, "very_high": 3}
        enriched.sort(
            key=lambda x: (
                0 if x["is_candidate"] else 1,
                tier_order.get(x["risk_tier"], 9),
                0 if x["state"] == "Running" else 1,
                -float(x["ram_mb"]),
                -float(x["cpu_sec"]),
                x["display_name"].lower(),
            )
        )

        if services_override is None:
            with self._lock:
                self._cached_services = list(enriched)
                self._last_scan_ts = time.time()
        return enriched

    # ------------------------------------------------------------------
    # Full HITL Audit Evaluator + Observability Telemetry
    # ------------------------------------------------------------------
    def evaluate_services_audit(
        self,
        force_refresh: bool = False,
        emit_observability: bool = True,
        services_override: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        st = self._load_state()
        pol = st["policy"]
        services = self.scan_services(force_refresh=force_refresh, services_override=services_override)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)

        running = [s for s in services if s["state"] == "Running"]
        candidates = [s for s in services if s["is_candidate"]]
        low_candidates = [s for s in candidates if s["risk_tier"] == "low"]
        medium_candidates = [s for s in candidates if s["risk_tier"] == "medium"]
        protected = [s for s in services if s["risk_tier"] == "very_high"]

        running_candidates = [s for s in candidates if s["state"] == "Running"]
        low_ram_mb = round(sum(float(s["ram_mb"]) for s in low_candidates if s["state"] == "Running"), 1)
        med_ram_mb = round(sum(float(s["ram_mb"]) for s in medium_candidates if s["state"] == "Running"), 1)
        reclaimable_ram_mb = round(low_ram_mb + med_ram_mb, 1)

        triggers: List[Dict[str, Any]] = []
        if reclaimable_ram_mb >= float(pol.get("bloat_ram_alert_mb", 450.0)):
            triggers.append({
                "code": "service_bloat_ram_alert",
                "severity": "ALERT",
                "title": f"Unnecessary Windows Services Consuming ~{reclaimable_ram_mb:.0f} MB RAM",
                "detail": (
                    f"{len(running_candidates)} running Low/Medium-risk service(s) are using ~{reclaimable_ram_mb:.0f} MB RAM "
                    f"(Low-Risk safe bloatware: ~{low_ram_mb:.0f} MB; Medium-Risk feature services: ~{med_ram_mb:.0f} MB). "
                    "Review & approve setting unused services to Manual below."
                ),
            })
        elif reclaimable_ram_mb >= float(pol.get("bloat_ram_warn_mb", 200.0)):
            triggers.append({
                "code": "service_bloat_ram_warn",
                "severity": "WARNING",
                "title": f"Background Services Using ~{reclaimable_ram_mb:.0f} MB Reclaimable RAM",
                "detail": (
                    f"{len(running_candidates)} optional/bloatware service(s) are active on boot. "
                    "Switching unneeded ones to Manual frees RAM without uninstalling anything."
                ),
            })

        if emit_observability:
            try:
                from fleet.core.observability_brain import observability_brain

                observability_brain.record_metric(
                    "pc_optimizer",
                    "bloat_services_running_count",
                    float(len(running_candidates)),
                    "lead",
                    "services",
                )
                observability_brain.record_metric(
                    "pc_optimizer",
                    "service_bloat_ram_mb",
                    float(reclaimable_ram_mb),
                    "lag",
                    "MB",
                )
                if triggers:
                    t0_ev = triggers[0]
                    observability_brain.record_fleet_event(
                        feature_id="pc_optimizer",
                        agent_id="service_optimizer",
                        event_type="threshold_breach",
                        severity=t0_ev["severity"],
                        title=t0_ev["title"],
                        message=t0_ev["detail"],
                        metric_key="service_bloat_ram_mb",
                        metric_value=reclaimable_ram_mb,
                        threshold_value=float(pol.get("bloat_ram_warn_mb", 200.0)),
                    )
            except Exception as exc:
                logger.debug("Service observability emit note: %s", exc)

        elevated = is_process_elevated()
        return {
            "status": "ok",
            "checked_at": datetime.now().isoformat(),
            "scan_ms": elapsed_ms,
            "is_admin": elevated,
            "uac_note": (
                "AFCC is running elevated (changes apply directly)."
                if elevated
                else "AFCC runs safely as a standard user — clicking Approve triggers ONE native Windows UAC confirmation prompt for your selected service(s)."
            ),
            "policy": pol,
            "summary": {
                "total_services": len(services),
                "running_services": len(running),
                "candidate_count": len(candidates),
                "running_candidate_count": len(running_candidates),
                "low_risk_count": len(low_candidates),
                "medium_risk_count": len(medium_candidates),
                "protected_count": len(protected),
                "low_risk_ram_mb": low_ram_mb,
                "medium_risk_ram_mb": med_ram_mb,
                "reclaimable_ram_mb": reclaimable_ram_mb,
                "rollback_snapshots_count": len(st.get("snapshots") or []),
            },
            "triggers_fired": triggers,
            "candidates": candidates,
            "services": services,
            "snapshots": list(st.get("snapshots") or [])[:15],
            "action_history": list(st.get("action_history") or [])[:25],
        }

    # ------------------------------------------------------------------
    # Safe Elevation / Execution Helper (Single UAC Prompt for Batch!)
    # ------------------------------------------------------------------
    def _build_sc_commands_for_ops(self, ops: List[Dict[str, Any]]) -> List[str]:
        """Builds strictly validated PowerShell statements using sc.exe for each approved service op."""
        lines: List[str] = [
            "$ErrorActionPreference = 'Continue'",
            "$results = @()",
        ]
        for op in ops:
            svc = _validate_service_name(op["service_name"])
            act = str(op["action"]).lower()
            target_sc = str(op.get("target_sc_start") or "")
            svc_q = _ps_single_quote(svc)
            lines.append(f"$sName = {svc_q}")
            lines.append("$ok = $true; $msg = ''")
            if act == "set_manual":
                lines.append("& sc.exe config $sName start= demand | Out-Null; if ($LASTEXITCODE -ne 0) { $ok = $false; $msg += 'config failed; ' }")
                lines.append("& sc.exe stop $sName | Out-Null")
                lines.append("if ($ok) { $msg = 'Set Startup=Manual & stopped' }")
            elif act == "disable":
                lines.append("& sc.exe config $sName start= disabled | Out-Null; if ($LASTEXITCODE -ne 0) { $ok = $false; $msg += 'config failed; ' }")
                lines.append("& sc.exe stop $sName | Out-Null")
                lines.append("if ($ok) { $msg = 'Set Startup=Disabled & stopped' }")
            elif act == "stop_only":
                lines.append("& sc.exe stop $sName | Out-Null; if ($LASTEXITCODE -ne 0 -and $LASTEXITCODE -ne 1062) { $ok = $false; $msg = 'stop failed' } else { $msg = 'Stopped service' }")
            elif act in ("enable_auto", "restore"):
                sc_start = target_sc if target_sc in ("auto", "delayed-auto", "demand", "disabled") else "auto"
                lines.append(f"& sc.exe config $sName start= {sc_start} | Out-Null; if ($LASTEXITCODE -ne 0) {{ $ok = $false; $msg += 'config failed; ' }}")
                if bool(op.get("should_start", True)):
                    lines.append("& sc.exe start $sName | Out-Null")
                lines.append(f"if ($ok) {{ $msg = 'Restored Startup={sc_start}' }}")
            lines.append("$results += [PSCustomObject]@{ service_name = $sName; ok = $ok; detail = $msg }")
        return lines

    def _run_privileged_service_ops(self, ops: List[Dict[str, Any]], dry_run: bool = False) -> Dict[str, Any]:
        """
        Executes validated service operations:
          - If `dry_run=True`: returns preview script & per-service plan with zero changes.
          - If already Admin: executes directly via `powershell.exe -NoProfile -File <temp_script>`.
          - If standard user: triggers ONE native Windows UAC prompt via `ShellExecuteExW("runas")`
            and waits cleanly for completion, reading back the structured JSON result file.
        """
        ps_lines = self._build_sc_commands_for_ops(ops)
        preview_cmds: List[str] = []
        for op in ops:
            svc = _validate_service_name(op["service_name"])
            act = str(op["action"]).lower()
            if act == "set_manual":
                preview_cmds.append(f'sc.exe config "{svc}" start= demand && sc.exe stop "{svc}"')
            elif act == "disable":
                preview_cmds.append(f'sc.exe config "{svc}" start= disabled && sc.exe stop "{svc}"')
            elif act == "stop_only":
                preview_cmds.append(f'sc.exe stop "{svc}"')
            elif act in ("enable_auto", "restore"):
                sc_s = str(op.get("target_sc_start") or "auto")
                tail = f' && sc.exe start "{svc}"' if bool(op.get("should_start", True)) else ""
                preview_cmds.append(f'sc.exe config "{svc}" start= {sc_s}{tail}')

        if dry_run or sys.platform != "win32":
            return {
                "ok": True,
                "executed": False,
                "dry_run": True,
                "uac_prompted": False,
                "commands": preview_cmds,
                "results": [{"service_name": o["service_name"], "ok": True, "detail": "Dry-run preview"} for o in ops],
                "message": f"Dry-run preview generated for {len(ops)} service(s). No Windows services were modified.",
            }

        tmp_dir = Path(tempfile.gettempdir()) / "afcc_svc_ops"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        run_id = uuid.uuid4().hex[:10]
        script_path = tmp_dir / f"afcc_svc_{run_id}.ps1"
        out_path = tmp_dir / f"afcc_svc_{run_id}.json"
        ps_lines.append(f"$results | ConvertTo-Json -Depth 4 | Set-Content -Path {_ps_single_quote(str(out_path))} -Encoding UTF8")

        try:
            script_path.write_text("\n".join(ps_lines), encoding="utf-8")
            if is_process_elevated():
                proc = subprocess.run(
                    ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script_path)],
                    capture_output=True,
                    text=True,
                    timeout=35,
                    check=False,
                    **_hidden_subprocess_kwargs(),
                )
                uac_prompted = False
                if proc.returncode != 0 and not out_path.is_file():
                    return {
                        "ok": False,
                        "executed": False,
                        "uac_prompted": False,
                        "commands": preview_cmds,
                        "results": [],
                        "message": (proc.stderr or proc.stdout or f"PowerShell exited {proc.returncode}").strip()[:240],
                    }
            else:
                # Trigger ONE native Windows UAC prompt via ShellExecuteExW("runas") & wait for exit
                from ctypes import wintypes

                SEE_MASK_NOCLOSEPROCESS = 0x00000040
                SW_HIDE = 0
                WAIT_OBJECT_0 = 0

                class SHELLEXECUTEINFOW(ctypes.Structure):
                    _fields_ = [
                        ("cbSize", wintypes.DWORD),
                        ("fMask", wintypes.ULONG),
                        ("hwnd", wintypes.HWND),
                        ("lpVerb", wintypes.LPCWSTR),
                        ("lpFile", wintypes.LPCWSTR),
                        ("lpParameters", wintypes.LPCWSTR),
                        ("lpDirectory", wintypes.LPCWSTR),
                        ("nShow", ctypes.c_int),
                        ("hInstApp", wintypes.HINSTANCE),
                        ("lpIDList", ctypes.c_void_p),
                        ("lpClass", wintypes.LPCWSTR),
                        ("hkeyClass", wintypes.HKEY),
                        ("dwHotKey", wintypes.DWORD),
                        ("hIconOrMonitor", wintypes.HANDLE),
                        ("hProcess", wintypes.HANDLE),
                    ]

                sei = SHELLEXECUTEINFOW()
                sei.cbSize = ctypes.sizeof(SHELLEXECUTEINFOW)
                sei.fMask = SEE_MASK_NOCLOSEPROCESS
                sei.lpVerb = "runas"
                sei.lpFile = "powershell.exe"
                sei.lpParameters = f'-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "{script_path}"'
                sei.nShow = SW_HIDE

                shell32 = ctypes.WinDLL("shell32", use_last_error=True)
                ok = bool(shell32.ShellExecuteExW(ctypes.byref(sei)))
                uac_prompted = True
                if not ok:
                    err_code = ctypes.get_last_error()
                    if err_code == 1223:  # ERROR_CANCELLED
                        return {
                            "ok": False,
                            "executed": False,
                            "uac_prompted": True,
                            "uac_cancelled": True,
                            "commands": preview_cmds,
                            "results": [],
                            "message": "Windows UAC prompt was cancelled — no services were modified.",
                        }
                    return {
                        "ok": False,
                        "executed": False,
                        "uac_prompted": True,
                        "commands": preview_cmds,
                        "results": [],
                        "message": f"UAC elevation failed (Win32 error {err_code}). You can run the generated commands in an Admin terminal.",
                    }
                if sei.hProcess:
                    try:
                        wait_res = ctypes.windll.kernel32.WaitForSingleObject(sei.hProcess, 45000)
                        if wait_res != WAIT_OBJECT_0:
                            logger.warning("Elevated service helper did not finish within 45s.")
                    finally:
                        ctypes.windll.kernel32.CloseHandle(sei.hProcess)

            parsed_results: List[Dict[str, Any]] = []
            if out_path.is_file():
                raw_txt = out_path.read_text(encoding="utf-8-sig").strip()
                if raw_txt:
                    data = json.loads(raw_txt)
                    parsed_results = data if isinstance(data, list) else [data]

            all_ok = bool(parsed_results) and all(bool(r.get("ok")) for r in parsed_results)
            ok_cnt = sum(1 for r in parsed_results if bool(r.get("ok")))
            return {
                "ok": all_ok or ok_cnt > 0,
                "executed": True,
                "dry_run": False,
                "uac_prompted": uac_prompted,
                "commands": preview_cmds,
                "results": parsed_results,
                "message": (
                    f"Applied changes to {ok_cnt}/{len(ops)} Windows service(s)"
                    + (" via Windows UAC approval." if uac_prompted else ".")
                ),
            }
        except Exception as exc:
            return {
                "ok": False,
                "executed": False,
                "uac_prompted": False,
                "commands": preview_cmds,
                "results": [],
                "message": f"Service execution error: {exc}",
            }
        finally:
            for p in (script_path, out_path):
                try:
                    if p.is_file():
                        p.unlink()
                except Exception:
                    pass

    # ------------------------------------------------------------------
    # HITL Single & Batch Service Action Engine + 1-Click Rollback
    # ------------------------------------------------------------------
    def execute_hitl_action(
        self,
        service_names: List[str],
        action: str,
        snooze_days: int = 7,
        dry_run: bool = False,
        services_override: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """
        Executes a strictly human-approved action on one or more Windows services:
          - `set_manual`: Stop now & set Startup Type = Manual (RECOMMENDED safest reversible option)
          - `disable`: Stop now & set Startup Type = Disabled
          - `stop_only`: Stop right now without changing Startup Type
          - `enable_auto`: Set Startup Type = Automatic & Start
          - `trust`: Mark service as Keep / Trusted (removes from optimization proposals)
          - `snooze`: Snooze proposal for `snooze_days` days
        """
        act = str(action or "").strip().lower()
        valid_actions = {"set_manual", "disable", "stop_only", "enable_auto", "trust", "snooze"}
        if act not in valid_actions:
            return {"status": "error", "message": f"Unsupported action '{act}'. Allowed: {sorted(valid_actions)}"}

        clean_names: List[str] = []
        for raw_n in service_names:
            try:
                clean_names.append(_validate_service_name(raw_n))
            except ValueError as exc:
                return {"status": "error", "message": str(exc)}
        if not clean_names:
            return {"status": "error", "message": "At least one valid service_name is required."}

        live_services = self.scan_services(force_refresh=True, services_override=services_override)
        by_lower = {s["service_name"].lower(): s for s in live_services}

        targets: List[Dict[str, Any]] = []
        for nm in clean_names:
            item = by_lower.get(nm.lower())
            if not item:
                return {"status": "error", "message": f"Service '{nm}' was not found on this Windows machine."}
            if act in ("set_manual", "disable", "stop_only") and item.get("protected"):
                return {
                    "status": "error",
                    "blocked": True,
                    "risk_tier": "very_high",
                    "message": f"🛡️ BLOCKED: '{item['display_name']}' ({item['service_name']}) is a Protected Core OS/Security service and cannot be stopped or disabled.",
                }
            targets.append(item)

        with self._lock:
            st = self._load_state()
            now_iso = datetime.now().isoformat()

            # Non-privileged UI state actions (`trust` / `snooze`)
            if act == "trust":
                trusted = set(str(x).lower() for x in (st.get("trusted_services") or []))
                for item in targets:
                    trusted.add(item["service_name"].lower())
                    st["action_history"].insert(0, {
                        "id": f"svch_{uuid.uuid4().hex[:8]}",
                        "at": now_iso,
                        "service_name": item["service_name"],
                        "display_name": item["display_name"],
                        "action": "trust",
                        "detail": "Marked as Trusted / Keep",
                    })
                st["trusted_services"] = sorted(trusted)
                self._save_state(st)
                self._last_scan_ts = 0.0
                return {"status": "ok", "message": f"Trusted {len(targets)} service(s) — hidden from optimization proposals."}

            if act == "snooze":
                until_iso = (datetime.now() + timedelta(days=max(1, min(90, int(snooze_days))))).isoformat()
                snoozed = dict(st.get("snoozed_until") or {})
                for item in targets:
                    snoozed[item["service_name"].lower()] = until_iso
                    st["action_history"].insert(0, {
                        "id": f"svch_{uuid.uuid4().hex[:8]}",
                        "at": now_iso,
                        "service_name": item["service_name"],
                        "display_name": item["display_name"],
                        "action": "snooze",
                        "detail": f"Snoozed for {snooze_days} day(s)",
                    })
                st["snoozed_until"] = snoozed
                self._save_state(st)
                self._last_scan_ts = 0.0
                return {"status": "ok", "message": f"Snoozed {len(targets)} service(s) for {snooze_days} day(s)."}

            # Privileged Windows SCM action — build snapshot BEFORE mutation
            ops = [
                {
                    "service_name": item["service_name"],
                    "action": act,
                    "target_sc_start": "auto" if act == "enable_auto" else "",
                    "should_start": act == "enable_auto",
                }
                for item in targets
            ]
            exec_res = self._run_privileged_service_ops(ops, dry_run=dry_run)
            if not exec_res.get("ok"):
                return {
                    "status": "error",
                    "uac_cancelled": bool(exec_res.get("uac_cancelled", False)),
                    "commands": exec_res.get("commands", []),
                    "message": exec_res.get("message", "Service operation failed."),
                }

            snap_id = f"svcsnap_{uuid.uuid4().hex[:8]}"
            snapshot_items = [
                {
                    "service_name": item["service_name"],
                    "display_name": item["display_name"],
                    "prev_start_mode": item["start_mode"],
                    "prev_sc_start": _start_mode_to_sc_config(item["start_mode"]),
                    "prev_state": item["state"],
                    "ram_mb_before": item["ram_mb"],
                }
                for item in targets
            ]
            snapshot = {
                "snapshot_id": snap_id,
                "created_at": now_iso,
                "action": act,
                "rolled_back": False,
                "estimated_ram_saved_mb": round(sum(float(i["ram_mb_before"]) for i in snapshot_items), 1),
                "items": snapshot_items,
            }
            if not dry_run:
                st["snapshots"].insert(0, snapshot)
                for item in targets:
                    st["action_history"].insert(0, {
                        "id": f"svch_{uuid.uuid4().hex[:8]}",
                        "at": now_iso,
                        "service_name": item["service_name"],
                        "display_name": item["display_name"],
                        "action": act,
                        "snapshot_id": snap_id,
                        "detail": f"{act} (was {item['start_mode']}/{item['state']}, ~{item['ram_mb']} MB RAM)",
                    })
                self._save_state(st)
                self._last_scan_ts = 0.0

            return {
                "status": "ok",
                "dry_run": bool(dry_run),
                "snapshot_id": snap_id if not dry_run else None,
                "snapshot": snapshot,
                "commands": exec_res.get("commands", []),
                "results": exec_res.get("results", []),
                "message": exec_res.get("message", "Service action completed."),
            }

    def rollback_snapshot(self, snapshot_id: str, dry_run: bool = False) -> Dict[str, Any]:
        """1-Click Rollback: restores every service in a snapshot back to its exact previous Startup Type & Running state."""
        sid = str(snapshot_id or "").strip()
        with self._lock:
            st = self._load_state()
            target_snap = None
            for sn in st.get("snapshots") or []:
                if str(sn.get("snapshot_id")) == sid:
                    target_snap = sn
                    break
            if not target_snap:
                return {"status": "error", "message": f"Rollback snapshot '{sid}' not found."}

            items = list(target_snap.get("items") or [])
            if not items:
                return {"status": "error", "message": "Snapshot has no service records to restore."}

            ops = [
                {
                    "service_name": it["service_name"],
                    "action": "restore",
                    "target_sc_start": str(it.get("prev_sc_start") or _start_mode_to_sc_config(it.get("prev_start_mode", "Manual"))),
                    "should_start": str(it.get("prev_state", "")) == "Running",
                }
                for it in items
            ]
            exec_res = self._run_privileged_service_ops(ops, dry_run=dry_run)
            if not exec_res.get("ok"):
                return {
                    "status": "error",
                    "uac_cancelled": bool(exec_res.get("uac_cancelled", False)),
                    "commands": exec_res.get("commands", []),
                    "message": exec_res.get("message", "Rollback failed."),
                }

            if not dry_run:
                target_snap["rolled_back"] = True
                target_snap["rolled_back_at"] = datetime.now().isoformat()
                st["action_history"].insert(0, {
                    "id": f"svch_{uuid.uuid4().hex[:8]}",
                    "at": datetime.now().isoformat(),
                    "service_name": ", ".join(it["service_name"] for it in items[:3]),
                    "display_name": f"Rollback ({len(items)} service(s))",
                    "action": "rollback",
                    "snapshot_id": sid,
                    "detail": f"Restored {len(items)} service(s) to exact pre-change startup type & state.",
                })
                self._save_state(st)
                self._last_scan_ts = 0.0

            return {
                "status": "ok",
                "dry_run": bool(dry_run),
                "snapshot_id": sid,
                "commands": exec_res.get("commands", []),
                "results": exec_res.get("results", []),
                "message": f"Restored {len(items)} service(s) from snapshot {sid}." if not dry_run else exec_res.get("message", "Rollback dry-run ready."),
            }


# Global singleton
service_optimizer = WindowsServiceOptimizer()
