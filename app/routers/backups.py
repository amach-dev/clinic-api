from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    status,
    File,
    Form,
    UploadFile,
)
from fastapi.responses import FileResponse, Response
from starlette.concurrency import run_in_threadpool

from app.core.websocket_manager import websocket_manager
from app.core.restore_request_gate import restore_request_gate
from app.enums import PermissionKey, RealtimeEntity, RealtimeEvent
from app.models.user import User
from app.schemas.backup import BackupResponse, BackupCreateResponse
from app.services.backup_service import BackupService
from app.services.backup_restore_service import BackupRestoreService
from app.dependencies import (
    get_backup_service,
    get_current_user,
    require_permission,
)


router = APIRouter(prefix="/backups", tags=["Backups"])


@router.get(
    "/",
    response_model=list[BackupResponse],
    dependencies=[Depends(require_permission(PermissionKey.SETTINGS_MANAGE.value))],
)
def get_backups(
    service: Annotated[BackupService, Depends(get_backup_service)],
):
    return service.get_backups()


@router.post(
    "/",
    response_model=BackupCreateResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission(PermissionKey.SETTINGS_MANAGE.value))],
)
def create_backup(
    background_tasks: BackgroundTasks,
    service: Annotated[BackupService, Depends(get_backup_service)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    try:
        backup = service.create_backup(
            actor_user_id=current_user.id,
            backup_type="manual",
            notify_success=True,
        )
    except RuntimeError as error:
        if "already running" in str(error):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A backup operation is already running",
            )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Backup operation failed",
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Backup operation failed",
        )

    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.BACKUPS_CREATED.value,
            "entity": RealtimeEntity.BACKUPS.value,
            "entity_id": backup["file_name"],
        },
    )
    return backup


@router.get(
    "/{file_name}/download",
    response_class=FileResponse,
    dependencies=[Depends(require_permission(PermissionKey.SETTINGS_MANAGE.value))],
)
def download_backup(
    file_name: str,
    service: Annotated[BackupService, Depends(get_backup_service)],
):
    backup_path = service.get_backup_path(file_name)
    if backup_path is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Backup file not found.",
        )

    return FileResponse(
        path=backup_path,
        filename=file_name,
        media_type="application/octet-stream",
        headers={"Cache-Control": "no-store"},
    )


@router.delete(
    "/{file_name}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission(PermissionKey.SETTINGS_MANAGE.value))],
)
def delete_backup(
    file_name: str,
    background_tasks: BackgroundTasks,
    service: Annotated[BackupService, Depends(get_backup_service)],
):
    try:
        deleted = service.delete_backup(file_name)
    except OSError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to delete backup file.",
        )

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Backup file not found.",
        )

    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.BACKUPS_DELETED.value,
            "entity": RealtimeEntity.BACKUPS.value,
            "entity_id": file_name,
        },
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/restore",
    dependencies=[Depends(require_permission(PermissionKey.SETTINGS_MANAGE.value))],
)
async def restore_backup(
    file: Annotated[UploadFile, File(...)],
    confirm_restore: Annotated[bool, Form(...)],
    service: Annotated[BackupService, Depends(get_backup_service)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    if not confirm_restore:
        await file.close()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Restore confirmation is required.",
        )

    entered = await restore_request_gate.enter_restore()
    if not entered:
        await file.close()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Another database restore is already running.",
        )

    try:
        try:
            return await run_in_threadpool(
                BackupRestoreService(service).restore_uploaded_backup,
                source_file=file.file,
                original_filename=file.filename or "",
                actor_user_id=current_user.id,
            )
        except ValueError as error:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(error),
            )
        except RuntimeError as error:
            if "already running" in str(error).lower():
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Another backup or restore operation is already running.",
                )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=str(error),
            )
    finally:
        await restore_request_gate.leave_restore()
        await file.close()
