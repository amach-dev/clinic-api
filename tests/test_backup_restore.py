from io import BytesIO
from zipfile import ZipFile

import pytest
from sqlalchemy import select
from unittest.mock import Mock

from app.models.setting import Setting
from app.services.backup_restore_service import BackupRestoreService
from app.services.backup_service import BackupService


def make_backup_service(db_session, tmp_path, monkeypatch):
    monkeypatch.setenv("BACKUP_DIR", str(tmp_path))
    return BackupService(db_session, Mock())


def test_backup_uses_structured_archive_and_restore_replaces_data(
    db_session,
    tmp_path,
    monkeypatch,
):
    backup_service = make_backup_service(db_session, tmp_path, monkeypatch)
    db_session.add(Setting(key="clinic_name", value="Clinic before backup"))
    db_session.commit()

    created = backup_service.create_backup(
        actor_user_id=7,
        backup_type="manual",
        notify_success=False,
    )
    assert created["file_name"].endswith(".clinicbackup")

    backup_path = backup_service.get_backup_path(created["file_name"])
    assert backup_path is not None
    with ZipFile(backup_path) as archive:
        assert "manifest.json" in archive.namelist()
        assert "data/settings.jsonl" in archive.namelist()

    db_session.query(Setting).delete()
    db_session.add(Setting(key="clinic_name", value="Clinic after backup"))
    db_session.commit()

    restore_service = BackupRestoreService(backup_service)
    with backup_path.open("rb") as source:
        result = restore_service.restore_uploaded_backup(
            source,
            created["file_name"],
            actor_user_id=7,
        )

    restored = db_session.scalars(select(Setting)).all()
    assert [(item.key, item.value) for item in restored] == [
        ("clinic_name", "Clinic before backup")
    ]
    assert result["safety_backup_file_name"].endswith(".clinicbackup")


def test_restore_rejects_legacy_sql_before_creating_safety_backup(
    db_session,
    tmp_path,
    monkeypatch,
):
    backup_service = make_backup_service(db_session, tmp_path, monkeypatch)
    restore_service = BackupRestoreService(backup_service)

    with pytest.raises(ValueError, match=r"\.clinicbackup"):
        restore_service.restore_uploaded_backup(
            BytesIO(b"-- MySQL dump"),
            "legacy-backup.sql",
        )


def test_restore_rolls_back_all_data_when_post_restore_verification_fails(
    db_session,
    tmp_path,
    monkeypatch,
):
    backup_service = make_backup_service(db_session, tmp_path, monkeypatch)
    db_session.add(Setting(key="clinic_name", value="Value in backup"))
    db_session.commit()
    created = backup_service.create_backup(notify_success=False)
    backup_path = backup_service.get_backup_path(created["file_name"])

    db_session.query(Setting).delete()
    db_session.add(Setting(key="clinic_name", value="Current value"))
    db_session.commit()

    restore_service = BackupRestoreService(backup_service)

    def fail_verification(*_args, **_kwargs):
        raise RuntimeError("simulated verification failure")

    monkeypatch.setattr(
        restore_service,
        "_verify_restored_counts",
        fail_verification,
    )

    with backup_path.open("rb") as source:
        with pytest.raises(RuntimeError, match="transaction was rolled back"):
            restore_service.restore_uploaded_backup(
                source,
                created["file_name"],
            )

    db_session.expire_all()
    restored = db_session.scalars(select(Setting)).all()
    assert [(item.key, item.value) for item in restored] == [
        ("clinic_name", "Current value")
    ]


def test_restore_rejects_corrupted_archive_before_data_changes(
    db_session,
    tmp_path,
    monkeypatch,
):
    backup_service = make_backup_service(db_session, tmp_path, monkeypatch)
    db_session.add(Setting(key="clinic_name", value="Current value"))
    db_session.commit()
    created = backup_service.create_backup(notify_success=False)
    original_path = backup_service.get_backup_path(created["file_name"])

    corrupted_path = tmp_path / "clinic_backup_20301231_120000_000001.clinicbackup"
    with ZipFile(original_path, "r") as source, ZipFile(corrupted_path, "w") as target:
        for name in source.namelist():
            data = source.read(name)
            if name == "manifest.json":
                data = data.replace(b"m-clinic-backup", b"invalid-backup")
            target.writestr(name, data)

    restore_service = BackupRestoreService(backup_service)
    with corrupted_path.open("rb") as source:
        with pytest.raises(ValueError, match="Unsupported backup format"):
            restore_service.restore_uploaded_backup(
                source,
                corrupted_path.name,
            )

    db_session.expire_all()
    current = db_session.scalars(select(Setting)).all()
    assert [(item.key, item.value) for item in current] == [
        ("clinic_name", "Current value")
    ]
