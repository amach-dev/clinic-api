"""Structured, data-only clinic backup archive helpers."""

from __future__ import annotations

import base64
import hashlib
import json
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum as PythonEnum
from pathlib import Path
from typing import Any, Iterable
import zipfile

from sqlalchemy import Boolean, Enum, JSON, inspect, select, text
from sqlalchemy.sql.schema import Table

from app.db.base import Base


FORMAT_NAME = "m-clinic-backup"
FORMAT_VERSION = 1
MANIFEST_NAME = "manifest.json"
MAX_MANIFEST_BYTES = 1024 * 1024
BATCH_SIZE = 500


class BackupArchiveError(ValueError):
    """Raised when a backup archive is invalid or incompatible."""


def get_backup_tables() -> list[Table]:
    # Importing app.models registers every mapped table in Base.metadata.
    import app.models  # noqa: F401

    tables = list(Base.metadata.sorted_tables)
    if not tables:
        raise BackupArchiveError("No application database tables are registered.")
    return tables


def _schema_descriptor(tables: Iterable[Table]) -> list[dict[str, Any]]:
    descriptor: list[dict[str, Any]] = []
    for table in tables:
        columns = []
        for column in table.columns:
            column_data: dict[str, Any] = {
                "name": column.name,
                "type": str(column.type),
                "nullable": bool(column.nullable),
                "primary_key": bool(column.primary_key),
            }
            enum_values = getattr(column.type, "enums", None)
            if enum_values is not None:
                column_data["enum_values"] = list(enum_values)
            columns.append(column_data)

        foreign_keys = []
        for foreign_key in table.foreign_key_constraints:
            foreign_keys.append(
                {
                    "columns": [element.parent.name for element in foreign_key.elements],
                    "target_table": foreign_key.referred_table.name,
                    "target_columns": [element.column.name for element in foreign_key.elements],
                    "on_delete": (foreign_key.ondelete or "").upper(),
                }
            )
        foreign_keys.sort(
            key=lambda item: (
                item["columns"],
                item["target_table"],
                item["target_columns"],
                item["on_delete"],
            )
        )

        unique_constraints = [
            sorted(column.name for column in constraint.columns)
            for constraint in table.constraints
            if constraint.__class__.__name__ == "UniqueConstraint"
        ]
        unique_constraints.extend(
            sorted(column.name for column in index.columns)
            for index in table.indexes
            if index.unique
        )
        unique_constraints.sort()

        descriptor.append(
            {
                "name": table.name,
                "columns": columns,
                "foreign_keys": foreign_keys,
                "unique_constraints": unique_constraints,
            }
        )
    return descriptor


