import logging
import os
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from sqlalchemy import delete, func, insert, select

from app.services.backup_archive import (
    BackupArchiveError,
    get_backup_tables,
    iter_table_records,
    validate_backup_archive,
    validate_database_schema,
)
from app.services.backup_service import _backup_lock


logger = logging.getLogger(__name__)


class BackupRestoreService:
    """Restore a selected structured clinic archive using one DML transaction."""

    def __init__(self, backup_service):
        self.backup_service = backup_service
        self.max_upload_bytes = max(
            1,
            int(os.getenv("BACKUP_RESTORE_MAX_BYTES", str(2 * 1024**3))),
        )
        self.max_uncompressed_bytes = max(
            1,
            int(os.getenv("BACKUP_MAX_UNCOMPRESSED_BYTES", str(4 * 1024**3))),
        )

    def _copy_uploaded_file(self, source_file, original_filename: str) -> tuple[Path, str]:
        safe_name = Path(str(original_filename).replace("\\", "/")).name
        if not safe_name or Path(safe_name).suffix.lower() != ".clinicbackup":
            raise ValueError("Select a .clinicbackup file created by this clinic application.")

        descriptor, temporary_name = tempfile.mkstemp(
            prefix="clinic_restore_upload_",
            suffix=".clinicbackup",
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
                    if total_size > self.max_upload_bytes:
                        raise ValueError(
                            f"Backup file exceeds the {self.max_upload_bytes} byte upload limit."
                        )
                    destination.write(chunk)
            if not zipfile.is_zipfile(temporary_path):
                raise ValueError("The selected file is not a valid clinic backup archive.")
            return temporary_path, safe_name
        except Exception:
            temporary_path.unlink(missing_ok=True)
            raise

    def _apply_archive_data(self, connection, archive_path: Path, tables, manifest) -> None:
        # Parent tables are inserted first; children are deleted first.
        with zipfile.ZipFile(archive_path, mode="r") as archive:
            for table in reversed(tables):
                connection.execute(delete(table))

            for table, table_info in zip(tables, manifest["tables"], strict=True):
                batch = []
                inserted = 0
                for record in iter_table_records(archive, table):
                    batch.append(record)
                    if len(batch) >= 500:
                        connection.execute(insert(table), batch)
                        inserted += len(batch)
                        batch.clear()
                if batch:
                    connection.execute(insert(table), batch)
                    inserted += len(batch)

                if inserted != table_info["row_count"]:
                    raise RuntimeError(
                        f"Restored row count mismatch for table '{table.name}'."
                    )

    @staticmethod
    def _verify_restored_counts(connection, tables, manifest) -> None:
        for table, table_info in zip(tables, manifest["tables"], strict=True):
            count = connection.execute(
                select(func.count()).select_from(table)
            ).scalar_one()
            if count != table_info["row_count"]:
                raise RuntimeError(
                    f"Restored row count verification failed for table '{table.name}'."
                )

    def restore_uploaded_backup(
        self,
        source_file,
        original_filename: str,
        actor_user_id: int | None = None,
    ) -> dict:
        uploaded_path, safe_name = self._copy_uploaded_file(
            source_file,
            original_filename,
        )
        safety_backup = None

        try:
            if not _backup_lock.acquire(blocking=False):
                raise RuntimeError("Another backup or restore operation is already running")

            try:
                # Restore uses independent Engine connections, never the request Session.
                engine = self.backup_service.engine
                tables = get_backup_tables()

                with engine.connect() as connection:
                    validate_database_schema(connection, tables)
                    manifest = validate_backup_archive(
                        uploaded_path,
                        tables,
                        max_uncompressed_bytes=self.max_uncompressed_bytes,
                    )

                # A separate, restorable copy is retained even though the DML transaction
                # below provides rollback if any delete, insert, or verification fails.
                safety_backup = self.backup_service.create_backup(
                    actor_user_id=actor_user_id,
                    backup_type="pre_restore",
                    notify_success=False,
                    notify_failure=False,
                )
                safety_path = self.backup_service.get_backup_path(
                    safety_backup["file_name"]
                )
                if safety_path is None:
                    raise RuntimeError("The pre-restore safety backup could not be found.")

                try:
                    with engine.connect() as connection:
                        with connection.begin():
                            validate_database_schema(connection, tables)
                            self._apply_archive_data(
                                connection,
                                uploaded_path,
                                tables,
                                manifest,
                            )
                            self._verify_restored_counts(
                                connection,
                                tables,
                                manifest,
                            )
                except Exception as error:
                    logger.exception("Structured clinic restore failed; transaction rolled back")
                    raise RuntimeError(
                        "Restore failed. No restore changes were committed; the database "
                        f"transaction was rolled back. Safety backup: {safety_backup['file_name']}."
                    ) from error

                return {
                    "file_name": safe_name,
                    "safety_backup_file_name": safety_backup["file_name"],
                    "restored_at": datetime.now().isoformat(),
                }
            finally:
                _backup_lock.release()
        except BackupArchiveError as error:
            raise ValueError(str(error)) from error
        finally:
            uploaded_path.unlink(missing_ok=True)
