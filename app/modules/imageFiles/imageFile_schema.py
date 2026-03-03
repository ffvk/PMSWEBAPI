from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from app.modules.imageFiles.imageFile_model import StatusType

class GetImageFileSchema(BaseModel):
    file_id: Optional[int] = None
    original_file_name: Optional[str] = None
    original_file_size: Optional[float] = None
    original_file_type: Optional[str] = None
    original_file_path: Optional[str] = None

    converted_file_name: Optional[str] = None
    converted_file_size: Optional[float] = None
    converted_file_path: Optional[str] = None

    convert_type: Optional[str] = None
    file_status : Optional[StatusType] = None
    is_converted: Optional[bool] = None
    is_recent : Optional[bool] = None
    conversion_failed_reason : Optional[str] = None

    is_active: Optional[bool] = None
    is_deleted: Optional[bool] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    created_by_name: Optional[str] = None
    updated_by_name: Optional[str] = None
    created_by: Optional[int] = None
    updated_by: Optional[int] = None

    user_id: Optional[int] = None


# class UploadUrlItem(BaseModel):
#     upload_url: str
#     blob_name: str
#     file_id: int
#     converted_file_name: str
#     file_size: Optional[float]
#     conversion_type: str

# class GenerateUploadResponse(BaseModel):
#     upload_urls: List[UploadUrlItem]

