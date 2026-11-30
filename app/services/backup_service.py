import logging
import os
import shutil
import subprocess
import tempfile
import threading
import re

from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session

from app.db.database import BASE_DIR, database_url
from app.services.notification_service import NotificationService


logger = logging.getLogger(__name__)

_backup_lock = threading.Lock()


class BackupService:

    def __init__(
        self,
        db: Session,
        notification_service: NotificationService,
    ):
        self.db = db
        self.notification_service = notification_service

        backup_dir = Path(
            os.getenv("BACKUP_DIR", "backups")
        )

        if not backup_dir.is_absolute():
            backup_dir = BASE_DIR / backup_dir

        self.backup_dir = backup_dir.resolve()

        self.retention_count = max(
            1,
            int(os.getenv("BACKUP_RETENTION_COUNT", "14")),
        )

        self.timeout = int(
            os.getenv("BACKUP_TIMEOUT_SECONDS", "3600")
        )

    # Resolve mysqldump executable
    def _get_mysqldump_path(self) -> str:

        configured_path = os.getenv("MYSQLDUMP_PATH")

        if configured_path:
            path = Path(configured_path)

            if not path.is_file():
                raise FileNotFoundError(
                    f"mysqldump executable not found: {path}"
                )

            return str(path)

        executable = shutil.which("mysqldump")

        if executable is None:
            raise FileNotFoundError(
                "mysqldump executable was not found"
            )

        return executable

    # Escape values for MySQL option files
    @staticmethod
    def _quote_option(value: str) -> str:

        value = str(value)

        value = (
            value.replace("\\", "\\\\")
            .replace('"', '\\"')
            .replace("\n", "\\n")
            .replace("\r", "\\r")
        )

        return f'"{value}"'

    # Create temporary MySQL credentials file
    def _create_credentials_file(self) -> Path:

        if not database_url.username:
            raise ValueError("Database username is missing")

        if not database_url.database:
            raise ValueError("Database name is missing")

        values = {
            "user": database_url.username,
            "password": database_url.password or "",
            "host": database_url.host or "127.0.0.1",
            "port": database_url.port or 3306,
            "default-character-set": "utf8mb4",
            "protocol": "tcp",
        }

        fd, filename = tempfile.mkstemp(
            prefix="clinic_mysql_backup_",
            suffix=".cnf",
        )

        credentials_path = Path(filename)

        try:
            with os.fdopen(fd, "w", encoding="utf-8") as file:
                file.write("[client]\n")

                for key, value in values.items():
                    file.write(
                        f"{key}={self._quote_option(value)}\n"
                    )

            return credentials_path

        except Exception:
            credentials_path.unlink(missing_ok=True)
            raise

    # Remove old backups
    def _cleanup_old_backups(
        self,
        current_backup: Path,
    ) -> None:

        files = sorted(
            self.backup_dir.glob("clinic_backup_*.sql"),
            key=lambda path: path.stat().st_mtime_ns,
            reverse=True,
        )

        for old_backup in files[self.retention_count:]:

            if old_backup == current_backup:
                continue

            try:
                old_backup.unlink()

            except OSError:
                logger.exception(
                    "Unable to remove old backup: %s",
                    old_backup.name,
                )

    # Save a system notification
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
                data={
                    **data,
                    "actor_user_id": actor_user_id,
                },
            )

            self.db.commit()

        except Exception:
            self.db.rollback()

            logger.exception(
                "Unable to save backup system notification"
            )

    # Create a database backup
    def create_backup(
        self,
        actor_user_id: int | None = None,
        backup_type: str = "manual",
        notify_success: bool | None = None,
    ) -> dict:

        if not _backup_lock.acquire(blocking=False):
            raise RuntimeError(
                "Another backup operation is already running"
            )

        backup_path = None

        try:
            self.backup_dir.mkdir(
                parents=True,
                exist_ok=True,
            )

            mysqldump_path = self._get_mysqldump_path()

            timestamp = datetime.now().strftime(
                "%Y%m%d_%H%M%S_%f"
            )

            backup_path = self.backup_dir / (
                f"clinic_backup_{timestamp}.sql"
            )

            credentials_path = self._create_credentials_file()

            try:
                command = [
                    mysqldump_path,

                    # Must be the first MySQL option
                    f"--defaults-file={credentials_path}",

                    "--single-transaction",
                    "--quick",
                    "--routines",
                    "--triggers",
                    "--events",
                    "--hex-blob",
                    "--no-tablespaces",
                    "--set-gtid-purged=OFF",
                    "--default-character-set=utf8mb4",
                    database_url.database,
                ]

                with backup_path.open("wb") as output:

                    result = subprocess.run(
                        command,
                        stdin=subprocess.DEVNULL,
                        stdout=output,
                        stderr=subprocess.PIPE,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        timeout=self.timeout,
                        check=False,
                    )

                    output.flush()
                    os.fsync(output.fileno())

            finally:
                credentials_path.unlink(missing_ok=True)

            if result.returncode != 0:
                raise RuntimeError(
                    result.stderr.strip()[:1000]
                    or "mysqldump failed"
                )

            if (
                not backup_path.is_file()
                or backup_path.stat().st_size == 0
            ):
                raise RuntimeError(
                    "Backup file is missing or empty"
                )

            file_size = self._validate_backup_file(backup_path)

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

            if backup_path is not None:
                backup_path.unlink(missing_ok=True)

            logger.exception("Database backup failed")

            self._notify(
                event_key="system.backup_failed",
                severity="error",
                actor_user_id=actor_user_id,
                data={
                    "backup_type": backup_type,
                    "error": str(error)[:500],
                },
            )

            raise

        finally:
            _backup_lock.release()
            
            
    
    
    def get_backups(self) -> list[dict]:

        if not self.backup_dir.exists():
            return []

        backups = []

        for path in self.backup_dir.glob("clinic_backup_*.sql"):

            if not path.is_file():
                continue

            stat = path.stat()

            backups.append({
                "file_name": path.name,
                "file_size_bytes": stat.st_size,
                "created_at": datetime.fromtimestamp(
                    stat.st_mtime
                ),
            })

        backups.sort(
            key=lambda item: item["created_at"],
            reverse=True,
        )

        return backups
    
    
    @staticmethod
    def _validate_backup_file(backup_path: Path) -> int:
        if not backup_path.is_file():
            raise RuntimeError("Backup file was not created.")

        file_size = backup_path.stat().st_size

        if file_size == 0:
            raise RuntimeError("Backup file is empty.")

        with backup_path.open("rb") as file:
            header = file.read(8192)

            file.seek(max(0, file_size - 8192))
            footer = file.read()

        if b"-- MySQL dump" not in header:
            raise RuntimeError("Invalid MySQL dump header.")

        if b"-- Dump completed on " not in footer:
            raise RuntimeError(
                "Backup file appears incomplete: completion marker is missing."
            )

        return file_size
    
    
    
    def get_backup_path(self, file_name: str) -> Path | None:
        if not re.fullmatch(
            r"clinic_backup_\d{8}_\d{6}_\d{6}\.sql",
            file_name,
        ):
        
            return None

        backup_dir = self.backup_dir.resolve()
        backup_path = (backup_dir / file_name).resolve()

        if backup_path.parent != backup_dir:
        
            return None

        if not backup_path.is_file():
        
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
            logger.exception(
                "Unable to delete backup: %s",
                backup_path.name,
            )
            raise
    
    
    