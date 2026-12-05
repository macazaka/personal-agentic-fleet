"""
Automated Daily Snapshot Backup & Corruption Recovery Engine for Personal Agentic Fleet.
Performs non-blocking online SQLite backups with SHA-256 integrity verification.
"""

import hashlib
import json
import os
import shutil
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from fleet.config import DATA_DIR, DB_MIRROR_PATH, DB_PATH

BACKUPS_DIR = DATA_DIR / "backups"


def perform_database_backup(
    source_db_path: Path = DB_PATH,
    backup_dir: Path = BACKUPS_DIR,
    max_retained: int = 7
) -> Dict[str, Any]:
    """
    Performs a consistent online SQLite backup using the standard sqlite3.backup API.
    Computes SHA-256 digest, checks integrity, and prunes older backups.
    """
    source_path = Path(source_db_path).resolve()
    target_dir = Path(backup_dir).resolve()
    target_dir.mkdir(parents=True, exist_ok=True)

    if not source_path.is_file():
        return {
            "status": "skipped",
            "message": f"Source database '{source_path}' does not exist yet.",
            "timestamp": datetime.now().isoformat(),
        }

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_filename = f"fleet_backup_{timestamp}.db"
    backup_path = target_dir / backup_filename

    # Execute SQLite online backup
    start_time = time.time()
    source_conn = sqlite3.connect(str(source_path), timeout=15.0)
    target_conn = sqlite3.connect(str(backup_path), timeout=15.0)

    try:
        with target_conn:
            source_conn.backup(target_conn, pages=100)
    finally:
        source_conn.close()
        target_conn.close()

    duration_ms = round((time.time() - start_time) * 1000, 2)

    # Compute cryptographic SHA-256 digest
    sha256 = hashlib.sha256()
    with open(backup_path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            if isinstance(chunk, bytes):
                sha256.update(chunk)
    digest = sha256.hexdigest()

    # Append to checksums manifest
    checksum_file = target_dir / "checksums.sha256"
    with open(checksum_file, "a", encoding="utf-8") as f:
        f.write(f"{digest}  {backup_filename}\n")

    # Verify backup integrity
    integrity_ok = verify_backup_integrity(backup_path)

    # Automatic FIFO pruning: keep latest `max_retained` backups
    pruned_count = prune_old_backups(target_dir, max_retained=max_retained)

    return {
        "status": "success" if integrity_ok else "warn",
        "backup_file": str(backup_path),
        "filename": backup_filename,
        "size_bytes": backup_path.stat().st_size,
        "sha256": digest,
        "integrity_verified": integrity_ok,
        "duration_ms": duration_ms,
        "pruned_backups": pruned_count,
        "timestamp": datetime.now().isoformat(),
    }


def verify_backup_integrity(backup_path: Path) -> bool:
    """Runs PRAGMA quick_check on backup database to verify zero corruption."""
    try:
        conn = sqlite3.connect(str(backup_path))
        cursor = conn.cursor()
        cursor.execute("PRAGMA quick_check")
        res = cursor.fetchone()
        conn.close()
        return bool(res and res[0] == "ok")
    except Exception:
        return False


def prune_old_backups(backup_dir: Path = BACKUPS_DIR, max_retained: int = 7) -> int:
    """Removes oldest backups beyond the retention ceiling."""
    if not backup_dir.is_dir():
        return 0

    backups = sorted(
        [f for f in backup_dir.glob("fleet_backup_*.db") if f.is_file()],
        key=lambda p: p.stat().st_mtime,
        reverse=True
    )

    pruned = 0
    if len(backups) > max_retained:
        for old_backup in backups[max_retained:]:
            try:
                old_backup.unlink()
                pruned += 1
            except Exception:
                pass

    return pruned


def list_backups(backup_dir: Path = BACKUPS_DIR) -> List[Dict[str, Any]]:
    """Returns metadata for all available backups."""
    if not backup_dir.is_dir():
        return []

    backups = sorted(
        [f for f in backup_dir.glob("fleet_backup_*.db") if f.is_file()],
        key=lambda p: p.stat().st_mtime,
        reverse=True
    )

    items = []
    for b in backups:
        items.append({
            "filename": b.name,
            "path": str(b),
            "size_bytes": b.stat().st_size,
            "created_at": datetime.fromtimestamp(b.stat().st_mtime).isoformat(),
        })
    return items


def sync_database_to_mirror(
    source_db_path: Optional[Path] = None,
    mirror_db_path: Optional[Path] = None,
    checkpoint_mode: str = "PASSIVE",
    sync_wal_snapshot: bool = True,
) -> Dict[str, Any]:
    """
    Safely checkpoints the live local SSD SQLite WAL database (e.g., C:\\...) and atomically
    syncs a consistent, integrity-verified copy (incorporating all committed WAL transactions)
    plus WAL companion snapshot metadata to the configured mirror path (e.g., Z:\\...).
    Gracefully skips without error if the external mirror drive is temporarily disconnected.
    """
    src = Path(source_db_path) if source_db_path is not None else DB_PATH
    dst = Path(mirror_db_path) if mirror_db_path is not None else DB_MIRROR_PATH

    if dst is None:
        return {"status": "skipped", "reason": "no_mirror_configured", "timestamp": datetime.now().isoformat()}

    try:
        src_resolved = src.resolve()
        dst_resolved = dst.resolve()
    except Exception:
        src_resolved = src
        dst_resolved = dst

    if src_resolved == dst_resolved:
        return {"status": "skipped", "reason": "same_path", "timestamp": datetime.now().isoformat()}

    if not src_resolved.is_file():
        return {"status": "skipped", "reason": "source_missing", "source": str(src_resolved), "timestamp": datetime.now().isoformat()}

    # Verify mirror drive/folder is mounted and writable without crashing if USB drive is offline
    try:
        if not dst_resolved.parent.exists():
            dst_resolved.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return {
            "status": "offline",
            "reason": f"mirror_unavailable: {exc}",
            "mirror": str(dst_resolved),
            "timestamp": datetime.now().isoformat(),
        }

    mode = str(checkpoint_mode or "PASSIVE").strip().upper()
    if mode not in ("PASSIVE", "FULL", "RESTART", "TRUNCATE"):
        mode = "PASSIVE"

    wal_checkpoint_info: Dict[str, int] = {"busy": 0, "log": 0, "checkpointed": 0}
    start_time = time.time()
    tmp_mirror = dst_resolved.with_name(dst_resolved.name + ".sync_tmp")

    src_conn: Optional[sqlite3.Connection] = None
    dst_conn: Optional[sqlite3.Connection] = None
    try:
        src_conn = sqlite3.connect(str(src_resolved), timeout=15.0)
        try:
            if mode == "TRUNCATE":
                chk_row = src_conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
            elif mode == "FULL":
                chk_row = src_conn.execute("PRAGMA wal_checkpoint(FULL)").fetchone()
            elif mode == "RESTART":
                chk_row = src_conn.execute("PRAGMA wal_checkpoint(RESTART)").fetchone()
            else:
                chk_row = src_conn.execute("PRAGMA wal_checkpoint(PASSIVE)").fetchone()
            if chk_row and len(chk_row) >= 3:
                wal_checkpoint_info = {
                    "busy": int(chk_row[0] or 0),
                    "log": int(chk_row[1] or 0),
                    "checkpointed": int(chk_row[2] or 0),
                }
        except Exception:
            pass

        if tmp_mirror.exists():
            try:
                tmp_mirror.unlink()
            except Exception:
                pass

        dst_conn = sqlite3.connect(str(tmp_mirror), timeout=15.0)
        with dst_conn:
            src_conn.backup(dst_conn, pages=100)
    except OSError as exc:
        return {
            "status": "offline",
            "reason": f"mirror_io_error: {exc}",
            "mirror": str(dst_resolved),
            "timestamp": datetime.now().isoformat(),
        }
    except Exception as exc:
        return {
            "status": "error",
            "reason": str(exc),
            "mirror": str(dst_resolved),
            "timestamp": datetime.now().isoformat(),
        }
    finally:
        if dst_conn is not None:
            try:
                dst_conn.close()
            except Exception:
                pass
        if src_conn is not None:
            try:
                src_conn.close()
            except Exception:
                pass

    # Verify integrity of staged mirror before replacing target
    if not verify_backup_integrity(tmp_mirror):
        try:
            tmp_mirror.unlink()
        except Exception:
            pass
        return {
            "status": "error",
            "reason": "integrity_check_failed",
            "mirror": str(dst_resolved),
            "timestamp": datetime.now().isoformat(),
        }

    # Compute SHA-256 of verified mirror database
    sha256 = hashlib.sha256()
    with open(tmp_mirror, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            sha256.update(chunk)
    digest = sha256.hexdigest()

    # Atomically swap staged DB onto mirror target and clear stale companion WAL/SHM next to mirror DB
    try:
        os.replace(str(tmp_mirror), str(dst_resolved))
        for ext in ("-wal", "-shm"):
            stale_wal = Path(str(dst_resolved) + ext)
            if stale_wal.is_file():
                try:
                    stale_wal.unlink()
                except Exception:
                    pass
    except OSError as exc:
        return {
            "status": "offline",
            "reason": f"atomic_replace_failed: {exc}",
            "mirror": str(dst_resolved),
            "timestamp": datetime.now().isoformat(),
        }

    wal_synced_files: List[str] = []
    if sync_wal_snapshot:
        wal_sync_dir = dst_resolved.parent / "wal_sync"
        try:
            wal_sync_dir.mkdir(parents=True, exist_ok=True)
            for ext in ("-wal", "-shm"):
                src_wal = Path(str(src_resolved) + ext)
                if src_wal.is_file():
                    dst_wal = wal_sync_dir / src_wal.name
                    shutil.copy2(str(src_wal), str(dst_wal))
                    wal_synced_files.append(src_wal.name)
            manifest = {
                "source_db": str(src_resolved),
                "mirror_db": str(dst_resolved),
                "checkpoint_mode": mode,
                "wal_checkpoint": wal_checkpoint_info,
                "sha256": digest,
                "size_bytes": dst_resolved.stat().st_size,
                "wal_files_synced": wal_synced_files,
                "synced_at": datetime.now().isoformat(),
            }
            (wal_sync_dir / "last_sync.json").write_text(
                json.dumps(manifest, indent=2),
                encoding="utf-8",
            )
        except Exception:
            pass

    duration_ms = round((time.time() - start_time) * 1000, 2)
    return {
        "status": "synced",
        "source": str(src_resolved),
        "mirror": str(dst_resolved),
        "checkpoint_mode": mode,
        "wal_checkpoint": wal_checkpoint_info,
        "wal_files_synced": wal_synced_files,
        "size_bytes": dst_resolved.stat().st_size,
        "sha256": digest,
        "duration_ms": duration_ms,
        "timestamp": datetime.now().isoformat(),
    }


