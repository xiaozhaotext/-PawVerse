import sqlite3
import zipfile
from pathlib import Path

import pytest

from scripts.backup import create_backup, verify_backup


def make_database(path: Path):
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)")
        db.execute("INSERT INTO alembic_version VALUES ('0013_memorial_pages')")
        db.execute("CREATE TABLE users (id TEXT PRIMARY KEY, email TEXT)")
        db.execute("INSERT INTO users VALUES ('u1', 'owner@example.com')")


def test_backup_contains_consistent_database_media_and_verified_manifest(tmp_path):
    storage = tmp_path / "storage"
    output = tmp_path / "backups"
    storage.mkdir()
    database = storage / "pawverse.db"
    make_database(database)
    (storage / "pet.png").write_bytes(b"image-fixture")
    nested = storage / "models"
    nested.mkdir()
    (nested / "pet.glb").write_bytes(b"glb-fixture")
    (storage / "password-reset.txt").write_text("one-time-secret", encoding="utf-8")
    (storage / "password-reset.tmp").write_text("temporary-secret", encoding="utf-8")

    archive_path = create_backup(storage, output)
    manifest = verify_backup(archive_path)

    assert manifest["schema_version"] == "0013_memorial_pages"
    assert {item["path"] for item in manifest["files"]} == {
        "storage/pawverse.db", "storage/pet.png", "storage/models/pet.glb"
    }
    with zipfile.ZipFile(archive_path) as archive:
        assert "storage/password-reset.txt" not in archive.namelist()
        assert "storage/password-reset.tmp" not in archive.namelist()
        with sqlite3.connect(":memory:") as db:
            db.deserialize(archive.read("storage/pawverse.db"))
            assert db.execute("SELECT email FROM users WHERE id='u1'").fetchone()[0] == "owner@example.com"


def test_backup_rejects_missing_database(tmp_path):
    storage = tmp_path / "storage"
    storage.mkdir()
    with pytest.raises(FileNotFoundError):
        create_backup(storage, tmp_path / "backups")


def test_backup_verifier_detects_modified_archive_member(tmp_path):
    storage = tmp_path / "storage"
    storage.mkdir()
    make_database(storage / "pawverse.db")
    archive_path = create_backup(storage, tmp_path / "backups")
    tampered = tmp_path / "tampered.zip"
    with zipfile.ZipFile(archive_path) as source, zipfile.ZipFile(tampered, "w") as target:
        for name in source.namelist():
            data = source.read(name)
            if name == "storage/pawverse.db":
                data += b"tampered"
            target.writestr(name, data)
    with pytest.raises(RuntimeError, match="size mismatch|checksum mismatch|integrity_check"):
        verify_backup(tampered)
