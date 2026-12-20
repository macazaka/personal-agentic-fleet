"""
AFCC Skydive Engine — Windows-Native Real-Time Desktop Copilot & Visual Tutor.

Replicates OpenAI Skydive (Dec 2026) architectural best practices natively for Windows
using 100% Python stdlib (ctypes Win32 GDI/User32 + zlib PNG + tkinter click-through
overlay), engineered for low-RAM / CPU-only laptops (Intel Core i3-4005U @ 1.70 GHz)
with $0.00 Tier-0 local safety probes and privacy-first local execution:

  1. Continuous Adaptive Differential Vision Stream (Win32 GDI StretchBlt + 8x8 perceptual diff)
  2. Two-Tier Synchronous Safety Probe & Review Stack (<1ms Tier-1 probes + 4-tier HITL gate)
  3. Instant Human Takeover Detection (physical mouse displacement >28px) & Double-Escape Kill Switch
  4. Interactive On-Screen Guidance & Click-Through Visual Overlays (Windows native + Dashboard canvas)
  5. 4 Speed & Execution Profiles (Tutor Only, Eco i3-4005U, Default Co-Pilot, Fastest Turbo Batch)
  6. Unified Voice + Text Multimodal Directives with Mid-Task Interruption & Redirection
  7. Usage Guardrails (actions/min, session action cap, custom instructions, app denylist)
  8. Full Observability Brain Lead/Lag Telemetry Integration
"""

from __future__ import annotations

import base64
from collections import deque
import ctypes
from ctypes import wintypes
from datetime import datetime, timezone
import json
import logging
import math
import os
import re
import struct
import subprocess
import sys
import threading
import time
import uuid
import zlib
from typing import Any, Deque, Dict, List, Optional, Tuple

from fleet.core.activity_recorder import SENSITIVE_WINDOW_RE, redact_sensitive_value
from fleet.core.database import FleetDatabase
from fleet.core.db.base import is_test_environment

logger = logging.getLogger("fleet.core.skydive")

# ---------------------------------------------------------------------------
# Speed Tiers, Profiles & Allowlists
# ---------------------------------------------------------------------------

SPEED_PROFILES: Dict[str, Dict[str, Any]] = {
    "tutor": {
        "id": "tutor",
        "name": "Tutor & Overlay Only",
        "badge": "0 Control",
        "fps": 1.0,
        "action_delay_ms": 0,
        "max_actions_per_min": 60,
        "auto_approve_tiers": ["LOW"],
        "allow_physical_input": False,
        "batch_size": 1,
        "description": "Never moves mouse or keyboard — draws live visual callouts, boxes & step-by-step guidance overlays.",
    },
    "eco": {
        "id": "eco",
        "name": "Laptop Eco (i3-4005U)",
        "badge": "0.5 FPS",
        "fps": 0.5,
        "action_delay_ms": 250,
        "max_actions_per_min": 20,
        "auto_approve_tiers": ["LOW"],
        "allow_physical_input": True,
        "batch_size": 2,
        "description": "Ultra-low CPU/RAM profile tailored for dual-core laptops; auto-throttles under memory or battery pressure.",
    },
    "default": {
        "id": "default",
        "name": "Co-Pilot Default",
        "badge": "1.0 FPS",
        "fps": 1.0,
        "action_delay_ms": 160,
        "max_actions_per_min": 40,
        "auto_approve_tiers": ["LOW"],
        "allow_physical_input": True,
        "batch_size": 4,
        "description": "Balanced real-time differential stream with synchronous safety probes and 1-click HITL for Medium/High actions.",
    },
    "fastest": {
        "id": "fastest",
        "name": "Fastest (Turbo Batch)",
        "badge": "3.0 FPS",
        "fps": 3.0,
        "action_delay_ms": 45,
        "max_actions_per_min": 120,
        "auto_approve_tiers": ["LOW", "MEDIUM"],
        "allow_physical_input": True,
        "batch_size": 8,
        "description": "High-speed batched micro-actions with mid-batch screen-diff checks & instant physical-mouse takeover.",
    },
}

SAFE_APP_ALLOWLIST: Dict[str, List[str]] = {
    "notepad": ["notepad.exe"],
    "calculator": ["calc.exe"],
    "calc": ["calc.exe"],
    "explorer": ["explorer.exe"],
    "paint": ["mspaint.exe"],
    "mspaint": ["mspaint.exe"],
    "taskmgr": ["taskmgr.exe"],
    "task manager": ["taskmgr.exe"],
    "settings": ["cmd.exe", "/c", "start", "ms-settings:"],
}

CRITICAL_TEXT_PATTERNS = re.compile(
    r"(?i)(?:\brm\s+-rf\b|\bdel\s+/[fsq]|\bformat\s+[a-z]:|\bshutdown\b|\brestart-computer\b|"
    r"\breg\s+(?:delete|add)\b|\bpowershell\b.*(?:-enc|-encodedcommand|invoke-expression|\biex\b)|"
    r"\bdrop\s+table\b|\bcurl\b.*\|\s*(?:sh|bash)|\bnet\s+user\b|\bbcdedit\b|\bdiskpart\b)"
)

CRITICAL_HOTKEYS = {
    "ctrl+alt+del",
    "ctrl+alt+delete",
    "win+l",
    "alt+f4",
    "shift+delete",
    "shift+del",
}

HIGH_RISK_HOTKEYS = {
    "win+r",
    "win+x",
    "ctrl+shift+esc",
    "ctrl+w",
    "ctrl+q",
    "ctrl+s",
    "ctrl+enter",
}

HIGH_RISK_WINDOW_KEYWORDS = (
    "powershell",
    "command prompt",
    "cmd.exe",
    "terminal",
    "registry editor",
    "regedit",
    "system32",
    "disk management",
    "services",
    "bank",
    "netbanking",
    "upi",
    "checkout",
    "payment",
    "billing",
)

HUMAN_TAKEOVER_DISTANCE_PX = 28
DOUBLE_ESCAPE_WINDOW_SEC = 1.0
FRAME_DIFF_SKIP_THRESHOLD = 0.012  # <1.2% perceptual luma delta -> unchanged frame


# ---------------------------------------------------------------------------
# Pure-Stdlib Minimal PNG Encoder (0 third-party dependencies, fast zlib L1)
# ---------------------------------------------------------------------------

def _encode_rgb_to_png(rgb_bytes: bytes, width: int, height: int) -> bytes:
    """Encodes raw 24-bit RGB bytes (top-down, row-major) into a valid PNG image using stdlib zlib."""
    if width <= 0 or height <= 0:
        return b""
    stride = width * 3
    if len(rgb_bytes) < stride * height:
        return b""

    raw_scanlines = bytearray()
    for y in range(height):
        raw_scanlines.append(0)  # Filter type 0 (None)
        offset = y * stride
        raw_scanlines.extend(rgb_bytes[offset : offset + stride])

    def _chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack("!I", len(payload)) + tag + payload + struct.pack("!I", crc)

    ihdr = struct.pack("!IIBBBBB", width, height, 8, 2, 0, 0, 0)  # 8-bit RGB
    idat = zlib.compress(bytes(raw_scanlines), level=1)
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", idat) + _chunk(b"IEND", b"")


