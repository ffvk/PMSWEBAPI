import os
import io
import numpy as np
from datetime import datetime
from app.modules.imageFiles.imageFile_model import ImageFileModel, StatusType, ConvertedType
from fastapi import  UploadFile
from sqlalchemy.orm import Session
from fastapi.responses import JSONResponse
from typing import List, Optional
from app.modules.user.user_model import UserModel
from app.modules.userUsaseList.userUsaseList_model import UserUsaseListModel
import tifffile as tf
from sqlalchemy.exc import NoResultFound
from app.converter_files.tiff_jpeg import tiff2D_jpeg, tiffMultiPg_jpeg
from app.converter_files.dicom_de_identification import deIdentDcm2D_mf, deIdentDcmDir
# from app.converter_files.dicom_video import MFDICOM_Video
from app.core.config import settings
from app.utils.blob_helper import upload_file_in_chunks
import asyncio
from app.utils.logger_config import logger
import tempfile
import shutil
import zipfile
import py7zr




MAX_FILE_SIZE_MB = (settings.MAX_FILE_SIZE)


def create_user_folder_dirs(user_id: str):
    base_dir = f"app/uploads/files/{user_id}"
    original_img_dir = os.path.join(base_dir, "original_img")
    converted_img_dir = os.path.join(base_dir, "converted_img")
    failed_img_dir = os.path.join(base_dir, "convert_failed_img")

    os.makedirs(original_img_dir, exist_ok=True)
    os.makedirs(converted_img_dir, exist_ok=True)
    os.makedirs(failed_img_dir, exist_ok=True)

    return original_img_dir, converted_img_dir, failed_img_dir



def create_converted_file_record(
    file: UploadFile,
    originalFile_size_mb: float,
    original_path: str,
    converted_type: str,
    converted_filename: str,
    converted_file_path: str,
    convertedFile_size_mb: float,
    file_status:StatusType,
    is_converted:bool,
    is_recent:bool,
    current_user: UserModel,
    db: Session
) -> ImageFileModel:
    
    try:
        logger.info(f"Creating converted file record for: {file.filename} by user ID: {current_user.user_id}")
        new_file = ImageFileModel(
            # Let file_id auto-increment
            user_id=current_user.user_id,
            original_file_name=file.filename,
            original_file_size=originalFile_size_mb,
            # original_file_type=file.content_type,
            original_file_type=os.path.splitext(file.filename)[1][1:].lower(),
            original_file_path=original_path,
            converted_file_name=converted_filename,
            converted_file_size=convertedFile_size_mb,  # Update with actual size if needed
            convert_type=ConvertedType(converted_type),
            converted_file_path=converted_file_path,
            file_status=file_status,
            is_converted=is_converted,
            is_recent=is_recent,
            is_active=False,
            is_deleted=False,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
            created_by=current_user.user_id,  # Set to current user ID
            updated_by=current_user.user_id 
        )
        logger.debug(f"File record data: "
                     f"original_size={originalFile_size_mb}MB, converted_size={convertedFile_size_mb}MB, "
                     f"converted_type={converted_type}, path={converted_file_path}, status={file_status}")
        
        db.add(new_file)
        db.commit()
        db.refresh(new_file)

        logger.info(f"Created file record for {file.filename}")
        logger.info(f"Successfully created file record in DB : {new_file}")
        return new_file
    
    except Exception as e:
        logger.error(f"Failed to create file record for {file.filename}: {str(e)}")
        db.rollback()
        raise Exception(f"Failed to create file record: {str(e)}")



def check_total_file_size(files: List[UploadFile], max_size_mb: float = MAX_FILE_SIZE_MB ) -> JSONResponse | None:
    total_size_mb = 0
    logger.info(f"Checking total file size for {len(files)} files with max limit of {max_size_mb}MB")
    for file in files:
        file.file.seek(0, os.SEEK_END)
        total_size_mb += file.file.tell() / (1024 * 1024)
        file.file.seek(0)
        logger.debug(f"File '{file.filename}' size: {total_size_mb:.2f}MB")
    
    logger.info(f"Total size of all files: {total_size_mb:.2f}MB")

    if total_size_mb > max_size_mb:
        logger.warning( f"Total size of all uploaded files ({total_size_mb:.2f}MB) exceeds {max_size_mb}MB limit.")
        return JSONResponse(
            status_code=413,
            content={"detail": f"Total size of all uploaded files exceeds {max_size_mb}MB limit."}
        )
    logger.debug("Total file size check passed")
    return None



