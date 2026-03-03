from sqlalchemy import Column, Integer, String, Boolean, DateTime,Text,Float,Enum
from datetime import datetime
from app.db.base import Base
import enum
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import INET

class StatusType(enum.Enum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILD = "FAILD"

class ConvertedType(enum.Enum):
    DICOM = "DICOM"
    NIFTI = "NIFTI" 
    NIFTI_JPEG = "NIFTI_JPEG"
    TIFF_JPEG = "TIFF_JPEG"
    DICOM_DEID = "DICOM_DEID"
    DICOM_JPEG = "DICOM_JPEG"
    NRRD_JPEG = "NRRD_JPEG"
    VIDEO_JPEG = "VIDEO_JPEG"
    DICOM_VIDEO = "DICOM_VIDEO"
    FILES_HDF5 = "FILES_HDF5"

    

class ImageFileModel(Base):
    __tablename__ = 'imageFiles'

    file_id = Column(Integer, primary_key=True, autoincrement=True)
    original_file_name = Column(String(255), nullable=True)
    original_file_size = Column(Float, nullable=True)
    original_file_type = Column(String(50), nullable=True)
    original_file_path = Column(String(255), nullable=True)

    converted_file_name = Column(String(255), nullable=True)
    converted_file_size = Column(Float, nullable=True)
    converted_file_path = Column(String(255), nullable=True)

    convert_type = Column(Enum(ConvertedType), nullable=True)
    file_status = Column(Enum(StatusType), nullable=True)
    is_converted = Column(Boolean, default=False)
    is_recent = Column(Boolean, default=False)
    conversion_failed_reason = Column(Text, nullable=True)


    is_active = Column(Boolean, default=False)
    is_deleted = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = Column(Integer)
    updated_by = Column(Integer)

    user_id = Column(Integer , nullable=True)

