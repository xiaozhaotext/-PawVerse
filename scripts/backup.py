"""Create and verify consistent, integrity-checked SQLite + media backups."""
import argparse
from contextlib import closing
import hashlib
import json
import os
import sqlite3
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path


EXCLUDED_NAMES = {"password-reset.txt", "password-reset.tmp"}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sqlite_snapshot(source: Path, target: Path) -> str:
    if not source.is_file():
        raise FileNotFoundError(f"Database does not exist: {source}")
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src:
        with closing(sqlite3.connect(target)) as dst:
            src.backup(dst)
            # Make the snapshot standalone even when the live database uses WAL.
            dst.execute("PRAGMA journal_mode=DELETE")
            result = dst.execute("PRAGMA integrity_check").fetchone()[0]
            if result != "ok":
                raise RuntimeError(f"SQLite integrity_check failed: {result}")
            row = dst.execute("SELECT version_num FROM alembic_version LIMIT 1").fetchone()
            schema_version = row[0] if row else "unknown"
    return schema_version


def create_backup(storage_dir: Path, output_dir: Path, database_path: Path | None = None) -> Path:
    storage_dir = Path(storage_dir).resolve()
    output_dir = Path(output_dir).resolve()
    database = Path(database_path).resolve() if database_path else storage_dir / "pawverse.db"
    if not storage_dir.is_dir():
        raise FileNotFoundError(f"Storage directory does not exist: {storage_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    final_path = output_dir / f"PawVerse-{stamp}.zip"
    if final_path.exists():
        raise FileExistsError(final_path)

    with tempfile.TemporaryDirectory(prefix="pawverse-backup-") as temp:
        snapshot = Path(temp) / "pawverse.db"
        schema_version = sqlite_snapshot(database, snapshot)
        entries = []
        with zipfile.ZipFile(final_path.with_suffix(".zip.tmp"), "w", zipfile.ZIP_DEFLATED) as archive:
            archive.write(snapshot, "storage/pawverse.db")
            entries.append({
                "path": "storage/pawverse.db",
                "size": snapshot.stat().st_size,
                "sha256": sha256_file(snapshot),
            })
            for source in sorted(storage_dir.rglob("*")):
                if not source.is_file() or source.resolve() in {database, Path(str(database) + "-wal"), Path(str(database) + "-shm"), Path(str(database) + "-journal")}:
                    continue
                if source.name in EXCLUDED_NAMES or source.name.endswith(".tmp"):
                    continue
                relative = source.relative_to(storage_dir).as_posix()
                archive_name = f"storage/{relative}"
                archive.write(source, archive_name)
                entries.append({
                    "path": archive_name,
                    "size": source.stat().st_size,
                    "sha256": sha256_file(source),
                })
            manifest = {
                "format": 2,
                "application": "PawVerse",
                "created_at": datetime.now(timezone.utc).isoformat(),
                "database_engine": "sqlite",
                "schema_version": schema_version,
                "files": entries,
                "excluded": ["password-reset.txt", "password-reset.tmp", "SQLite WAL/SHM sidecars"],
                "restore": "Stop the application. Verify this archive with scripts/backup.py --verify FILE. Preserve the current storage directory, extract archive contents into a fresh storage directory, then start the application and verify health and user data.",
            }
            archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        temp_archive = final_path.with_suffix(".zip.tmp")
        temp_archive.replace(final_path)
    return final_path


def verify_backup(archive_path: Path) -> dict:
    archive_path = Path(archive_path)
    with zipfile.ZipFile(archive_path, "r") as archive:
        bad_member = archive.testzip()
        if bad_member:
            raise RuntimeError(f"ZIP CRC check failed: {bad_member}")
        try:
            manifest = json.loads(archive.read("manifest.json"))
        except (KeyError, json.JSONDecodeError) as exc:
            raise RuntimeError("Backup manifest is missing or invalid") from exc
        if manifest.get("application") != "PawVerse" or manifest.get("format") != 2:
            raise RuntimeError("Unsupported PawVerse backup format")
        names = set(archive.namelist())
        for item in manifest.get("files", []):
            name = item["path"]
            if name not in names:
                raise RuntimeError(f"Backup member is missing: {name}")
            data = archive.read(name)
            if len(data) != item["size"]:
                raise RuntimeError(f"Backup size mismatch: {name}")
            if hashlib.sha256(data).hexdigest() != item["sha256"]:
                raise RuntimeError(f"Backup checksum mismatch: {name}")
        if "storage/pawverse.db" not in names:
            raise RuntimeError("Backup database is missing")
        with tempfile.TemporaryDirectory(prefix="pawverse-verify-") as temp:
            db_path = Path(temp) / "pawverse.db"
            db_path.write_bytes(archive.read("storage/pawverse.db"))
            with closing(sqlite3.connect(db_path)) as db:
                result = db.execute("PRAGMA integrity_check").fetchone()[0]
                if result != "ok":
                    raise RuntimeError(f"Backup database integrity_check failed: {result}")
        return manifest


def main():
    parser = argparse.ArgumentParser(description="Create or verify a PawVerse backup")
    parser.add_argument("--verify", metavar="ARCHIVE", help="verify an existing backup archive")
    args = parser.parse_args()
    if args.verify:
        manifest = verify_backup(Path(args.verify))
        print(f"PASS: {args.verify} schema={manifest.get('schema_version')} files={len(manifest.get('files', []))}")
        return
    root = Path(__file__).resolve().parents[1]
    storage = Path(os.environ.get("PAW_STORAGE", root / "storage"))
    output = Path(os.environ.get("PAW_BACKUP_DIR", root / "backups"))
    database_url = os.environ.get("DATABASE_URL", "")
    if database_url and not database_url.startswith("sqlite:"):
        raise SystemExit("This backup utility currently supports SQLite only; configure a database-native backup for PostgreSQL.")
    result = create_backup(storage, output)
    print(result)
    manifest = verify_backup(result)
    print(f"Verified: schema={manifest.get('schema_version')} files={len(manifest.get('files', []))}")


if __name__ == "__main__":
    main()
