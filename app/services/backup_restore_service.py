import logging
import os
import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

from app.db.database import database_url
from app.services.backup_service import _backup_lock


logger = logging.getLogger(__name__)


class BackupRestoreService:
    """Restore a user-selected SQL backup after creating a safety backup."""

    def __init__(self, backup_service):
        self.backup_service = backup_service

    @staticmethod
    def _get_mysql_path() -> str:
        configured_path = os.getenv("MYSQL_PATH")
        if configured_path:
            path = Path(configured_path)
            if not path.is_file():
                raise RuntimeError(f"MySQL client executable not found: {path}")
            return str(path)

        executable = shutil.which("mysql")
        if executable is None:
            raise RuntimeError(
                "MySQL client executable was not found. Set MYSQL_PATH or add mysql to PATH."
            )
        return executable

    def _copy_uploaded_file(self, source_file, original_filename: str) -> tuple[Path, str]:
        safe_name = Path(str(original_filename).replace("\\", "/")).name
        if not safe_name or Path(safe_name).suffix.lower() != ".sql":
            raise ValueError("Select a MySQL .sql backup file.")

        max_size = max(1, int(os.getenv("BACKUP_RESTORE_MAX_BYTES", str(2 * 1024**3))))
        descriptor, temporary_name = tempfile.mkstemp(
            prefix="clinic_restore_upload_",
            suffix=".sql",
        )
        temporary_path = Path(temporary_name)
        total_size = 0

        try:
            with os.fdopen(descriptor, "wb") as destination:
                while True:
                    chunk = source_file.read(1024 * 1024)
                    if not chunk:
                        break
                    total_size += len(chunk)
                    if total_size > max_size:
                        raise ValueError(
                            f"Backup file exceeds the {max_size} byte upload limit."
                        )
                    destination.write(chunk)

            try:
                self.backup_service._validate_backup_file(temporary_path)
            except RuntimeError as error:
                raise ValueError(
                    "The selected file is not a valid MySQL dump created by the clinic backup tool."
                ) from error

            return temporary_path, safe_name
        except Exception:
            temporary_path.unlink(missing_ok=True)
            raise

    def _import_sql_dump(self, dump_path: Path, mysql_path: str) -> None:
        credentials_path = self.backup_service._create_credentials_file()
        try:
            with dump_path.open("rb") as source:
                result = subprocess.run(
                    [
                        mysql_path,
                        f"--defaults-file={credentials_path}",
                        "--default-character-set=utf8mb4",
                        database_url.database,
                    ],
                    stdin=source,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=self.backup_service.timeout,
                    check=False,
                )
        except subprocess.TimeoutExpired as error:
            raise RuntimeError("MySQL restore operation timed out.") from error
        finally:
            credentials_path.unlink(missing_ok=True)

        if result.returncode != 0:
            logger.error("MySQL restore failed: %s", (result.stderr or "").strip()[:1000])
            raise RuntimeError("MySQL restore operation failed.")

    def restore_uploaded_backup(
        self,
        source_file,
        original_filename: str,
        actor_user_id: int | None = None,
    ) -> dict:
        uploaded_path, safe_name = self._copy_uploaded_file(source_file, original_filename)
        try:
            mysql_path = self._get_mysql_path()

            # Keep a server-side copy of the current database before replacing it.
            safety_backup = self.backup_service.create_backup(
                actor_user_id=actor_user_id,
                backup_type="pre_restore",
                notify_success=False,
            )
            safety_path = self.backup_service.get_backup_path(
                safety_backup["file_name"]
            )
            if safety_path is None:
                raise RuntimeError("The pre-restore safety backup could not be found.")

            if not _backup_lock.acquire(blocking=False):
                raise RuntimeError("Another backup operation is already running")

            try:
                self.backup_service.db.rollback()
                try:
                    self._import_sql_dump(uploaded_path, mysql_path)
                except Exception as restore_error:
                    logger.exception(
                        "Uploaded database restore failed; attempting safety recovery"
                    )
                    try:
                        self._import_sql_dump(safety_path, mysql_path)
                    except Exception as recovery_error:
                        logger.exception("Automatic database recovery failed")
                        self.backup_service.db.rollback()
                        self.backup_service.db.expire_all()
                        raise RuntimeError(
                            "Restore failed and automatic recovery also failed. "
                            f"Keep safety backup {safety_backup['file_name']} for manual recovery."
                        ) from recovery_error

                    self.backup_service.db.rollback()
                    self.backup_service.db.expire_all()
                    raise RuntimeError(
                        "Restore failed. The previous database was recovered from safety backup "
                        f"{safety_backup['file_name']}."
                    ) from restore_error

                self.backup_service.db.rollback()
                self.backup_service.db.expire_all()
                return {
                    "file_name": safe_name,
                    "safety_backup_file_name": safety_backup["file_name"],
                    "restored_at": datetime.now().isoformat(),
                }
            finally:
                _backup_lock.release()
        finally:
            uploaded_path.unlink(missing_ok=True)