async def tiff_to_jpeg_conversion(file_data: bytes, file_ext: str, converted_img_path: str) -> dict:
    """
    Convert a TIFF file to JPEG and upload the result in chunks.
    """
    logger.info(f"Starting TIFF to JPEG conversion for {file_ext} file")
    logger.debug(f"Input file size: {len(file_data)} bytes")
    logger.debug(f"Target output path: {converted_img_path}")

    if file_ext not in ['.tif', '.tiff']:
        logger.error("Only TIFF files can be converted to JPEG in TIFF-to-JPEG mode.")
        return {"error": "Only TIFF files can be converted to JPEG in TIFF-to-JPEG mode."}

    try:
        logger.info("Reading TIFF file data")
        # Read TIFF data
        tiff_stream = io.BytesIO(file_data)
        image = tf.imread(tiff_stream)
        image_arr = np.array(image)
        logger.info(f"Loaded TIFF array with shape: {image_arr.shape}")
        
        # Base path without extension
        base_converted_path = converted_img_path.rstrip('.jpeg')
        converted_type = "TIFF_JPEG"
        logger.debug(f"Base conversion path: {base_converted_path}")
        
        if len(image_arr.shape) == 2 or (len(image_arr.shape) == 3 and image_arr.shape[2] == 3):  # Grayscale or color image
            logger.info("Processing 2D TIFF (grayscale/RGB) to JPEG conversion")
            final_blob_path = base_converted_path + '.jpeg'
            logger.debug(f"Single JPEG output path: {final_blob_path}")

            jpeg_bytes = tiff2D_jpeg.tiff2D_jpeg(image_arr, final_blob_path)
            logger.info(f"Generated JPEG of size: {len(jpeg_bytes)} bytes")

            await upload_file_in_chunks(jpeg_bytes, final_blob_path, len(jpeg_bytes))
            logger.info(f"Successfully uploaded JPEG to: {final_blob_path}")

            size = round(len(file_data) / (1024 * 1024), 4)
            filename = os.path.basename(final_blob_path)
        else: 
            logger.info("Processing multi-page TIFF to JPEG conversion") # Multi-page image
            zip_bytes, final_blob_path = tiffMultiPg_jpeg.tiffMulti_jpeg(image_arr, base_converted_path)
            logger.info(f"Generated ZIP archive of size: {len(zip_bytes)} bytes")

            await upload_file_in_chunks(zip_bytes, final_blob_path, len(zip_bytes))
            logger.info(f"Successfully uploaded ZIP archive to: {final_blob_path}")

            size = round(len(file_data) / (1024 * 1024), 4)
            filename = os.path.basename(final_blob_path)
        
        return {
            "size": size,
            "converted_filename": filename,
            "converted_type": converted_type,
            "converted_blob_path": final_blob_path
        }
    except Exception as e:
        logger.error(f"TIFF conversion failed: {str(e)}")
        return {"error": str(e)}


def is_segmentation_file(data: np.ndarray) -> bool:
    """Check if a 3D NRRD image is likely a segmentation file."""
    value_range = data.max() - data.min()
    unique_values = np.unique(data)

    logger.info(f"Checking segmentation — Shape: {data.shape}, Value Range: {value_range}, Unique Values: {unique_values}")

    return bool(value_range <= 10 and len(unique_values) <= 10)