def schema_fingerprint(tables: Iterable[Table]) -> str:
    payload = json.dumps(
        _schema_descriptor(tables),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _affinity_name(type_: Any) -> str:
    affinity = getattr(type_, "_type_affinity", type(type_))
    return getattr(affinity, "__name__", str(affinity))


def validate_database_schema(connection, tables: list[Table]) -> None:
    """Reject a database whose physical table shape differs from the app models."""
    inspector = inspect(connection)
    actual_table_names = set(inspector.get_table_names())
    missing_tables = sorted(table.name for table in tables if table.name not in actual_table_names)
    if missing_tables:
        raise BackupArchiveError(
            "Database is missing required tables: " + ", ".join(missing_tables)
        )

    if connection.dialect.name == "mysql":
        rows = connection.execute(
            text(
                "SELECT TABLE_NAME, ENGINE "
                "FROM information_schema.TABLES "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_TYPE = 'BASE TABLE'"
            )
        ).all()
        engines = {str(row[0]): (row[1] or "").lower() for row in rows}
        invalid_engines = [
            table.name
            for table in tables
            if engines.get(table.name) != "innodb"
        ]
        if invalid_engines:
            raise BackupArchiveError(
                "Restore requires InnoDB tables to guarantee rollback. "
                "Unsupported tables: " + ", ".join(invalid_engines)
            )
    elif connection.dialect.name != "sqlite":
        raise BackupArchiveError(
            f"Structured restore does not support the {connection.dialect.name} database dialect."
        )

    for table in tables:
        actual_columns = {
            item["name"]: item for item in inspector.get_columns(table.name)
        }
        expected_columns = {column.name: column for column in table.columns}
        if set(actual_columns) != set(expected_columns):
            missing = sorted(set(expected_columns) - set(actual_columns))
            extra = sorted(set(actual_columns) - set(expected_columns))
            details = []
            if missing:
                details.append("missing columns: " + ", ".join(missing))
            if extra:
                details.append("unexpected columns: " + ", ".join(extra))
            raise BackupArchiveError(
                f"Schema mismatch in table '{table.name}' ({'; '.join(details)})."
            )

        for name, expected in expected_columns.items():
            actual = actual_columns[name]
            if bool(actual.get("nullable", True)) != bool(expected.nullable):
                raise BackupArchiveError(
                    f"Nullability mismatch for '{table.name}.{name}'."
                )

            # MySQL may reflect Boolean as TINYINT(1), and Enum as native ENUM;
            # compare their semantic families rather than their SQL spellings.
            actual_type = actual["type"]
            if isinstance(expected.type, Boolean):
                if _affinity_name(actual_type) not in {"Boolean", "Integer"}:
                    raise BackupArchiveError(
                        f"Type mismatch for '{table.name}.{name}'."
                    )
                continue
            if isinstance(expected.type, Enum):
                if (
                    not isinstance(actual_type, Enum)
                    and _affinity_name(actual_type) != "String"
                ):
                    raise BackupArchiveError(
                        f"Type mismatch for '{table.name}.{name}'."
                    )
            elif _affinity_name(actual_type) != _affinity_name(expected.type):
                raise BackupArchiveError(
                    f"Type mismatch for '{table.name}.{name}'."
                )

        expected_pk = [column.name for column in table.primary_key.columns]
        actual_pk = inspector.get_pk_constraint(table.name).get("constrained_columns") or []
        if list(actual_pk) != expected_pk:
            raise BackupArchiveError(
                f"Primary-key mismatch for table '{table.name}'."
            )

        expected_fks = set()
        for foreign_key in table.foreign_key_constraints:
            expected_fks.add(
                (
                    tuple(element.parent.name for element in foreign_key.elements),
                    foreign_key.referred_table.name,
                    tuple(element.column.name for element in foreign_key.elements),
                    (foreign_key.ondelete or "").upper(),
                )
            )

        actual_fks = set()
        for foreign_key in inspector.get_foreign_keys(table.name):
            actual_fks.add(
                (
                    tuple(foreign_key.get("constrained_columns") or []),
                    foreign_key.get("referred_table"),
                    tuple(foreign_key.get("referred_columns") or []),
                    (foreign_key.get("options") or {}).get("ondelete", "").upper(),
                )
            )
        if actual_fks != expected_fks:
            raise BackupArchiveError(
                f"Foreign-key mismatch for table '{table.name}'."
            )

        expected_unique = {
            tuple(sorted(column.name for column in constraint.columns))
            for constraint in table.constraints
            if constraint.__class__.__name__ == "UniqueConstraint"
        }
        expected_unique.update(
            tuple(sorted(column.name for column in index.columns))
            for index in table.indexes
            if index.unique
        )
        actual_unique = {
            tuple(sorted(item.get("column_names") or []))
            for item in inspector.get_unique_constraints(table.name)
            if item.get("column_names")
        }
        actual_unique.update(
            tuple(sorted(item.get("column_names") or []))
            for item in inspector.get_indexes(table.name)
            if item.get("unique")
            and item.get("name", "").upper() != "PRIMARY"
            and item.get("column_names")
        )
        if actual_unique != expected_unique:
            raise BackupArchiveError(
                f"Unique-constraint mismatch for table '{table.name}'."
            )


def _encode_column_value(value: Any, column) -> Any:
    if value is None:
        return None
    if isinstance(column.type, JSON):
        return value
    if isinstance(value, PythonEnum):
        return value.value
    if isinstance(value, Decimal):
        return {"$clinic_type": "decimal", "value": str(value)}
    if isinstance(value, datetime):
        return {"$clinic_type": "datetime", "value": value.isoformat()}
    if isinstance(value, date):
        return {"$clinic_type": "date", "value": value.isoformat()}
    if isinstance(value, time):
        return {"$clinic_type": "time", "value": value.isoformat()}
    if isinstance(value, (bytes, bytearray, memoryview)):
        return {
            "$clinic_type": "bytes",
            "value": base64.b64encode(bytes(value)).decode("ascii"),
        }
    if isinstance(value, (str, int, float, bool)):
        return value
    raise BackupArchiveError(
        f"Unsupported value type '{type(value).__name__}' in column '{column.name}'."
    )


def _decode_column_value(value: Any, column) -> Any:
    if value is None or isinstance(column.type, JSON):
        return value

    if isinstance(value, dict) and set(value) == {"$clinic_type", "value"}:
        value_type = value["$clinic_type"]
        raw = value["value"]
        try:
            if value_type == "decimal":
                return Decimal(raw)
            if value_type == "datetime":
                return datetime.fromisoformat(raw)
            if value_type == "date":
                return date.fromisoformat(raw)
            if value_type == "time":
                return time.fromisoformat(raw)
            if value_type == "bytes":
                return base64.b64decode(raw, validate=True)
        except (TypeError, ValueError) as error:
            raise BackupArchiveError(
                f"Invalid encoded value in column '{column.name}'."
            ) from error
        raise BackupArchiveError(
            f"Unknown encoded value type '{value_type}' in column '{column.name}'."
        )

    enum_class = getattr(column.type, "enum_class", None)
    if enum_class is not None and isinstance(value, str):
        try:
            return enum_class(value)
        except ValueError as error:
            raise BackupArchiveError(
                f"Invalid enum value for column '{column.name}'."
            ) from error
    return value


def write_backup_archive(connection, destination: Path, tables: list[Table]) -> dict[str, Any]:
    manifest_tables = []
    with zipfile.ZipFile(
        destination,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=6,
        allowZip64=True,
    ) as archive:
        for table in tables:
            member_name = f"data/{table.name}.jsonl"
            digest = hashlib.sha256()
            row_count = 0
            statement = select(table)
            result = connection.execution_options(stream_results=True).execute(statement)
            mappings = result.mappings()
            try:
                with archive.open(member_name, mode="w", force_zip64=True) as member:
                    while True:
                        rows = mappings.fetchmany(BATCH_SIZE)
                        if not rows:
                            break
                        for row in rows:
                            record = {
                                column.name: _encode_column_value(row[column.name], column)
                                for column in table.columns
                            }
                            line = (
                                json.dumps(
                                    record,
                                    ensure_ascii=False,
                                    allow_nan=False,
                                    separators=(",", ":"),
                                ).encode("utf-8")
                                + b"\n"
                            )
                            member.write(line)
                            digest.update(line)
                            row_count += 1
            finally:
                result.close()

            manifest_tables.append(
                {
                    "name": table.name,
                    "file": member_name,
                    "row_count": row_count,
                    "sha256": digest.hexdigest(),
                }
            )

        manifest = {
            "format": FORMAT_NAME,
            "format_version": FORMAT_VERSION,
            "created_at": datetime.now().astimezone().isoformat(),
            "schema_sha256": schema_fingerprint(tables),
            "tables": manifest_tables,
        }
        archive.writestr(
            MANIFEST_NAME,
            json.dumps(
                manifest,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8"),
        )
    return manifest


def validate_backup_archive(
    source: Path,
    tables: list[Table],
    *,
    max_uncompressed_bytes: int,
) -> dict[str, Any]:
    if not zipfile.is_zipfile(source):
        raise BackupArchiveError("The selected file is not a valid clinic backup archive.")

    expected_schema = schema_fingerprint(tables)
    expected_members = {MANIFEST_NAME} | {
        f"data/{table.name}.jsonl" for table in tables
    }

    try:
        with zipfile.ZipFile(source, mode="r") as archive:
            infos = archive.infolist()
            names = [info.filename for info in infos]
            if len(names) != len(set(names)):
                raise BackupArchiveError("Backup archive contains duplicate entries.")
            if set(names) != expected_members:
                raise BackupArchiveError(
                    "Backup archive has missing or unexpected files."
                )
            if sum(info.file_size for info in infos) > max_uncompressed_bytes:
                raise BackupArchiveError("Uncompressed backup size exceeds the allowed limit.")
            if any(info.flag_bits & 0x1 for info in infos):
                raise BackupArchiveError("Encrypted backup archives are not supported.")
            if any(
                info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                for info in infos
            ):
                raise BackupArchiveError("Unsupported backup compression method.")

            corrupt_member = archive.testzip()
            if corrupt_member is not None:
                raise BackupArchiveError(
                    f"Backup archive contains a corrupted file: {corrupt_member}."
                )

            manifest_info = archive.getinfo(MANIFEST_NAME)
            if manifest_info.file_size > MAX_MANIFEST_BYTES:
                raise BackupArchiveError("Backup manifest is too large.")
            manifest = json.loads(archive.read(MANIFEST_NAME).decode("utf-8"))
            if not isinstance(manifest, dict):
                raise BackupArchiveError("Backup manifest is invalid.")
            if manifest.get("format") != FORMAT_NAME:
                raise BackupArchiveError("Unsupported backup format.")
            if (
                type(manifest.get("format_version")) is not int
                or manifest.get("format_version") != FORMAT_VERSION
            ):
                raise BackupArchiveError("Unsupported backup format version.")
            if manifest.get("schema_sha256") != expected_schema:
                raise BackupArchiveError(
                    "Backup schema is not compatible with this application version."
                )

            manifest_tables = manifest.get("tables")
            if not isinstance(manifest_tables, list) or len(manifest_tables) != len(tables):
                raise BackupArchiveError("Backup table manifest is incomplete.")

            for table, table_info in zip(tables, manifest_tables, strict=True):
                member_name = f"data/{table.name}.jsonl"
                if not isinstance(table_info, dict):
                    raise BackupArchiveError("Backup table manifest is invalid.")
                if table_info.get("name") != table.name or table_info.get("file") != member_name:
                    raise BackupArchiveError("Backup tables do not match the application schema.")
                expected_count = table_info.get("row_count")
                expected_digest = table_info.get("sha256")
                if (
                    not isinstance(expected_count, int)
                    or isinstance(expected_count, bool)
                    or expected_count < 0
                    or not isinstance(expected_digest, str)
                    or len(expected_digest) != 64
                    or any(character not in "0123456789abcdef" for character in expected_digest.lower())
                ):
                    raise BackupArchiveError(
                        f"Invalid metadata for table '{table.name}'."
                    )

                digest = hashlib.sha256()
                count = 0
                expected_columns = {column.name for column in table.columns}
                with archive.open(member_name, mode="r") as member:
                    for line_number, line in enumerate(member, start=1):
                        if not line.endswith(b"\n"):
                            raise BackupArchiveError(
                                f"Incomplete row at {table.name}:{line_number}."
                            )
                        digest.update(line)
                        try:
                            record = json.loads(line.decode("utf-8"))
                        except (UnicodeDecodeError, json.JSONDecodeError) as error:
                            raise BackupArchiveError(
                                f"Invalid row at {table.name}:{line_number}."
                            ) from error
                        if not isinstance(record, dict) or set(record) != expected_columns:
                            raise BackupArchiveError(
                                f"Unexpected columns at {table.name}:{line_number}."
                            )
                        for column in table.columns:
                            _decode_column_value(record[column.name], column)
                        count += 1

                if count != expected_count or digest.hexdigest() != expected_digest:
                    raise BackupArchiveError(
                        f"Integrity check failed for table '{table.name}'."
                    )

            return manifest
    except BackupArchiveError:
        raise
    except Exception as error:
        raise BackupArchiveError("Unable to read the clinic backup archive.") from error


def iter_table_records(archive: zipfile.ZipFile, table: Table):
    member_name = f"data/{table.name}.jsonl"
    with archive.open(member_name, mode="r") as member:
        for line in member:
            record = json.loads(line.decode("utf-8"))
            yield {
                column.name: _decode_column_value(record[column.name], column)
                for column in table.columns
            }
