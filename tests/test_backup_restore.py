from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.services.backup_restore_service import BackupRestoreService


def dump_bytes(value=b"SELECT 1;"):
    return (
        b"-- MySQL dump 10.13\n"
        + value
        + b"\n-- Dump completed on 2030-01-01 12:00:00\n"
    )


def make_service(tmp_path):
    safety_path = tmp_path / "clinic_backup_20300101_120000_123456.sql"
    safety_path.write_bytes(dump_bytes(b"SELECT 2;"))
    db = Mock()

    def validate_backup_file(path):
        content = path.read_bytes()
        if b"-- MySQL dump" not in content[:8192]:
            raise RuntimeError("Invalid MySQL dump header.")
        if b"-- Dump completed on " not in content[-8192:]:
            raise RuntimeError("Backup completion marker is missing.")
        return path.stat().st_size

    backup_service = SimpleNamespace(
        db=db,
        timeout=60,
        _validate_backup_file=validate_backup_file,
        _create_credentials_file=lambda: tmp_path / "unused.cnf",
        create_backup=Mock(return_value={"file_name": safety_path.name}),
        get_backup_path=lambda name: safety_path if name == safety_path.name else None,
    )
    (tmp_path / "unused.cnf").write_text("[client]\n", encoding="utf-8")
    return BackupRestoreService(backup_service), backup_service, safety_path


def test_restore_accepts_uploaded_sql_and_creates_safety_copy(monkeypatch, tmp_path):
    service, backup_service, safety_path = make_service(tmp_path)
    monkeypatch.setattr(service, "_get_mysql_path", lambda: "mysql")
    imports = []
    monkeypatch.setattr(
        service,
        "_import_sql_dump",
        lambda path, mysql: imports.append(Path(path).read_bytes()),
    )

    result = service.restore_uploaded_backup(
        BytesIO(dump_bytes()), "backup-from-my-computer.sql", actor_user_id=7
    )

    assert result["file_name"] == "backup-from-my-computer.sql"
    assert result["safety_backup_file_name"] == safety_path.name
    assert imports == [dump_bytes()]
    backup_service.create_backup.assert_called_once_with(
        actor_user_id=7, backup_type="pre_restore", notify_success=False
    )


def test_restore_rejects_non_sql_or_invalid_backup_before_safety_copy(tmp_path):
    service, backup_service, _ = make_service(tmp_path)

    with pytest.raises(ValueError, match=r"\.sql"):
        service.restore_uploaded_backup(BytesIO(dump_bytes()), "backup.txt")

    with pytest.raises(ValueError, match="valid MySQL dump"):
        service.restore_uploaded_backup(BytesIO(b"not a dump"), "backup.sql")

    backup_service.create_backup.assert_not_called()


def test_restore_uses_safety_copy_when_uploaded_import_fails(monkeypatch, tmp_path):
    service, backup_service, safety_path = make_service(tmp_path)
    monkeypatch.setattr(service, "_get_mysql_path", lambda: "mysql")
    imported = []

    def fake_import(path, mysql):
        path = Path(path)
        imported.append(path.name)
        if len(imported) == 1:
            raise RuntimeError("import failed")

    monkeypatch.setattr(service, "_import_sql_dump", fake_import)

    with pytest.raises(RuntimeError, match="recovered from safety backup"):
        service.restore_uploaded_backup(BytesIO(dump_bytes()), "backup.sql")

    assert len(imported) == 2
    assert imported[1] == safety_path.name
    backup_service.db.rollback.assert_called()
    backup_service.db.expire_all.assert_called()