async def dicom_deidentify_conversion(file_data, file_ext, converted_img_path):
    logger.info("Starting DICOM de-identification process")
    if file_ext.lower() not in ['.dcm','.zip', '.7z']:
        logger.warning("Invalid file extension for de-identification")
        return {"error": "Only DICOM files can be converted to DE-ID in DICOM-to-DEID mode."}

    try:
        if not file_data:
            logger.error("Received empty DICOM file data")
            return {"error": "Downloaded DICOM file is empty or invalid."}

        # Temp directory to hold extracted DICOM files
        temp_dir = tempfile.mkdtemp()

        if file_ext.lower() == '.dcm':
            # Single file: save to temp_dir
            dcm_path = os.path.join(temp_dir, "input.dcm")
            with open(dcm_path, "wb") as f:
                f.write(file_data)

        elif file_ext.lower() == '.zip':
            with zipfile.ZipFile(io.BytesIO(file_data), 'r') as zip_ref:
                zip_ref.extractall(temp_dir)

        elif file_ext.lower() == '.7z':
            with py7zr.SevenZipFile(io.BytesIO(file_data), mode='r') as archive:
                archive.extractall(path=temp_dir)

        logger.info(f"Extracted files to {temp_dir}")
        
        # Call the directory deidentify function
        zip_bytes, final_blob_path, num_slices = await asyncio.to_thread(
            deIdentDcmDir.deidentify,
            temp_dir,
            converted_img_path
        )

        await upload_file_in_chunks(zip_bytes, final_blob_path, len(zip_bytes))
        logger.info(f"Uploaded ZIP of de-identified files to: {final_blob_path}")

        # Cleanup temp dir
        shutil.rmtree(temp_dir, ignore_errors=True)

        size = round(len(file_data) / (1024 * 1024), 4)
        filename = os.path.basename(final_blob_path)
        converted_type = "DICOM_DEID"

        return {
            "size": size,
            "converted_filename": filename,
            "converted_type": converted_type,
            "converted_blob_path": final_blob_path,
            "num_slices": num_slices
        }

    except Exception as e:
        logger.error(f"DICOM de-identification failed: {str(e)}")
        return {"error": str(e)}
    
    # try:
    #     # Download file from blob
       
    #     if not file_data:
    #         logger.error(f"Received empty DICOM file data {file_data}")
    #         return {"error": "Downloaded DICOM file is empty or invalid."}
        
    #     # Validate DICOM file
    #     input_stream = io.BytesIO(file_data)
    #     input_stream.seek(0)
    #     num_slices = None  

    #     if os.path.isdir(converted_img_path):
    #        logger.info(f"Processing directory for de-identification: {converted_img_path}")   
    #        zip_bytes, final_blob_path, num_slices = await asyncio.to_thread (deIdentDcmDir.deidentify, input_stream, converted_img_path)
    #        await upload_file_in_chunks(zip_bytes, final_blob_path, len(zip_bytes))
    #        logger.info(f"Uploaded ZIP of de-identified files to: {final_blob_path}")
                
    #     else:
    #         logger.info("Processing single DICOM file for de-identification")
    #         final_blob_path = converted_img_path + '.dcm'
    #         jpeg_bytes = deIdentDcm2D_mf.deidentify_2D(input_stream, converted_img_path)
    #         await upload_file_in_chunks(jpeg_bytes, final_blob_path, len(jpeg_bytes))
    #         logger.info(f"Uploaded de-identified file to: {final_blob_path}")
                
                


    #     size = round(len(file_data) / (1024 * 1024), 4)
    #     filename = os.path.basename(final_blob_path)
    #     converted_type = "DICOM_DEID"

    #     logger.info(f"DICOM de-identification completed successfully: {filename}{converted_type}")

    #     return {
    #         "size": size,
    #         "converted_filename": filename,
    #         "converted_type": converted_type,
    #         "converted_blob_path": final_blob_path,
    #         "num_slices": num_slices
            
    #     }

    # except Exception as e:
    #     logger.error(f"DICOM de-identification failed for : {str(e)}")
    #     return {"error": str(e)}
    
    

# async def dicom_video_conversion(file_data, converted_img_path,):
#     logger.info("Starting dicom to video process")

#     try:
#         # Validate DICOM file
#         input_stream = io.BytesIO(file_data)
#         input_stream.seek(0)
#         num_slices = None


#         logger.info("Processing Multi DICOM file for video")
#         final_blob_path = await MFDICOM_Video.mfdicom_to_video(input_stream, converted_img_path, )

#         if not final_blob_path:
#             raise ValueError("Please make sure the DICOM file is a valid multi-frame DICOM.")

#         size = round(len(file_data) / (1024 * 1024), 4)
#         filename = os.path.basename(final_blob_path)
#         converted_type = "DICOM_VIDEO"

#         logger.info(f"DICOM to video completed successfully: {filename} ({converted_type})")

#         return {
#             "size": size,
#             "converted_filename": filename,
#             "converted_type": converted_type,
#             "converted_blob_path": final_blob_path,
#         }

#     except Exception as e:
#         logger.error(f"DICOM to video failed: {str(e)}")
#         return {"error": str(e)}
    


def save_converted_file_record(file, original_img_path, converted_type, converted_filename,
                                converted_img_path, file_size_mb, converted_file_size_mb,file_status,is_converted,is_recent, current_user, db):
    
    logger.info(f"Attempting to save converted file record for: {converted_filename}")
    logger.debug(f"Conversion details - Original: {original_img_path}, Type: {converted_type}, ")
                     
    result = create_converted_file_record(
        file=file,
        originalFile_size_mb=file_size_mb,
        original_path=original_img_path,
        converted_type=converted_type,
        converted_filename=converted_filename,
        converted_file_path=converted_img_path,
        convertedFile_size_mb=converted_file_size_mb,
        file_status=file_status,
        is_converted=is_converted,
        is_recent=is_recent,
        current_user=current_user,
        db=db
    )

    logger.info(f"Successfully saved converted file record for: {converted_filename}")
    return result

