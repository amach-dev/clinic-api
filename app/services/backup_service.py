import logging
import os
import re
import tempfile
import threading
import zipfile
from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session

from app.db.database import BASE_DIR
from app.services.backup_archive import (
    BackupArchiveError,
    get_backup_tables,
    validate_database_schema,
    write_backup_archive,
)
from app.services.notification_service import NotificationService


logger = logging.getLogger(__name__)

# Reentrant because restore holds the same lock while creating its safety backup.
_backup_lock = threading.RLock()


class BackupService:
    def __init__(self, db: Session, notification_service: NotificationService):
        self.db = db
        self.engine = db.get_bind()
        self.notification_service = notification_service

        backup_dir = Path(os.getenv("BACKUP_DIR", "backups"))
        if not backup_dir.is_absolute():
            backup_dir = BASE_DIR / backup_dir
        self.backup_dir = backup_dir.resolve()

        self.retention_count = max(1, int(os.getenv("BACKUP_RETENTION_COUNT", "14")))
        self.timeout = int(os.getenv("BACKUP_TIMEOUT_SECONDS", "3600"))
        self.max_uncompressed_bytes = max(
            1,
            int(os.getenv("BACKUP_MAX_UNCOMPRESSED_BYTES", str(4 * 1024**3))),
        )
        self.max_archive_bytes = max(
            1,
            int(os.getenv("BACKUP_RESTORE_MAX_BYTES", str(2 * 1024**3))),
        )

    def _cleanup_old_backups(self, current_backup: Path) -> None:
        # Legacy .sql files are deliberately excluded: keep them available for
        # download/manual handling rather than pruning an older safety dump.
        files = sorted(
            self.backup_dir.glob("clinic_backup_*.clinicbackup"),
            key=lambda path: path.stat().st_mtime_ns,
            reverse=True,
        )
        for old_backup in files[self.retention_count:]:
            if old_backup == current_backup:
                continue
            try:
                old_backup.unlink()
            except OSError:
                logger.exception("Unable to remove old backup: %s", old_backup.name)

    def _notify(
        self,
        event_key: str,
        severity: str,
        actor_user_id: int | None,
        data: dict,
    ) -> None:
        try:
            self.notification_service.notify_system(
                event_key=event_key,
                severity=severity,
                actor_user_id=actor_user_id,
                data={**data, "actor_user_id": actor_user_id},
            )
            self.db.commit()
        except Exception:
            self.db.rollback()
            logger.exception("Unable to save backup system notification")

    def create_backup(
        self,
        actor_user_id: int | None = None,
        backup_type: str = "manual",
        notify_success: bool | None = None,
        notify_failure: bool = True,
    ) -> dict:
        if not _backup_lock.acquire(blocking=False):
            raise RuntimeError("Another backup operation is already running")

        backup_path: Path | None = None
        temporary_path: Path | None = None
        try:
            self.backup_dir.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            file_name = f"clinic_backup_{timestamp}.clinicbackup"
            backup_path = self.backup_dir / file_name

            descriptor, temporary_name = tempfile.mkstemp(
                prefix="clinic_backup_",
                suffix=".clinicbackup.tmp",
                dir=self.backup_dir,
            )
            os.close(descriptor)
            temporary_path = Path(temporary_name)

            tables = get_backup_tables()
            with self.engine.connect() as connection:
                if connection.dialect.name == "mysql":
                    connection = connection.execution_options(
                        isolation_level="REPEATABLE READ"
                    )
                with connection.begin():
                    validate_database_schema(connection, tables)
                    write_backup_archive(connection, temporary_path, tables)

            if not temporary_path.is_file() or temporary_path.stat().st_size == 0:
                raise RuntimeError("Backup archive is missing or empty")
            if temporary_path.stat().st_size > self.max_archive_bytes:
                raise RuntimeError(
                    "Backup archive exceeds BACKUP_RESTORE_MAX_BYTES; increase the limit before creating backups."
                )
            with zipfile.ZipFile(temporary_path, mode="r") as archive:
                uncompressed_size = sum(info.file_size for info in archive.infolist())
            if uncompressed_size > self.max_uncompressed_bytes:
                raise RuntimeError(
                    "Backup contents exceed BACKUP_MAX_UNCOMPRESSED_BYTES; increase the limit before creating backups."
                )
            os.replace(temporary_path, backup_path)
            temporary_path = None

            file_size = backup_path.stat().st_size
            self._cleanup_old_backups(backup_path)

            if notify_success is None:
                notify_success = backup_type == "manual"
            if notify_success:
                self._notify(
                    event_key="system.backup_completed",
                    severity="success",
                    actor_user_id=actor_user_id,
                    data={
                        "backup_type": backup_type,
                        "file_name": backup_path.name,
                        "file_size_bytes": file_size,
                    },
                )

            return {
                "file_name": backup_path.name,
                "file_size_bytes": file_size,
                "backup_type": backup_type,
                "created_at": datetime.now().isoformat(),
            }
        except Exception as error:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            if backup_path is not None:
                backup_path.unlink(missing_ok=True)
            logger.exception("Database backup failed")
            if notify_failure:
                self._notify(
                    event_key="system.backup_failed",
                    severity="error",
                    actor_user_id=actor_user_id,
                    data={"backup_type": backup_type, "error": str(error)[:500]},
                )
            if isinstance(error, BackupArchiveError):
                raise RuntimeError(str(error)) from error
            raise
        finally:
            _backup_lock.release()

    def get_backups(self) -> list[dict]:
        if not self.backup_dir.exists():
            return []

        backups = []
        paths = [
            *self.backup_dir.glob("clinic_backup_*.clinicbackup"),
            *self.backup_dir.glob("clinic_backup_*.sql"),
        ]
        for path in paths:
            if not path.is_file():
                continue
            stat = path.stat()
            backups.append(
                {
                    "file_name": path.name,
                    "file_size_bytes": stat.st_size,
                    "created_at": datetime.fromtimestamp(stat.st_mtime),
                }
            )
        backups.sort(key=lambda item: item["created_at"], reverse=True)
        return backups

    def get_backup_path(self, file_name: str) -> Path | None:
        if not re.fullmatch(
            r"clinic_backup_\d{8}_\d{6}_\d{6}\.(?:clinicbackup|sql)",
            file_name,
        ):
            return None

        backup_dir = self.backup_dir.resolve()
        backup_path = (backup_dir / file_name).resolve()
        if backup_path.parent != backup_dir or not backup_path.is_file():
            return None
        return backup_path

    def delete_backup(self, file_name: str) -> bool:
        backup_path = self.get_backup_path(file_name)
        if backup_path is None:
            return False
        try:
            backup_path.unlink()
            return True
        except FileNotFoundError:
            return False
        except OSError:
            logger.exception("Unable to delete backup: %s", backup_path.name)
            raise