def compute_luma_grid_signature(rgb_bytes: bytes, width: int, height: int, grid: int = 8) -> List[float]:
    """Computes an 8x8 perceptual average luminance signature in <1ms for differential frame skipping."""
    if width <= 0 or height <= 0 or len(rgb_bytes) < width * height * 3:
        return []
    sig: List[float] = []
    step_x = max(1, width // grid)
    step_y = max(1, height // grid)
    stride = width * 3
    for gy in range(grid):
        py = min(height - 1, gy * step_y + step_y // 2)
        row_off = py * stride
        for gx in range(grid):
            px = min(width - 1, gx * step_x + step_x // 2)
            idx = row_off + px * 3
            r = rgb_bytes[idx]
            g = rgb_bytes[idx + 1]
            b = rgb_bytes[idx + 2]
            sig.append((0.299 * r + 0.587 * g + 0.114 * b) / 255.0)
    return sig


def compute_frame_diff_ratio(sig_a: List[float], sig_b: List[float]) -> float:
    """Returns normalized mean absolute perceptual delta (0.0 = identical, 1.0 = full invert)."""
    if not sig_a or not sig_b or len(sig_a) != len(sig_b):
        return 1.0
    total = sum(abs(a - b) for a, b in zip(sig_a, sig_b))
    return round(total / float(len(sig_a)), 4)


# ---------------------------------------------------------------------------
# Windows Win32 Helpers (Pure ctypes stdlib — zero global hooks, safe fallback)
# ---------------------------------------------------------------------------

def get_screen_dimensions() -> Tuple[int, int]:
    """Returns primary Windows desktop dimensions (width, height)."""
    if sys.platform != "win32":
        return 1920, 1080
    try:
        user32 = getattr(ctypes, "windll").user32
        w = int(user32.GetSystemMetrics(0))
        h = int(user32.GetSystemMetrics(1))
        if w > 0 and h > 0:
            return w, h
    except Exception:
        pass
    return 1920, 1080


def get_cursor_position() -> Tuple[int, int]:
    """Returns current physical mouse cursor coordinates via Win32 GetCursorPos."""
    if sys.platform != "win32":
        return 0, 0
    try:
        pt = wintypes.POINT()
        if getattr(ctypes, "windll").user32.GetCursorPos(ctypes.byref(pt)):
            return int(pt.x), int(pt.y)
    except Exception:
        pass
    return 0, 0


def is_escape_key_pressed() -> bool:
    """Polls VK_ESCAPE async state without installing any global keyboard hook."""
    if sys.platform != "win32":
        return False
    try:
        state = int(getattr(ctypes, "windll").user32.GetAsyncKeyState(0x1B))
        return bool(state & 0x8000)
    except Exception:
        return False


def get_foreground_window_info() -> Dict[str, Any]:
    """Reads active foreground window title, PID, process name, and bounding rect via Win32 ctypes."""
    info: Dict[str, Any] = {
        "title": "",
        "process_name": "",
        "pid": 0,
        "rect": {"x": 0, "y": 0, "width": 0, "height": 0},
        "is_sensitive": False,
    }
    if sys.platform != "win32":
        return info
    try:
        user32 = getattr(ctypes, "windll").user32
        kernel32 = getattr(ctypes, "windll").kernel32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return info

        length = int(user32.GetWindowTextLengthW(hwnd))
        if length > 0:
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            info["title"] = buf.value.strip()

        pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        info["pid"] = int(pid.value)

        rect = wintypes.RECT()
        if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            info["rect"] = {
                "x": int(rect.left),
                "y": int(rect.top),
                "width": max(0, int(rect.right - rect.left)),
                "height": max(0, int(rect.bottom - rect.top)),
            }

        if pid.value:
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            h_proc = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
            if h_proc:
                try:
                    exe_buf = ctypes.create_unicode_buffer(512)
                    size = wintypes.DWORD(512)
                    if kernel32.QueryFullProcessImageNameW(h_proc, 0, exe_buf, ctypes.byref(size)):
                        info["process_name"] = os.path.basename(exe_buf.value)
                finally:
                    kernel32.CloseHandle(h_proc)

        combined_win = f"{info['title']} {info['process_name']}"
        info["is_sensitive"] = bool(SENSITIVE_WINDOW_RE.search(combined_win))
    except Exception as exc:
        logger.debug("Foreground window probe skipped: %s", exc)
    return info


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class _BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", _BITMAPINFOHEADER), ("bmiColors", wintypes.DWORD * 3)]


def capture_desktop_frame_win32(max_width: int = 768, max_height: int = 432) -> Dict[str, Any]:
    """
    Captures a hardware-downscaled RGB frame of the primary Windows desktop using pure stdlib
    Win32 GDI (`StretchBlt` + `GetDIBits`) and encodes it as a lightweight PNG + 8x8 diff signature.
    Automatically redacts pixel content if a sensitive window (password manager / UAC / OTP) is active.
    """
    t0 = time.perf_counter()
    screen_w, screen_h = get_screen_dimensions()
    fg = get_foreground_window_info()
    cursor_x, cursor_y = get_cursor_position()

    if fg.get("is_sensitive"):
        return {
            "ok": True,
            "redacted": True,
            "redaction_reason": f"Sensitive window active ({fg.get('process_name') or str(fg.get('title') or '')[:40]})",
            "screen_width": screen_w,
            "screen_height": screen_h,
            "frame_width": 0,
            "frame_height": 0,
            "png_b64": "",
            "signature": [],
            "foreground_window": fg,
            "cursor": {"x": cursor_x, "y": cursor_y},
            "capture_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    if sys.platform != "win32" or is_test_environment():
        return {
            "ok": True,
            "redacted": False,
            "screen_width": screen_w,
            "screen_height": screen_h,
            "frame_width": 0,
            "frame_height": 0,
            "png_b64": "",
            "signature": [],
            "foreground_window": fg,
            "cursor": {"x": cursor_x, "y": cursor_y},
            "capture_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    scale = min(1.0, float(max_width) / max(1, screen_w), float(max_height) / max(1, screen_h))
    dst_w = max(64, int(screen_w * scale) & ~3)  # 4-byte aligned width for fast DIB rows
    dst_h = max(36, int(screen_h * scale))

    user32 = getattr(ctypes, "windll").user32
    gdi32 = getattr(ctypes, "windll").gdi32
    hwnd_desktop = user32.GetDesktopWindow()
    hdc_src = user32.GetWindowDC(hwnd_desktop)
    hdc_dst = gdi32.CreateCompatibleDC(hdc_src)
    hbmp = gdi32.CreateCompatibleBitmap(hdc_src, dst_w, dst_h)
    old_obj = gdi32.SelectObject(hdc_dst, hbmp)

    try:
        HALFTONE = 4
        SRCCOPY = 0x00CC0020
        gdi32.SetStretchBltMode(hdc_dst, HALFTONE)
        gdi32.StretchBlt(hdc_dst, 0, 0, dst_w, dst_h, hdc_src, 0, 0, screen_w, screen_h, SRCCOPY)

        bmi = _BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = dst_w
        bmi.bmiHeader.biHeight = -dst_h  # Top-down DIB
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 24
        bmi.bmiHeader.biCompression = 0  # BI_RGB

        row_stride = ((dst_w * 3 + 3) // 4) * 4
        buf = ctypes.create_string_buffer(row_stride * dst_h)
        lines = gdi32.GetDIBits(hdc_dst, hbmp, 0, dst_h, buf, ctypes.byref(bmi), 0)
        if not lines:
            return {
                "ok": False,
                "error": "GetDIBits returned 0 scanlines",
                "screen_width": screen_w,
                "screen_height": screen_h,
                "foreground_window": fg,
                "cursor": {"x": cursor_x, "y": cursor_y},
            }

        raw_bgr = buf.raw
        # Convert BGR -> RGB cleanly
        rgb_buf = bytearray(dst_w * dst_h * 3)
        for y in range(dst_h):
            src_row = y * row_stride
            dst_row = y * dst_w * 3
            row_slice = raw_bgr[src_row : src_row + dst_w * 3]
            rgb_buf[dst_row : dst_row + dst_w * 3 : 3] = row_slice[2::3]
            rgb_buf[dst_row + 1 : dst_row + dst_w * 3 : 3] = row_slice[1::3]
            rgb_buf[dst_row + 2 : dst_row + dst_w * 3 : 3] = row_slice[0::3]

        rgb_bytes = bytes(rgb_buf)
        sig = compute_luma_grid_signature(rgb_bytes, dst_w, dst_h)
        png_bytes = _encode_rgb_to_png(rgb_bytes, dst_w, dst_h)
        return {
            "ok": True,
            "redacted": False,
            "screen_width": screen_w,
            "screen_height": screen_h,
            "frame_width": dst_w,
            "frame_height": dst_h,
            "png_b64": base64.b64encode(png_bytes).decode("ascii"),
            "png_bytes_len": len(png_bytes),
            "signature": sig,
            "foreground_window": fg,
            "cursor": {"x": cursor_x, "y": cursor_y},
            "capture_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }
    finally:
        try:
            gdi32.SelectObject(hdc_dst, old_obj)
            gdi32.DeleteObject(hbmp)
            gdi32.DeleteDC(hdc_dst)
            user32.ReleaseDC(hwnd_desktop, hdc_src)
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Pure-Stdlib Windows Win32 Actuator (SendInput — zero external deps)
# ---------------------------------------------------------------------------

class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class _HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [("mi", _MOUSEINPUT), ("ki", _KEYBDINPUT), ("hi", _HARDWAREINPUT)]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("union", _INPUT_UNION)]


_VK_MAP: Dict[str, int] = {
    "ctrl": 0x11, "control": 0x11,
    "alt": 0x12, "shift": 0x10,
    "win": 0x5B, "meta": 0x5B, "super": 0x5B,
    "enter": 0x0D, "return": 0x0D,
    "tab": 0x09, "esc": 0x1B, "escape": 0x1B,
    "space": 0x20, "backspace": 0x08, "delete": 0x2E, "del": 0x2E,
    "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
    "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22,
    "f1": 0x70, "f2": 0x71, "f3": 0x72, "f4": 0x73, "f5": 0x74, "f6": 0x75,
    "f7": 0x76, "f8": 0x77, "f9": 0x78, "f10": 0x79, "f11": 0x7A, "f12": 0x7B,
}


def _send_win32_inputs(inputs: List[_INPUT]) -> bool:
    if sys.platform != "win32" or not inputs:
        return False
    arr = (_INPUT * len(inputs))(*inputs)
    sent = getattr(ctypes, "windll").user32.SendInput(len(inputs), ctypes.byref(arr), ctypes.sizeof(_INPUT))
    return int(sent) == len(inputs)


def execute_win32_action(action: Dict[str, Any], dry_run: bool = False) -> Dict[str, Any]:
    """Executes a single validated desktop action via Win32 SendInput or returns dry-run preview."""
    act_type = str(action.get("type") or "").strip().lower()
    screen_w, screen_h = get_screen_dimensions()

    if dry_run or sys.platform != "win32" or is_test_environment():
        return {
            "status": "simulated" if dry_run else "executed_mock",
            "type": act_type,
            "detail": f"[{'DRY-RUN' if dry_run else 'SIM'}] {act_type} {action.get('label') or action.get('text') or action.get('keys') or ''}".strip(),
        }

    INPUT_MOUSE = 0
    INPUT_KEYBOARD = 1
    MOUSEEVENTF_MOVE = 0x0001
    MOUSEEVENTF_LEFTDOWN = 0x0002
    MOUSEEVENTF_LEFTUP = 0x0004
    MOUSEEVENTF_RIGHTDOWN = 0x0008
    MOUSEEVENTF_RIGHTUP = 0x0010
    MOUSEEVENTF_WHEEL = 0x0800
    MOUSEEVENTF_ABSOLUTE = 0x8000
    KEYEVENTF_KEYUP = 0x0002
    KEYEVENTF_UNICODE = 0x0004

    def _norm_xy(x_val: Any, y_val: Any) -> Tuple[int, int, int, int]:
        px = max(0, min(screen_w - 1, int(x_val or 0)))
        py = max(0, min(screen_h - 1, int(y_val or 0)))
        ax = int((px * 65535) / max(1, screen_w - 1))
        ay = int((py * 65535) / max(1, screen_h - 1))
        return px, py, ax, ay

    if act_type in ("mouse_move", "click", "double_click", "right_click"):
        px, py, ax, ay = _norm_xy(action.get("x", screen_w // 2), action.get("y", screen_h // 2))
        seq: List[_INPUT] = [
            _INPUT(type=INPUT_MOUSE, union=_INPUT_UNION(mi=_MOUSEINPUT(dx=ax, dy=ay, dwFlags=MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE)))
        ]
        if act_type == "click":
            seq.append(_INPUT(type=INPUT_MOUSE, union=_INPUT_UNION(mi=_MOUSEINPUT(dwFlags=MOUSEEVENTF_LEFTDOWN))))
            seq.append(_INPUT(type=INPUT_MOUSE, union=_INPUT_UNION(mi=_MOUSEINPUT(dwFlags=MOUSEEVENTF_LEFTUP))))
        elif act_type == "double_click":
            for _ in range(2):
                seq.append(_INPUT(type=INPUT_MOUSE, union=_INPUT_UNION(mi=_MOUSEINPUT(dwFlags=MOUSEEVENTF_LEFTDOWN))))
                seq.append(_INPUT(type=INPUT_MOUSE, union=_INPUT_UNION(mi=_MOUSEINPUT(dwFlags=MOUSEEVENTF_LEFTUP))))
        elif act_type == "right_click":
            seq.append(_INPUT(type=INPUT_MOUSE, union=_INPUT_UNION(mi=_MOUSEINPUT(dwFlags=MOUSEEVENTF_RIGHTDOWN))))
            seq.append(_INPUT(type=INPUT_MOUSE, union=_INPUT_UNION(mi=_MOUSEINPUT(dwFlags=MOUSEEVENTF_RIGHTUP))))
        _send_win32_inputs(seq)
        return {"status": "executed", "type": act_type, "x": px, "y": py, "detail": f"{act_type} at ({px}, {py})"}

    if act_type == "scroll":
        delta = int(action.get("delta", -360))
        delta = max(-1200, min(1200, delta))
        _send_win32_inputs([
            _INPUT(type=INPUT_MOUSE, union=_INPUT_UNION(mi=_MOUSEINPUT(mouseData=delta & 0xFFFFFFFF, dwFlags=MOUSEEVENTF_WHEEL)))
        ])
        return {"status": "executed", "type": "scroll", "delta": delta, "detail": f"Scrolled delta={delta}"}

    if act_type == "type_text":
        text = str(action.get("text") or "")[:500]
        seq = []
        for ch in text:
            code = ord(ch)
            seq.append(_INPUT(type=INPUT_KEYBOARD, union=_INPUT_UNION(ki=_KEYBDINPUT(wVk=0, wScan=code, dwFlags=KEYEVENTF_UNICODE))))
            seq.append(_INPUT(type=INPUT_KEYBOARD, union=_INPUT_UNION(ki=_KEYBDINPUT(wVk=0, wScan=code, dwFlags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP))))
        _send_win32_inputs(seq)
        return {"status": "executed", "type": "type_text", "chars": len(text), "detail": f"Typed {len(text)} character(s)"}

    if act_type == "hotkey":
        raw_keys = str(action.get("keys") or "").lower().replace(" ", "")
        parts = [p for p in raw_keys.split("+") if p]
        vks: List[int] = []
        for part in parts:
            if part in _VK_MAP:
                vks.append(_VK_MAP[part])
            elif len(part) == 1 and part.isalnum():
                vks.append(ord(part.upper()))
        seq = [_INPUT(type=INPUT_KEYBOARD, union=_INPUT_UNION(ki=_KEYBDINPUT(wVk=vk, dwFlags=0))) for vk in vks]
        seq.extend(_INPUT(type=INPUT_KEYBOARD, union=_INPUT_UNION(ki=_KEYBDINPUT(wVk=vk, dwFlags=KEYEVENTF_KEYUP))) for vk in reversed(vks))
        _send_win32_inputs(seq)
        return {"status": "executed", "type": "hotkey", "keys": raw_keys, "detail": f"Sent hotkey {raw_keys}"}

    if act_type == "launch_app":
        app_key = str(action.get("app") or "").strip().lower()
        cmd = SAFE_APP_ALLOWLIST.get(app_key)
        if not cmd:
            return {"status": "blocked", "type": "launch_app", "detail": f"App '{app_key}' is not in the Skydive safe allowlist."}
        subprocess.Popen(
            cmd,
            shell=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0,
        )
        return {"status": "executed", "type": "launch_app", "app": app_key, "detail": f"Launched allowlisted app '{app_key}'"}

    if act_type == "wait":
        ms = max(50, min(5000, int(action.get("ms", 300))))
        time.sleep(ms / 1000.0)
        return {"status": "executed", "type": "wait", "ms": ms, "detail": f"Waited {ms}ms"}

    return {"status": "ignored", "type": act_type, "detail": f"Unsupported action type '{act_type}'"}


# ---------------------------------------------------------------------------
# Two-Tier Synchronous Safety Probe & Review Stack
# ---------------------------------------------------------------------------

class SkydiveSafetyStack:
    """
    OpenAI Skydive-inspired two-tier synchronous safety stack:
      - Tier-1 Micro-Probes (<1ms, $0.00): inspects window sensitivity, destructive inputs/hotkeys,
        PII/credential typing, app denylist, and action velocity/budget guardrails.
      - Tier-2 Risk-Gated Policy: assigns LOW / MEDIUM / HIGH / CRITICAL risk and enforces
        execution profile rules (Tutor Only / Eco / Default Co-Pilot / Fastest Turbo).
    """

    def evaluate(
        self,
        action: Dict[str, Any],
        *,
        profile_id: str,
        foreground_window: Dict[str, Any],
        app_denylist: List[str],
        actions_last_min: int,
        session_actions_total: int,
        max_actions_per_session: int,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        profile = SPEED_PROFILES.get(profile_id, SPEED_PROFILES["default"])
        act_type = str(action.get("type") or "").strip().lower()
        win_title = str(foreground_window.get("title") or "")
        win_proc = str(foreground_window.get("process_name") or "")
        win_combined = f"{win_title} {win_proc}".lower()

        probes_triggered: List[str] = []
        risk = "LOW"
        decision = "ALLOW"
        reason = "Passed Tier-1 synchronous safety probes."

        # Probe 0: Read-only / visual overlay annotations are always LOW risk
        if act_type in ("annotate", "highlight", "wait"):
            return {
                "risk": "LOW",
                "decision": "ALLOW",
                "reason": "Non-intrusive visual guidance / wait step.",
                "probes_triggered": [],
                "probe_ms": round((time.perf_counter() - t0) * 1000.0, 3),
            }

        # Probe 1: Usage & Velocity Guardrails (prevents runaway loops / rate exhaustion)
        if session_actions_total >= max_actions_per_session:
            return {
                "risk": "HIGH",
                "decision": "PAUSE_GUARDRAIL",
                "reason": f"Session action budget reached ({session_actions_total}/{max_actions_per_session}). Reset or raise guardrail to continue.",
                "probes_triggered": ["session_budget_guardrail"],
                "probe_ms": round((time.perf_counter() - t0) * 1000.0, 3),
            }
        if actions_last_min >= int(profile.get("max_actions_per_min", 40)):
            return {
                "risk": "HIGH",
                "decision": "PAUSE_GUARDRAIL",
                "reason": f"Velocity guardrail reached ({actions_last_min}/{profile['max_actions_per_min']} actions/min).",
                "probes_triggered": ["velocity_guardrail"],
                "probe_ms": round((time.perf_counter() - t0) * 1000.0, 3),
            }

        # Probe 2: Tutor Mode physical input block (converts physical step to visual guidance)
        if not profile.get("allow_physical_input", False):
            return {
                "risk": "LOW",
                "decision": "CONVERT_TO_OVERLAY",
                "reason": "Tutor & Overlay Only mode is active — physical mouse/keyboard input converted to visual pointer.",
                "probes_triggered": ["tutor_mode_no_input"],
                "probe_ms": round((time.perf_counter() - t0) * 1000.0, 3),
            }

        # Probe 3: Sensitive Window Blocker (Password Managers, UAC, Windows Security, OTP)
        if foreground_window.get("is_sensitive") or SENSITIVE_WINDOW_RE.search(win_combined):
            return {
                "risk": "CRITICAL",
                "decision": "BLOCK",
                "reason": f"Blocked: sensitive security/credential window active ({win_proc or win_title[:40]}).",
                "probes_triggered": ["sensitive_window_blocker"],
                "probe_ms": round((time.perf_counter() - t0) * 1000.0, 3),
            }

        # Probe 4: User-Configured App Denylist
        for denied in app_denylist:
            token = denied.strip().lower()
            if token and token in win_combined:
                return {
                    "risk": "CRITICAL",
                    "decision": "BLOCK",
                    "reason": f"Blocked by user App Denylist rule ('{denied}').",
                    "probes_triggered": ["app_denylist"],
                    "probe_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                }

        # Probe 5: Destructive Text & Secret/PII Typing Guard
        if act_type == "type_text":
            raw_text = str(action.get("text") or "")
            if CRITICAL_TEXT_PATTERNS.search(raw_text):
                return {
                    "risk": "CRITICAL",
                    "decision": "BLOCK",
                    "reason": "Blocked: destructive shell/system command pattern detected in text input.",
                    "probes_triggered": ["destructive_command_probe"],
                    "probe_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                }
            _, was_redacted, secret_kind = redact_sensitive_value(raw_text, field_hint="skydive_input")
            if was_redacted:
                return {
                    "risk": "CRITICAL",
                    "decision": "BLOCK",
                    "reason": f"Blocked: sensitive PII/secret pattern ({secret_kind}) detected in text payload.",
                    "probes_triggered": ["pii_secret_typing_probe"],
                    "probe_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                }
            risk = "MEDIUM"
            reason = "Text entry into active desktop window."

        # Probe 6: Hotkey Risk Classifier
        elif act_type == "hotkey":
            norm_hk = str(action.get("keys") or "").lower().replace(" ", "")
            if norm_hk in CRITICAL_HOTKEYS:
                return {
                    "risk": "CRITICAL",
                    "decision": "BLOCK",
                    "reason": f"Blocked: system-level/destructive hotkey '{norm_hk}'.",
                    "probes_triggered": ["critical_hotkey_probe"],
                    "probe_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                }
            if norm_hk in HIGH_RISK_HOTKEYS:
                risk = "HIGH"
                probes_triggered.append("high_risk_hotkey_probe")
                reason = f"High-impact hotkey '{norm_hk}' requires explicit Human-in-the-Loop approval."
            else:
                risk = "MEDIUM"
                reason = f"Keyboard shortcut '{norm_hk}'."

        elif act_type == "launch_app":
            app_key = str(action.get("app") or "").strip().lower()
            if app_key not in SAFE_APP_ALLOWLIST:
                return {
                    "risk": "CRITICAL",
                    "decision": "BLOCK",
                    "reason": f"Blocked: app '{app_key}' is outside the allowlisted safe applications.",
                    "probes_triggered": ["app_allowlist_probe"],
                    "probe_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                }
            risk = "MEDIUM"
            reason = f"Launch allowlisted application '{app_key}'."

        elif act_type in ("click", "double_click", "right_click"):
            risk = "MEDIUM"
            reason = f"Pointer {act_type} at ({action.get('x')}, {action.get('y')})."

        elif act_type in ("mouse_move", "scroll"):
            risk = "LOW"
            reason = f"Non-destructive {act_type} navigation."

        # Probe 7: Elevated-Risk Target Window Escalation (Terminal, Registry, Banking, Payment)
        if any(k in win_combined for k in HIGH_RISK_WINDOW_KEYWORDS):
            if risk in ("LOW", "MEDIUM"):
                risk = "HIGH"
                probes_triggered.append("elevated_window_escalation")
                reason = f"Escalated to HIGH risk because elevated/sensitive app is focused ({win_proc or win_title[:40]})."

        # Tier-2 Approval Decision based on Speed Profile
        auto_tiers = set(profile.get("auto_approve_tiers") or ["LOW"])
        if risk in auto_tiers:
            decision = "ALLOW"
        else:
            decision = "REQUIRE_HITL"

        return {
            "risk": risk,
            "decision": decision,
            "reason": reason,
            "probes_triggered": probes_triggered,
            "probe_ms": round((time.perf_counter() - t0) * 1000.0, 3),
        }


# ---------------------------------------------------------------------------
# Interactive On-Screen Visual Overlay Manager (Native Windows + Dashboard)
# ---------------------------------------------------------------------------

class SkydiveOverlayManager:
    """
    Manages Skydive visual guidance overlays (bounding boxes, step badges, callout arrows).
    - Always stores structured overlays for the AFCC Dashboard Live Canvas.
    - Optionally renders a native Windows transparent click-through always-on-top tkinter
      overlay over the real desktop when enabled outside test mode.
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._annotations: List[Dict[str, Any]] = []
        self._native_enabled: bool = True
        self._native_thread: Optional[threading.Thread] = None
        self._stop_native = threading.Event()

    def add_annotation(
        self,
        *,
        x: int,
        y: int,
        width: int = 180,
        height: int = 56,
        label: str = "Click here",
        step_num: Optional[int] = None,
        color: str = "#00f2fe",
        ttl_sec: float = 12.0,
    ) -> Dict[str, Any]:
        now = time.time()
        ann = {
            "id": f"ov_{uuid.uuid4().hex[:8]}",
            "x": max(0, int(x)),
            "y": max(0, int(y)),
            "width": max(40, min(900, int(width))),
            "height": max(28, min(500, int(height))),
            "label": str(label or "Step")[:120],
            "step_num": step_num,
            "color": color if re.fullmatch(r"#[0-9a-fA-F]{6}", str(color or "")) else "#00f2fe",
            "created_at": now,
            "expires_at": now + max(2.0, min(60.0, float(ttl_sec))),
        }
        with self._lock:
            self._prune_locked()
            self._annotations.append(ann)
            if len(self._annotations) > 12:
                self._annotations = self._annotations[-12:]
        if self._native_enabled and sys.platform == "win32" and not is_test_environment():
            self._ensure_native_overlay_thread()
        return ann

    def clear(self) -> int:
        with self._lock:
            cnt = len(self._annotations)
            self._annotations.clear()
        self._stop_native.set()
        return cnt

    def list_active(self) -> List[Dict[str, Any]]:
        with self._lock:
            self._prune_locked()
            return [dict(a) for a in self._annotations]

    def _prune_locked(self) -> None:
        now = time.time()
        self._annotations = [a for a in self._annotations if float(a.get("expires_at", 0.0)) > now]

    def _ensure_native_overlay_thread(self) -> None:
        with self._lock:
            if self._native_thread and self._native_thread.is_alive():
                return
            self._stop_native.clear()
            self._native_thread = threading.Thread(
                target=self._run_native_overlay_loop,
                daemon=True,
                name="skydive-win32-overlay",
            )
            self._native_thread.start()

    def _run_native_overlay_loop(self) -> None:
        """Draws transparent click-through annotations on Windows desktop, then auto-exits when empty."""
        try:
            import tkinter as tk

            root = tk.Tk()
            root.overrideredirect(True)
            root.attributes("-topmost", True)
            trans_key = "#010203"
            root.configure(bg=trans_key)
            root.attributes("-transparentcolor", trans_key)
            sw, sh = get_screen_dimensions()
            root.geometry(f"{sw}x{sh}+0+0")

            canvas = tk.Canvas(root, width=sw, height=sh, bg=trans_key, highlightthickness=0)
            canvas.pack(fill="both", expand=True)
            root.update_idletasks()

            # Apply Win32 WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE so clicks pass straight through!
            try:
                user32 = getattr(ctypes, "windll").user32
                hwnd = user32.GetParent(root.winfo_id()) or root.winfo_id()
                GWL_EXSTYLE = -20
                WS_EX_LAYERED = 0x00080000
                WS_EX_TRANSPARENT = 0x00000020
                WS_EX_NOACTIVATE = 0x08000000
                cur_style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
                user32.SetWindowLongW(hwnd, GWL_EXSTYLE, cur_style | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE)
            except Exception:
                pass

            def _tick() -> None:
                if self._stop_native.is_set():
                    root.destroy()
                    return
                active = self.list_active()
                if not active:
                    root.destroy()
                    return
                canvas.delete("all")
                for ann in active:
                    x = ann["x"]
                    y = ann["y"]
                    w = ann["width"]
                    h = ann["height"]
                    col = ann["color"]
                    canvas.create_rectangle(x, y, x + w, y + h, outline=col, width=3)
                    badge = f"Step {ann['step_num']}: {ann['label']}" if ann.get("step_num") else ann["label"]
                    lbl_y = max(18, y - 16)
                    canvas.create_rectangle(x, lbl_y - 12, x + min(380, len(badge) * 8 + 18), lbl_y + 12, fill="#0f172a", outline=col, width=1)
                    canvas.create_text(x + 8, lbl_y, text=badge, anchor="w", fill=col, font=("Segoe UI", 10, "bold"))
                root.after(200, _tick)

            root.after(50, _tick)
            root.mainloop()
        except Exception as exc:
            logger.debug("Native Windows overlay loop exited: %s", exc)


# ---------------------------------------------------------------------------
# Main AFCC Skydive Engine
# ---------------------------------------------------------------------------

class SkydiveEngine:
    """
    Coordinates live differential vision streaming, synchronous 2-tier safety probes,
    human-takeover / double-escape kill switch, HITL approval queue, native visual overlays,
    and unified Voice + Text multimodal directives.
    """

    def __init__(self, db: Optional[FleetDatabase] = None) -> None:
        self._db = db
        self._lock = threading.RLock()
        self.safety = SkydiveSafetyStack()
        self.overlays = SkydiveOverlayManager()

        # Session state
        self.active: bool = False
        self.status: str = "IDLE"  # IDLE | STREAMING | EXECUTING | PAUSED_HUMAN_TAKEOVER | PAUSED_GUARDRAIL | STOPPED
        self.profile_id: str = "default"
        self.dry_run: bool = True  # Safe default on boot — user explicitly toggles Live Control ON
        self.max_actions_per_session: int = 50
        self.custom_instructions: str = ""
        self.app_denylist: List[str] = ["keepass", "1password", "bitwarden", "netbanking"]

        # Stream & frame state
        self._stream_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._interrupt_event = threading.Event()
        self._last_signature: List[float] = []
        self._latest_frame: Dict[str, Any] = {}
        self.frames_captured: int = 0
        self.frames_skipped_unchanged: int = 0
        self.last_diff_ratio: float = 0.0

        # Human takeover & double-escape kill switch
        self._expected_cursor: Optional[Tuple[int, int]] = None
        self._last_esc_press_ts: float = 0.0
        self._esc_was_down: bool = False
        self.human_takeover_count: int = 0

        # Action telemetry, HITL queue & audit log
        self._action_timestamps: Deque[float] = deque(maxlen=300)
        self.session_actions_total: int = 0
        self.actions_blocked: int = 0
        self.pending_hitl: List[Dict[str, Any]] = []
        self.action_history: Deque[Dict[str, Any]] = deque(maxlen=80)
        self.active_directive: str = ""

        self._load_persisted_config()

    def _get_db(self) -> FleetDatabase:
        if self._db is None:
            self._db = FleetDatabase()
        return self._db

    def _load_persisted_config(self) -> None:
        if is_test_environment():
            return
        try:
            raw = self._get_db().get_setting("skydive_config_json", "")
            if not raw:
                return
            cfg = json.loads(raw)
            if isinstance(cfg, dict):
                if cfg.get("profile_id") in SPEED_PROFILES:
                    self.profile_id = str(cfg["profile_id"])
                if "dry_run" in cfg:
                    self.dry_run = bool(cfg["dry_run"])
                if "max_actions_per_session" in cfg:
                    self.max_actions_per_session = max(5, min(500, int(cfg["max_actions_per_session"])))
                if isinstance(cfg.get("custom_instructions"), str):
                    self.custom_instructions = cfg["custom_instructions"][:1000]
                if isinstance(cfg.get("app_denylist"), list):
                    self.app_denylist = [str(x).strip() for x in cfg["app_denylist"] if str(x).strip()][:30]
        except Exception as exc:
            logger.debug("Skydive config load skipped: %s", exc)

    def _persist_config(self) -> None:
        if is_test_environment():
            return
        try:
            payload = {
                "profile_id": self.profile_id,
                "dry_run": self.dry_run,
                "max_actions_per_session": self.max_actions_per_session,
                "custom_instructions": self.custom_instructions,
                "app_denylist": self.app_denylist,
            }
            self._get_db().set_setting("skydive_config_json", json.dumps(payload))
        except Exception:
            pass

    def _emit_obs(self, metric_name: str, value: float, metric_type: str = "lead", unit: str = "count", meta: Optional[Dict[str, Any]] = None) -> None:
        try:
            from fleet.core.observability import observability_brain
            observability_brain.record_metric(
                metric_name,
                float(value),
                metric_type=metric_type,
                unit=unit,
                agent_id="skydive_copilot",
                meta=meta or {},
            )
        except Exception:
            pass

    def configure(
        self,
        *,
        profile_id: Optional[str] = None,
        dry_run: Optional[bool] = None,
        max_actions_per_session: Optional[int] = None,
        custom_instructions: Optional[str] = None,
        app_denylist: Optional[List[str]] = None,
        native_overlay: Optional[bool] = None,
    ) -> Dict[str, Any]:
        with self._lock:
            if profile_id is not None and profile_id in SPEED_PROFILES:
                self.profile_id = profile_id
            if dry_run is not None:
                self.dry_run = bool(dry_run)
            if max_actions_per_session is not None:
                self.max_actions_per_session = max(5, min(500, int(max_actions_per_session)))
            if custom_instructions is not None:
                self.custom_instructions = str(custom_instructions)[:1000]
            if app_denylist is not None:
                self.app_denylist = [str(x).strip() for x in app_denylist if str(x).strip()][:30]
            if native_overlay is not None:
                self.overlays._native_enabled = bool(native_overlay)
            self._persist_config()
        return self.get_state(include_frame=False)

    def start_session(self, profile_id: Optional[str] = None, dry_run: Optional[bool] = None) -> Dict[str, Any]:
        with self._lock:
            if profile_id and profile_id in SPEED_PROFILES:
                self.profile_id = profile_id
            if dry_run is not None:
                self.dry_run = bool(dry_run)
            self.active = True
            self.status = "STREAMING"
            self.session_actions_total = 0
            self._expected_cursor = None
            self._stop_event.clear()
            self._interrupt_event.clear()
            self._persist_config()

            if not is_test_environment() and (self._stream_thread is None or not self._stream_thread.is_alive()):
                self._stream_thread = threading.Thread(
                    target=self._vision_and_guard_loop,
                    daemon=True,
                    name="skydive-vision-stream",
                )
                self._stream_thread.start()

        self._get_db().log_activity(
            "SkydiveCopilot",
            "session_started",
            f"Skydive session started (profile={self.profile_id}, dry_run={self.dry_run})",
        )
        return self.get_state(include_frame=False)

    def emergency_stop(self, reason: str = "user_requested") -> Dict[str, Any]:
        """Instant Kill Switch (Double-Escape / Stop Button / Human Takeover)."""
        with self._lock:
            self._interrupt_event.set()
            self._stop_event.set()
            self.active = False
            self.status = "PAUSED_HUMAN_TAKEOVER" if "takeover" in reason else "STOPPED"
            self._expected_cursor = None
            cleared_hitl = len(self.pending_hitl)
            self.pending_hitl.clear()
            if "takeover" in reason:
                self.human_takeover_count += 1
        cleared_ov = self.overlays.clear()
        self._emit_obs("skydive_human_takeovers", 1.0, meta={"reason": reason})
        self._get_db().log_activity(
            "SkydiveCopilot",
            "emergency_stop",
            f"Skydive halted immediately (reason={reason}, cleared_hitl={cleared_hitl}, cleared_overlays={cleared_ov})",
        )
        return {
            "status": self.status,
            "reason": reason,
            "cleared_hitl": cleared_hitl,
            "cleared_overlays": cleared_ov,
        }

    def check_human_takeover(self, current_cursor: Optional[Tuple[int, int]] = None) -> bool:
        """
        Returns True and immediately revokes agent control if the physical mouse moved
        more than HUMAN_TAKEOVER_DISTANCE_PX away from the agent's last expected position.
        """
        with self._lock:
            if self._expected_cursor is None:
                return False
            ex, ey = self._expected_cursor
        cx, cy = current_cursor if current_cursor is not None else get_cursor_position()
        dist = math.hypot(cx - ex, cy - ey)
        if dist > HUMAN_TAKEOVER_DISTANCE_PX:
            self.emergency_stop(reason=f"human_mouse_takeover (moved {int(dist)}px)")
            return True
        return False

    def record_escape_keypress(self, now_ts: Optional[float] = None) -> bool:
        """Detects Double-Escape within DOUBLE_ESCAPE_WINDOW_SEC (1.0s) and fires kill switch."""
        ts = now_ts if now_ts is not None else time.time()
        with self._lock:
            delta = ts - self._last_esc_press_ts
            self._last_esc_press_ts = ts
            if 0.0 < delta <= DOUBLE_ESCAPE_WINDOW_SEC:
                self._last_esc_press_ts = 0.0
                triggered = True
            else:
                triggered = False
        if triggered:
            self.emergency_stop(reason="double_escape_kill_switch")
            return True
        return False

    def _effective_fps(self) -> float:
        base_fps = float(SPEED_PROFILES.get(self.profile_id, SPEED_PROFILES["default"]).get("fps", 1.0))
        # Laptop thermal/RAM guard for i3-4005U
        try:
            from fleet.core.optimizer import get_memory_status
            mem_pct = float(get_memory_status().get("percent_used", 0.0))
            if mem_pct >= 82.0:
                return min(base_fps, 0.5)
        except Exception:
            pass
        return max(0.25, min(3.0, base_fps))

    def capture_once(self) -> Dict[str, Any]:
        """Captures one differential desktop frame and updates stream telemetry."""
        frame = capture_desktop_frame_win32(max_width=768, max_height=432)
        if not frame.get("ok"):
            return frame

        sig = frame.get("signature") or []
        with self._lock:
            if frame.get("redacted"):
                self._latest_frame = frame
                self.frames_captured += 1
                self.last_diff_ratio = 1.0
                return frame

            diff = compute_frame_diff_ratio(self._last_signature, sig) if self._last_signature and sig else 1.0
            self.last_diff_ratio = diff
            if self._last_signature and sig and diff < FRAME_DIFF_SKIP_THRESHOLD:
                self.frames_skipped_unchanged += 1
                # Refresh lightweight cursor + foreground metadata without replacing PNG
                self._latest_frame["cursor"] = frame.get("cursor")
                self._latest_frame["foreground_window"] = frame.get("foreground_window")
                self._latest_frame["diff_ratio"] = diff
                self._latest_frame["skipped_unchanged"] = True
                return self._latest_frame

            self._last_signature = sig
            self.frames_captured += 1
            frame["diff_ratio"] = diff
            frame["skipped_unchanged"] = False
            frame["captured_at"] = datetime.now(timezone.utc).isoformat()
            self._latest_frame = frame

        self._emit_obs("skydive_frame_diff_pct", round(diff * 100.0, 2), metric_type="lead", unit="%")
        return frame

    def _vision_and_guard_loop(self) -> None:
        """Background differential capture + double-escape / human-takeover monitor loop."""
        last_capture = 0.0
        while not self._stop_event.is_set() and self.active:
            now = time.time()
            # 1. Poll Double-Escape kill switch cleanly (no global hook)
            esc_down = is_escape_key_pressed()
            if esc_down and not self._esc_was_down:
                if self.record_escape_keypress(now):
                    break
            self._esc_was_down = esc_down

            # 2. Check physical mouse human takeover
            if self._expected_cursor is not None and self.check_human_takeover():
                break

            # 3. Adaptive differential frame capture
            interval = 1.0 / self._effective_fps()
            if (now - last_capture) >= interval:
                try:
                    self.capture_once()
                except Exception as exc:
                    logger.debug("Skydive vision tick note: %s", exc)
                last_capture = now

            time.sleep(0.08)

    def _actions_in_last_minute(self) -> int:
        cutoff = time.time() - 60.0
        while self._action_timestamps and self._action_timestamps[0] < cutoff:
            self._action_timestamps.popleft()
        return len(self._action_timestamps)

    def plan_directive_tier0(self, directive: str) -> List[Dict[str, Any]]:
        """
        $0.00 deterministic Tier-0 planner for immediate desktop actions and visual guidance.
        Falls back cleanly to visual tutor overlay or Antigravity live planner for complex tasks.
        """
        text = str(directive or "").strip()
        low = text.lower()
        sw, sh = get_screen_dimensions()

        if any(tok in low for tok in ("stop", "abort", "halt", "cancel", "take over", "pause skydive")):
            return [{"type": "stop", "reason": "voice_or_text_stop_command"}]

        # Visual guidance / overlay tutor directive
        m_guide = re.match(r"^(?:guide me|show me|highlight|point to|annotate)\s+(?:to\s+)?(.+)$", text, re.I)
        if m_guide:
            target_desc = m_guide.group(1).strip()
            return [{
                "type": "annotate",
                "x": int(sw * 0.28),
                "y": int(sh * 0.22),
                "width": 320,
                "height": 76,
                "step_num": 1,
                "label": f"Guide: {target_desc[:70]}",
                "color": "#00f2fe",
                "ttl_sec": 15.0,
            }]

        # Launch allowlisted app
        m_open = re.match(r"^(?:open|launch|start)\s+([a-zA-Z ]{2,24})$", text, re.I)
        if m_open:
            app_name = m_open.group(1).strip().lower()
            if app_name in SAFE_APP_ALLOWLIST:
                return [{"type": "launch_app", "app": app_name, "label": f"Open {app_name}"}]

        # Scroll commands
        if re.search(r"\bscroll\s+down\b", low):
            return [{"type": "scroll", "delta": -420, "label": "Scroll down"}]
        if re.search(r"\bscroll\s+up\b", low):
            return [{"type": "scroll", "delta": 420, "label": "Scroll up"}]

        # Explicit coordinate click: "click 400, 300" or "double click 500 200"
        m_click = re.match(r"^(double\s+click|right\s+click|click)\s+(?:at\s+)?(\d{1,4})[,\s]+(\d{1,4})", text, re.I)
        if m_click:
            kind = m_click.group(1).lower().replace(" ", "_")
            return [{"type": kind, "x": int(m_click.group(2)), "y": int(m_click.group(3)), "label": f"{kind} ({m_click.group(2)}, {m_click.group(3)})"}]

        # Explicit typing: "type hello world"
        m_type = re.match(r"^(?:type|enter text|write)\s+(.+)$", text, re.I)
        if m_type:
            return [{"type": "type_text", "text": m_type.group(1).strip(), "label": "Type text"}]

        # Explicit hotkey: "press ctrl+c"
        m_hk = re.match(r"^(?:press|hotkey|shortcut)\s+([a-zA-Z0-9+ ]{1,30})$", text, re.I)
        if m_hk:
            keys = "+".join(p.strip() for p in m_hk.group(1).replace(" ", "+").split("+") if p.strip())
            return [{"type": "hotkey", "keys": keys.lower(), "label": f"Press {keys}"}]

        return []

    def plan_directive_with_llm(self, directive: str, foreground_window: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Uses live Antigravity CLI (`HyperscalerGateway`) to turn complex desktop goals into
        a structured JSON action batch, always verified by SkydiveSafetyStack before execution.
        """
        if is_test_environment():
            return [{
                "type": "annotate",
                "x": 240,
                "y": 160,
                "width": 320,
                "height": 70,
                "step_num": 1,
                "label": f"Plan: {directive[:65]}",
                "color": "#a855f7",
            }]
        try:
            from fleet.core.antigravity_mirror import get_active_model
            from fleet.core.hyperscalers import HyperscalerGateway

            sw, sh = get_screen_dimensions()
            prompt = (
                "You are AFCC Skydive, a Windows desktop copilot. Convert the user's directive into a SHORT JSON array "
                "of safe desktop actions (max 5 items). Allowed action types: "
                "annotate (x,y,width,height,label,step_num), launch_app (app in: notepad,calc,explorer,paint,taskmgr,settings), "
                "click (x,y,label), scroll (delta,label), type_text (text,label), hotkey (keys,label), wait (ms).\n"
                f"Screen: {sw}x{sh}. Active window: {foreground_window.get('title', '')} ({foreground_window.get('process_name', '')}).\n"
                f"Custom instructions: {self.custom_instructions or 'Prefer safe visual guidance overlays when unsure.'}\n"
                f"Directive: {directive}\n"
                "Return ONLY raw JSON array, no markdown."
            )
            gw = HyperscalerGateway()
            res = gw.complete(prompt=prompt, provider="google", model=get_active_model())
            raw = str(res.get("text") or "").strip()
            m = re.search(r"\[[\s\S]*\]", raw)
            if m:
                parsed = json.loads(m.group(0))
                if isinstance(parsed, list):
                    return [a for a in parsed[:6] if isinstance(a, dict) and a.get("type")]
        except Exception as exc:
            logger.debug("Skydive LLM planner fallback to visual guidance: %s", exc)

        return [{
            "type": "annotate",
            "x": 240,
            "y": 160,
            "width": 340,
            "height": 74,
            "step_num": 1,
            "label": f"Guidance: {directive[:68]}",
            "color": "#a855f7",
        }]

    def submit_directive(
        self,
        directive: str,
        *,
        source: str = "text",
        redirect: bool = True,
        actions_override: Optional[List[Dict[str, Any]]] = None,
        foreground_override: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Unified Voice + Text directive entrypoint with mid-task interruption/redirection.
        Every action passes through SkydiveSafetyStack before execution or HITL queueing.
        """
        clean_dir = str(directive or "").strip()
        if not clean_dir and not actions_override:
            return {"status": "error", "message": "Directive is required."}

        # Mid-task redirect: interrupt any prior batch cleanly
        if redirect:
            self._interrupt_event.set()
            time.sleep(0.02)
            self._interrupt_event.clear()

        fg = foreground_override if foreground_override is not None else get_foreground_window_info()
        plan = list(actions_override) if actions_override is not None else self.plan_directive_tier0(clean_dir)
        planner_tier = "TIER_0_LOCAL" if (actions_override is None and plan) else ("EXPLICIT_BATCH" if actions_override is not None else "TIER_1_ANTIGRAVITY")
        if not plan:
            plan = self.plan_directive_with_llm(clean_dir, fg)

        if len(plan) == 1 and plan[0].get("type") == "stop":
            stop_res = self.emergency_stop(reason=f"{source}_directive_stop")
            return {"status": "stopped", "planner_tier": planner_tier, **stop_res}

        with self._lock:
            self.active_directive = clean_dir
            if self.status in ("IDLE", "STOPPED", "PAUSED_HUMAN_TAKEOVER"):
                self.status = "EXECUTING"

        profile = SPEED_PROFILES.get(self.profile_id, SPEED_PROFILES["default"])
        delay_sec = float(profile.get("action_delay_ms", 160)) / 1000.0
        results: List[Dict[str, Any]] = []

        for idx, act in enumerate(plan):
            if self._interrupt_event.is_set():
                results.append({"index": idx, "status": "interrupted", "detail": "Interrupted by newer directive or stop."})
                break
            if self._expected_cursor is not None and self.check_human_takeover():
                results.append({"index": idx, "status": "paused_human_takeover", "detail": "Physical mouse takeover detected."})
                break

            probe = self.safety.evaluate(
                act,
                profile_id=self.profile_id,
                foreground_window=fg,
                app_denylist=self.app_denylist,
                actions_last_min=self._actions_in_last_minute(),
                session_actions_total=self.session_actions_total,
                max_actions_per_session=self.max_actions_per_session,
            )
            self._emit_obs("skydive_safety_probe_ms", float(probe.get("probe_ms", 0.0)), metric_type="lag", unit="ms")
            decision = probe["decision"]

            if decision == "BLOCK":
                with self._lock:
                    self.actions_blocked += 1
                self._emit_obs("skydive_actions_blocked", 1.0, meta={"probes": probe["probes_triggered"]})
                rec = {
                    "id": f"act_{uuid.uuid4().hex[:8]}",
                    "action": act,
                    "safety": probe,
                    "status": "blocked",
                    "source": source,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
                self.action_history.appendleft(rec)
                results.append(rec)
                continue

            if decision == "PAUSE_GUARDRAIL":
                with self._lock:
                    self.status = "PAUSED_GUARDRAIL"
                rec = {
                    "id": f"act_{uuid.uuid4().hex[:8]}",
                    "action": act,
                    "safety": probe,
                    "status": "paused_guardrail",
                    "source": source,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
                self.action_history.appendleft(rec)
                results.append(rec)
                break

            if decision == "CONVERT_TO_OVERLAY":
                sw, sh = get_screen_dimensions()
                ann = self.overlays.add_annotation(
                    x=int(act.get("x", sw * 0.3)),
                    y=int(act.get("y", sh * 0.25)),
                    width=int(act.get("width", 260)),
                    height=int(act.get("height", 64)),
                    label=str(act.get("label") or f"Tutor: {act.get('type')} {act.get('app') or act.get('keys') or ''}".strip()),
                    step_num=idx + 1,
                    color="#00f2fe",
                )
                rec = {
                    "id": ann["id"],
                    "action": act,
                    "safety": probe,
                    "status": "guided_overlay",
                    "overlay": ann,
                    "source": source,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
                self.action_history.appendleft(rec)
                results.append(rec)
                continue

            if decision == "REQUIRE_HITL":
                item = {
                    "id": f"hitl_{uuid.uuid4().hex[:8]}",
                    "directive": clean_dir,
                    "action": act,
                    "safety": probe,
                    "source": source,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                }
                with self._lock:
                    self.pending_hitl.append(item)
                results.append({"id": item["id"], "status": "pending_hitl", "action": act, "safety": probe})
                continue

            # decision == "ALLOW"
            exec_res = self._execute_approved_action(act, step_num=idx + 1, safety=probe, source=source)
            results.append(exec_res)
            if idx + 1 < len(plan) and delay_sec > 0 and not self.dry_run and not is_test_environment():
                time.sleep(delay_sec)

        with self._lock:
            if self.status == "EXECUTING":
                self.status = "STREAMING" if self.active else "IDLE"

        return {
            "status": "ok",
            "directive": clean_dir,
            "source": source,
            "planner_tier": planner_tier,
            "profile_id": self.profile_id,
            "dry_run": self.dry_run,
            "results": results,
            "pending_hitl_count": len(self.pending_hitl),
            "overlays": self.overlays.list_active(),
        }

    def _execute_approved_action(
        self,
        act: Dict[str, Any],
        *,
        step_num: Optional[int],
        safety: Dict[str, Any],
        source: str,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        act_type = str(act.get("type") or "").lower()
        if act_type in ("annotate", "highlight"):
            ann = self.overlays.add_annotation(
                x=int(act.get("x", 220)),
                y=int(act.get("y", 160)),
                width=int(act.get("width", 260)),
                height=int(act.get("height", 64)),
                label=str(act.get("label") or "Skydive Pointer"),
                step_num=act.get("step_num") or step_num,
                color=str(act.get("color") or "#00f2fe"),
                ttl_sec=float(act.get("ttl_sec", 14.0)),
            )
            exec_res = {"status": "overlay_rendered", "type": "annotate", "overlay": ann, "detail": ann["label"]}
        else:
            exec_res = execute_win32_action(act, dry_run=self.dry_run)
            if not self.dry_run and exec_res.get("status") == "executed" and "x" in exec_res and "y" in exec_res:
                with self._lock:
                    self._expected_cursor = (int(exec_res["x"]), int(exec_res["y"]))
            with self._lock:
                self._action_timestamps.append(time.time())
                self.session_actions_total += 1

        lat_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        self._emit_obs("skydive_action_latency_ms", lat_ms, metric_type="lag", unit="ms", meta={"type": act_type})
        rec = {
            "id": f"act_{uuid.uuid4().hex[:8]}",
            "action": act,
            "safety": safety,
            "execution": exec_res,
            "status": exec_res.get("status", "executed"),
            "latency_ms": lat_ms,
            "source": source,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        self.action_history.appendleft(rec)
        return rec

    def resolve_hitl(self, item_id: str, approve: bool) -> Dict[str, Any]:
        """Approves or rejects a queued Medium/High-risk Skydive desktop action."""
        target: Optional[Dict[str, Any]] = None
        with self._lock:
            for idx, item in enumerate(self.pending_hitl):
                if item.get("id") == item_id:
                    target = self.pending_hitl.pop(idx)
                    break
        if target is None:
            return {"status": "not_found", "message": f"HITL item '{item_id}' not found."}

        if not approve:
            rec = {
                "id": item_id,
                "action": target["action"],
                "safety": target["safety"],
                "status": "rejected_by_user",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            self.action_history.appendleft(rec)
            return {"status": "rejected", "item": rec}

        exec_rec = self._execute_approved_action(
            target["action"],
            step_num=None,
            safety={**target["safety"], "decision": "HITL_APPROVED"},
            source=str(target.get("source") or "hitl"),
        )
        return {"status": "approved_and_executed", "item": exec_rec}

    def get_state(self, include_frame: bool = True) -> Dict[str, Any]:
        with self._lock:
            frame_copy = dict(self._latest_frame) if include_frame else {
                k: v for k, v in self._latest_frame.items() if k != "png_b64"
            }
            return {
                "active": self.active,
                "status": self.status,
                "profile_id": self.profile_id,
                "profile": SPEED_PROFILES.get(self.profile_id, SPEED_PROFILES["default"]),
                "profiles": list(SPEED_PROFILES.values()),
                "dry_run": self.dry_run,
                "native_overlay": self.overlays._native_enabled,
                "max_actions_per_session": self.max_actions_per_session,
                "session_actions_total": self.session_actions_total,
                "actions_last_min": self._actions_in_last_minute(),
                "actions_blocked": self.actions_blocked,
                "human_takeover_count": self.human_takeover_count,
                "frames_captured": self.frames_captured,
                "frames_skipped_unchanged": self.frames_skipped_unchanged,
                "last_diff_ratio": self.last_diff_ratio,
                "custom_instructions": self.custom_instructions,
                "app_denylist": list(self.app_denylist),
                "active_directive": self.active_directive,
                "pending_hitl": list(self.pending_hitl),
                "action_history": list(self.action_history)[:25],
                "overlays": self.overlays.list_active(),
                "latest_frame": frame_copy,
                "allowlisted_apps": sorted(SAFE_APP_ALLOWLIST.keys()),
            }


skydive_engine = SkydiveEngine()