def update_converted_file_record(file_id, original_img_path, converted_type, converted_filename,
                                  converted_img_path, file_size_mb, converted_file_size_mb,file_status,
                                  is_converted, is_recent, current_user, db ):
    try:
        logger.info(f"Attempting to update file record for file_id: {file_id} (User: {current_user.user_id})")
        logger.debug(f"Update details - Type: {converted_type}, "
                    f"Original size: {file_size_mb}MB, Converted size: {converted_file_size_mb}MB, "
                    f"Status: {file_status}")
        # Get the most recent record for the current user
        recent_record = db.query(ImageFileModel).filter_by(
            user_id=current_user.user_id,
            file_id=file_id,
            is_recent=True
        ).first()

        # Update fields
        # recent_record.file = file
        recent_record.original_file_size = file_size_mb
        recent_record.original_file_path = original_img_path
        recent_record.convert_type = converted_type
        recent_record.converted_file_name = converted_filename
        recent_record.converted_file_path = converted_img_path
        recent_record.converted_file_size = converted_file_size_mb
        recent_record.file_status = file_status
        recent_record.is_converted = is_converted
        recent_record.is_recent = is_recent
        

        db.commit()
        db.refresh(recent_record)

        logger.info(f"Successfully updated record for file_id: {file_id} (Record : {recent_record})")
        return recent_record

    except NoResultFound:
        logger.error(f"Record not found for file_id: {file_id} (User: {current_user.user_id})", exc_info=True)
        return None 
    
    
    
def handle_failed_conversion( new_file, current_user, db, failed_reason: Optional[str] = None):
    logger.info(f"Handling failed conversion for file_id: {new_file.file_id}, user_id: {current_user.user_id}")
    try:
        recent_record = db.query(ImageFileModel).filter_by(
            user_id=current_user.user_id,
            file_id=new_file.file_id,
            is_recent=True
        ).first()

        if recent_record:
            logger.debug(f"Found recent record to mark as failed: {recent_record}")
            recent_record.file_status = StatusType.FAILD
            recent_record.is_converted = True
            recent_record.is_recent = False
            if failed_reason:
                recent_record.conversion_failed_reason = failed_reason

            db.commit()
            db.refresh(recent_record)
            logger.info(f"Successfully updated record status to FAILED for file_id: {new_file.file_id}")

    except NoResultFound:
        logger.warning(f"No recent record found for file_id: {new_file.file_id}, user_id: {current_user.user_id}")
        return None 

    

def save_user_usage(file_id, current_user, db):
    logger.info(f"Handling saving file: user_id: {current_user.user_id}")

    new_usage = UserUsaseListModel(
        user_id=current_user.user_id,
        file_id=file_id,
        subscription_plan_id=current_user.subscription_plan_id,
        is_plan_renew=True,
        created_by=current_user.user_id,
    )
    logger.info(f"Successfully save data: {new_usage}")

    db.add(new_usage)
    db.commit()
    db.refresh(new_usage)
    logger.info(f"Successfully save record: {new_usage}")
    return new_usage


def uploaded_file_response(new_file, new_usage, converted_img_path, original_img_path, selected_type, file_ext, slice_paths):
    logger.info(f"Handling upload file response: new_file: {new_file}")

    converted_file_data = {
        "name": new_file.converted_file_name,
        "size_MB": round(new_file.converted_file_size, 2),
        "type": new_file.convert_type,
        "path": converted_img_path  
    }

    logger.info(f"Successfully upload data: {converted_file_data}")

    if selected_type in [ConvertedType.NIFTI.value, "NIFTI-to-JPEG"] and file_ext in ['.nii', '.nii.gz']:
        converted_file_data["folder_path"] = converted_img_path
        converted_file_data["slice_paths"] = slice_paths

    logger.info(f"Selected type: {selected_type}")
    logger.info(f"Successfully upload data: {converted_file_data}")
    
    return {
        "file_id": new_file.file_id,
        "original_file": {
            "name": new_file.original_file_name,
            "size_MB": round(new_file.original_file_size, 2),
            "type": new_file.original_file_type,
            "path": original_img_path
        },
        "converted_file": converted_file_data,
        "user_usase_list_id": new_usage.user_usase_list_id,
    }




