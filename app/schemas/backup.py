from datetime import datetime

from pydantic import BaseModel


class BackupResponse(BaseModel):
    file_name: str
    file_size_bytes: int
    created_at: datetime


class BackupCreateResponse(BaseModel):
    file_name: str
    file_size_bytes: int
    backup_type: str
    created_at: datetime
    
    
