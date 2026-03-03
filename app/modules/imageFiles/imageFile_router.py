import asyncio
from fastapi import APIRouter, Depends, Query,File, UploadFile, Form, HTTPException,status
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.utils.auth import get_current_user
from typing import List,Optional
import os, io
import pydicom
import zipfile
from app.modules.user.user_model import UserModel
from app.modules.imageFiles.imageFile_model import ImageFileModel, ConvertedType, StatusType
from app.modules.imageFiles.imageFile_service import check_total_file_size, save_converted_file_record, save_user_usage, uploaded_file_response, tiff_to_jpeg_conversion, dicom_deidentify_conversion,  update_converted_file_record
from fastapi.responses import  JSONResponse, StreamingResponse
from app.converter_files.jpg_dicom.jpg_dicom import convert_image_to_dicom
from app.utils.blob_helper import upload_file_to_blob, list_all_blobs, download_blob_to_bytes, upload_file_in_chunks
from datetime import datetime,timedelta
from PIL import Image
import nibabel as nib
import tempfile
from urllib.parse import unquote
from app.core.config import settings
from azure.storage.blob import BlobServiceClient
from app.converter_files.video_jpeg.video_jpeg import video_to_jpegs
import tifffile as tf
import cv2
import nrrd
from app.convertion_types.nrrd_to_jpeg import nrrd_jpeg_conversion
from app.convertion_types.dicom_to_jpeg import dicom_jpeg_conversion
from app.convertion_types.nifti_to_jpeg import nifti_to_jpeg_conversion
from app.convertion_types.nifti_to_dicom import nifti_to_dicom_conversion
from app.modules.imageFiles.imageFile_service import handle_failed_conversion, is_segmentation_file
from app.converter_files.files_hdf5.files_hdf5 import convert_files_to_hdf5, convert_to_dataframe
from app.converter_files.dicom_video_updateV.dcm_video import dicom_video_conversion
from app.utils.logger_config import logger
import shutil
from sqlalchemy import and_
from fastapi.responses import StreamingResponse
import zipstream




router = APIRouter()

# Azure Blob Storage setup
AZURE_STORAGE_CONNECTION_STRING = settings.AZURE_STORAGE_CONNECTION_STRING
AZURE_CONTAINER_NAME = settings.AZURE_STORAGE_CONTAINER_NAME

if not AZURE_STORAGE_CONNECTION_STRING:
    raise ValueError("AZURE_STORAGE_CONNECTION_STRING is not set in environment variables")

blob_service_client = BlobServiceClient.from_connection_string(AZURE_STORAGE_CONNECTION_STRING)
container_client = blob_service_client.get_container_client(AZURE_CONTAINER_NAME)




FILE_SIZE_THRESHOLD = 5 * 1024 * 1024  # 5 MB threshold for chunking
MAX_FILE_SIZE = 300 * 1024 * 1024


@router.post("/multipleFile_upload/")
async def convert_multiple_to_DICOM(
    files: List[UploadFile] = File(...),
    selected_type: str = Form(...),
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    logger.info(f"User {current_user.email} started upload. Total files: {len(files)}, Selected type: {selected_type}")
    uploaded_files = []

    size_check_response = check_total_file_size(files)
    if size_check_response:
        logger.warning(size_check_response.body.decode())
        logger.warning(f"File size check failed for user {current_user.email}")
        return size_check_response

    async def process_file(file: UploadFile):
        try:
            logger.info(f"Processing file: {file.filename}")
            # Offload file size calculation to a thread
            file_size = await asyncio.to_thread(lambda: file.size if file.size else 0)
            file_size_mb = file_size / (1024 * 1024)
            # file_ext = os.path.splitext(file.filename)[1].lower()
            file_extension = os.path.splitext(file.filename)[1].lower()


            # Read file data for validation and reuse
            file_data = await file.read()
            file_size = len(file_data)
            # file_size_mb = file_size / (1024 * 1024)

            logger.info(f"File received: {file.filename}, size: {file_size / (1024*1024):.2f} MB")

            
            if not file_data:
                logger.warning(f"Empty file uploaded: {file.filename}")
                return {"filename": file.filename, "detail": "File is empty"}

            # Validate file asynchronously
            try:

                filename = file.filename.lower()

                if filename.endswith(".nii.gz"):
                    file_ext = ".nii.gz"
                elif filename.endswith(".nii"):
                    file_ext = ".nii"
                else:
                    file_ext = file_extension

                if file_ext  in ['.nii', '.nii.gz',]:
                    logger.info(f"Validating NIfTI file: {file.filename}")
                    with tempfile.NamedTemporaryFile(suffix=file_ext, delete=False) as temp_nifti:
                        await asyncio.to_thread(temp_nifti.write, file_data)
                        temp_nifti_path = temp_nifti.name
                    try:
                        nifti_img = await asyncio.to_thread(nib.load, temp_nifti_path)
                        _ = nifti_img.get_fdata()
                    except Exception as e:
                        logger.error(f"Invalid NIfTI file: {file.filename}, error: {str(e)}")
                        return {"filename": file.filename, "detail": f"Invalid NIfTI file: {str(e)}"}
                    finally:
                        await asyncio.to_thread(os.remove, temp_nifti_path)

                elif file_ext == '.dcm':
                    logger.info(f"Validating DICOM file: {file.filename}")
                    try:
                        await asyncio.to_thread(pydicom.dcmread, io.BytesIO(file_data), stop_before_pixels=True)
                    except Exception as e:
                        logger.error(f"Invalid DICOM file: {file.filename}, error: {str(e)}")
                        return {"filename": file.filename, "detail": f"Invalid DICOM file: {str(e)}"}
                    
                elif file_ext in ['.zip', '.7z']:
                    logger.info(f"Skipping validation for archive file: {file.filename}")

                elif file_ext in ['.tif', '.tiff']:
                    logger.info(f"Validating TIFF file: {file.filename}")
                    try:
                        await asyncio.to_thread(tf.imread, io.BytesIO(file_data))
                    except Exception as e:
                        logger.error(f"Invalid TIFF file: {file.filename}, error: {str(e)}")
                        return {"filename": file.filename, "detail": f"Invalid TIFF file: {str(e)}"}
                    
                elif file_ext in ['.nrrd']:
                    logger.info(f"Validating NRRD file: {file.filename}")
                    try:
                        with tempfile.NamedTemporaryFile(suffix=file_ext, delete=False) as temp_nrrd:
                            await asyncio.to_thread(temp_nrrd.write, file_data)
                            temp_nrrd_path = temp_nrrd.name
                        try:
                            # Try reading the file with the nrrd module
                            await asyncio.to_thread(nrrd.read, temp_nrrd_path)
                        except Exception as e:
                            logger.error(f"Invalid NRRD file: {file.filename}, error: {str(e)}")
                            return {"filename": file.filename, "detail": f"Invalid NRRD file: {str(e)}"}
                        finally:
                            await asyncio.to_thread(os.remove, temp_nrrd_path)
                    except Exception as e:
                        logger.error(f"NRRD file validation error: {file.filename}, error: {str(e)}")
                        return {"filename": file.filename, "detail": f"NRRD file validation error: {str(e)}"}
                    

                elif file_ext in ['.mp4', '.avi', '.mov', '.mkv']:
                    logger.info(f"Validating video file: {file.filename}")
                    try:
                        with tempfile.NamedTemporaryFile(suffix=file_ext, delete=False) as temp_video:
                            await asyncio.to_thread(temp_video.write, file_data)
                            temp_video_path = temp_video.name
                        try:
                            cap = await asyncio.to_thread(cv2.VideoCapture, temp_video_path)
                            if not cap.isOpened():
                                raise ValueError("Unable to open video file.")
                            cap.release()
                        finally:
                            await asyncio.to_thread(os.remove, temp_video_path)
                    except Exception as e:
                        logger.error(f"Invalid video file: {file.filename}, error: {str(e)}")
                        return {"filename": file.filename, "detail": f"Invalid video file: {str(e)}"}
                    

                elif file_ext in ['.csv', '.tsv', '.json', '.xlsx']:
                    logger.info(f"Validating structured data file: {file.filename}")
                    try:
                        # Save uploaded file temporarily
                        with tempfile.NamedTemporaryFile(suffix=file_ext, delete=False) as temp_file:
                            await asyncio.to_thread(temp_file.write, file_data)
                            temp_file_path = temp_file.name

                        try:
                            df = await asyncio.to_thread(convert_to_dataframe, temp_file_path)
                            logger.info(f"{file.filename} is a valid structured file with {len(df)} rows and {len(df.columns)} columns.")
                        except Exception as e:
                            logger.error(f"Invalid structured file: {file.filename}, error: {str(e)}")
                            return {"filename": file.filename, "detail": f"Invalid structured file: {str(e)}"}

                    except Exception as e:
                        logger.error(f"Invalid structured file: {file.filename}, error: {str(e)}")
                        return {"filename": file.filename, "detail": f"Invalid structured file: {str(e)}"}


                elif file_ext in ['.jpg', '.jpeg', '.png', '.bmp']:
                    # Only now validate image
                    logger.info(f"Validating image file: {file.filename}")
                    def verify_image(data):
                        img = Image.open(io.BytesIO(data))
                        img.verify()
                        img.close()

                    await asyncio.to_thread(verify_image, file_data)

                else:
                    logger.warning(f"Unsupported file type for validation: {file.filename}")
                    return {"filename": file.filename, "detail": f"Unsupported file extension: {file_ext}"}
                            # else:
                #     logger.info(f"Validating image file: {file.filename}")
                #     def verify_image(data):
                #         img = Image.open(io.BytesIO(data))
                #         img.verify()
                #         img.close()
                    
                #     await asyncio.to_thread(verify_image, file_data)
            except Exception as e:
                logger.error(f"Invalid file: {file.filename}, error: {str(e)}")
                return {"filename": file.filename, "detail": f"Invalid file: {str(e)}"}
            

            logger.info(f"Saving conversion record for file: {file.filename}")

            original_img_path = f"{current_user.user_id}/{selected_type}/original_img/{file.filename}"
            timestamp = datetime.now().strftime("%Y-%m-%d %H%M%S")
            filename_without_ext = os.path.splitext(file.filename)[0]
            new_filename = f"{filename_without_ext}_{timestamp}_Converted"
            converted_img_path = f"{current_user.user_id}/{selected_type}/converted_img/{new_filename}"

            slice_paths = []
            converted_file_size_mb = 0
            converted_type = ConvertedType(selected_type)
            converted_filename = new_filename

            is_converted = False
            is_recent = True
            file_status = StatusType.PROCESSING
            
            logger.info(f"Attempting to first save conversion record for file: {file.filename}")

            new_file = save_converted_file_record(
                file, original_img_path, converted_type, converted_filename,
                converted_img_path, file_size_mb, converted_file_size_mb,file_status, is_converted, is_recent, current_user, db
            )
            
            logger.info(f"Successfully saved first conversion record. File ID: {new_file.file_id}, File: {converted_filename},is_convert: {is_converted}")
            
            # Upload original file to blob  
            if file_size < MAX_FILE_SIZE:    
                if file_size > FILE_SIZE_THRESHOLD:
                    logger.info(f"Uploading large file in chunks: {file.filename}")
                    # Reset file pointer for chunked upload
                    # await file.seek(0)
                    await upload_file_in_chunks(file_data, original_img_path, file_size)
                else:
                    logger.info(f"Uploading file to blob: {file.filename}")

                    await asyncio.to_thread(upload_file_to_blob, file_data, original_img_path, file_ext)

            logger.info(f"Starting conversion for {file.filename} as {selected_type}")
            
            # Conversion Logic
            if selected_type == ConvertedType.DICOM.value:
                logger.info(f"Starting conversion for {file.filename} as {selected_type}")

                try:
                    converted_img_path = converted_img_path + '.dcm'
                    converted_file_size_mb = await asyncio.to_thread(convert_image_to_dicom, file_data, converted_img_path)
                    converted_filename = os.path.basename(converted_img_path.rstrip('.dcm') + '.dcm')

                    logger.info(f"Finished conversion for {file.filename} as {selected_type} | Size: {converted_file_size_mb:.2f}MB | User: {current_user.email}")
                except Exception as e:
                    logger.error(f"{selected_type} conversion failed for {file.filename}: {str(e)}")
                    handle_failed_conversion(new_file, current_user, db,failed_reason=str(e))
                    return {"filename": file.filename, "detail": f"DICOM conversion failed: {str(e)}"}

            elif selected_type == "NIFTI":   
                logger.info(f"Starting conversion for {file.filename} as {selected_type}")

                try:
                    result = await nifti_to_dicom_conversion( file_data, file_ext, converted_img_path)
                except Exception as e:
                    logger.error(f"{selected_type} conversion failed for {file.filename}: {str(e)}")
                    handle_failed_conversion(new_file, current_user, db,failed_reason=str(e))
                    return {"filename": file.filename, "error": str(e)}

                
                converted_file_size_mb = result["size"]
                num_slices = result["num_slices"]
                converted_filename = result["converted_filename"]
                slice_paths = [f"{converted_img_path}slice_{i:03d}.dcm" for i in range(num_slices)]
                converted_img_path = result["converted_blob_path"]
                
                logger.info(f"Finished conversion for {file.filename} as {selected_type} | Size: {converted_file_size_mb:.2f}MB | User: {current_user.email}")

            elif selected_type == "NIFTI_JPEG":
                logger.info(f"Starting conversion for {file.filename} as {selected_type}")

                try:
                    result = await nifti_to_jpeg_conversion( file_data, file_ext, converted_img_path)
                except Exception as e:
                    logger.error(f"{selected_type} conversion failed for {file.filename}: {str(e)}")
                    handle_failed_conversion(new_file, current_user, db, failed_reason=str(e))

                    return {"filename": file.filename, "error": str(e)}

                converted_file_size_mb = result["size"]
                num_slices = result["num_slices"]
                converted_filename = result["converted_filename"]
                slice_paths = [f"{converted_img_path}slice_{i:03d}.jpeg" for i in range(num_slices)]
                converted_type = result["converted_type"]
                converted_img_path = result["converted_blob_path"]

                logger.info(f"Finished conversion for {file.filename} as {selected_type} | Size: {converted_file_size_mb:.2f}MB | User: {current_user.email}")

            elif selected_type == "TIFF_JPEG":
                logger.info(f"Starting conversion for {file.filename} as {selected_type}")

                result = await tiff_to_jpeg_conversion (file_data, file_ext, converted_img_path)
                if "error" in result:
                    logger.error(f"{selected_type} conversion failed for {file.filename}: {str(e)}")
                    handle_failed_conversion(new_file, current_user, db, failed_reason=str(e))

                    return {"filename": file.filename, "detail": result["error"]}

                converted_file_size_mb = result["size"]
                converted_filename = result["converted_filename"]
                converted_type = result["converted_type"]
                converted_img_path = result["converted_blob_path"]

                logger.info(f"Finished conversion for {file.filename} as {selected_type} | Size: {converted_file_size_mb:.2f}MB | User: {current_user.email}")

            elif selected_type == "DICOM_DEID":
                logger.info(f"Starting conversion for {file.filename} as {selected_type}")

                result = await dicom_deidentify_conversion(file_data, file_ext, converted_img_path)
                if "error" in result:
                    logger.error(f"{selected_type} conversion failed for {file.filename}: {str(e)}")
                    handle_failed_conversion(new_file, current_user, db, failed_reason=str(e))

                    return {"filename": file.filename, "detail": result["error"]}

                converted_file_size_mb = result["size"]
                converted_filename = result["converted_filename"]
                converted_type = result["converted_type"]
                converted_img_path = result["converted_blob_path"]
                num_slices = result["num_slices"]

                logger.info(f"Finished conversion for {file.filename} as {selected_type} | Size: {converted_file_size_mb:.2f}MB | User: {current_user.email}")
                
                
            elif selected_type == "DICOM_JPEG":
                logger.info(f"Starting conversion for {file.filename} as {selected_type}")

                try:
                    result = await dicom_jpeg_conversion(file_data, converted_img_path)
                except Exception as e:
                    logger.error(f"{selected_type} conversion failed for {file.filename}: {str(e)}")
                    handle_failed_conversion(new_file, current_user, db, failed_reason=str(e))
                    return {
                        "filename": file.filename,
                        "error": str(e)  # Return the actual cause of failure
                    }

                converted_file_size_mb = result["size"]
                converted_filename = result["converted_filename"]
                converted_type = result["converted_type"]
                converted_img_path = result["converted_blob_path"]
                num_slices = result["num_slices"]

                logger.info(f"Finished conversion for {file.filename} as {selected_type} | Size: {converted_file_size_mb:.2f}MB | User: {current_user.email}")


            elif selected_type == "NRRD_JPEG":
                logger.info(f"Starting conversion for {file.filename} as {selected_type}")
                
                try:
                    result = await nrrd_jpeg_conversion(file_data, converted_img_path)
                except Exception as e:
                    logger.error(f"{selected_type} conversion failed for {file.filename}: {str(e)}")
                    handle_failed_conversion(new_file, current_user, db, failed_reason=str(e))
                                
                    return {"filename": file.filename, "error": str(e)}

                converted_file_size_mb = result["size"]
                converted_filename = result["converted_filename"]
                converted_type = result["converted_type"]
                converted_img_path = result["converted_blob_path"]
                # num_slices = result["num_slices"]
                logger.info(f"Finished conversion for {file.filename} as {selected_type} | Size: {converted_file_size_mb:.2f}MB | User: {current_user.email}")

            
            
            elif selected_type == "DICOM_VIDEO":
                logger.info(f"Starting conversion for {file.filename} as {selected_type}")
                
                result = await dicom_video_conversion(file_data, converted_img_path)
                if "error" in result:
                    logger.error(f"{selected_type} conversion failed for {file.filename}: {result['error']}")
                    handle_failed_conversion(new_file, current_user, db, failed_reason=result["error"]) #failed_reason=str(e)
                                
                    return {"filename": file.filename, "detail": result["error"]}

                converted_file_size_mb = result["size"]
                converted_filename = result["converted_filename"]
                converted_type = result["converted_type"]
                converted_img_path = result["converted_blob_path"]
                # num_slices = result["num_slices"]
                logger.info(f"Finished conversion for {file.filename} as {selected_type} | Size: {converted_file_size_mb:.2f}MB | User: {current_user.email}")

            elif selected_type == "VIDEO_JPEG":
                logger.info(f"Starting conversion for {file.filename} as {selected_type}")

                try:
                    zip_bytes, final_blob_path = await asyncio.to_thread(video_to_jpegs, file_data, converted_img_path)
                    converted_file_size_mb = len(zip_bytes) / (1024 * 1024)
                    converted_img_path = final_blob_path

                    logger.info(f"Finished conversion for {file.filename} as {selected_type} | Size: {converted_file_size_mb:.2f}MB | User: {current_user.email}")
                except Exception as e:
                    logger.error(f"{selected_type} conversion failed for {file.filename}: {str(e)}")
                    handle_failed_conversion(new_file, current_user, db, failed_reason=str(e))
                    return {"filename": file.filename, "detail": f"VIDEO to JPEG conversion failed: {str(e)}"}
                  
            
            elif selected_type == "FILES_HDF5":
                logger.info(f"Starting conversion for {file.filename} as {selected_type}")

                hdf5_blob_path = converted_img_path + ".h5"
                # result = await asyncio.to_thread(convert_files_to_hdf5, file, hdf5_blob_path)

                # result = await convert_files_to_hdf5([file], hdf5_blob_path)

                with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file.filename)[1]) as tmp_file:
                    tmp_file.write(file_data)
                    tmp_file_path = tmp_file.name

                try:
                    result = await convert_files_to_hdf5([tmp_file_path], hdf5_blob_path)
                finally:
                    await asyncio.to_thread(os.remove, tmp_file_path)

                if "error" in result:
                    logger.error(f"{selected_type} conversion failed for {file.filename}: {result['error']}")
                    handle_failed_conversion(new_file, current_user, db, failed_reason=result["error"])

                    return {
                        "filename": file.filename,
                        "detail": result["error"]
                    }

                converted_file_size_mb = result["size"]
                converted_filename = result["converted_filename"]
                converted_type = result["converted_type"]
                converted_img_path = result["converted_blob_path"]

                logger.info(
                    f"Finished conversion for {file.filename} as {selected_type} | "
                    f"Size: {converted_file_size_mb:.2f}MB | User: {current_user.email}"
                )
                          

            else:
                logger.warning(f"Unsupported conversion type for {file.filename}: {selected_type}")
                return {
                    "filename": file.filename,
                    "detail": f"Unsupported conversion type: {selected_type}. Supported types: DICOM, NIFTI-to-DICOM, NIFTI-to-JPEG, TIFF-to-JPEG, NRRD-to-JPEG."
                }
                
            logger.info(f"Updating conversion record as completed: {file.filename}")

            is_converted = True
            is_recent = False

            new_file = update_converted_file_record(
                new_file.file_id, original_img_path, converted_type, converted_filename,
                converted_img_path, file_size_mb, converted_file_size_mb,file_status=StatusType.COMPLETED, is_converted= True, is_recent=False, current_user=current_user, db=db,

            )

            new_usage = save_user_usage(file_id=new_file.file_id, current_user=current_user, db=db)
            logger.info(f"Saving user usage for: {file.filename}")

            logger.info(f"Successfully processed file: {file.filename}")
            return uploaded_file_response(
                new_file=new_file,
                new_usage=new_usage,
                converted_img_path=converted_img_path,
                original_img_path=original_img_path,
                selected_type=selected_type,
                file_ext=file_ext,
                slice_paths=slice_paths
            )

        except Exception as e:
            logger.error(f"Unexpected error for {file.filename}: {str(e)}")

            update_converted_file_record(
                        new_file.file_id, original_img_path, converted_type, converted_filename,
                        converted_img_path, file_size_mb, converted_file_size_mb,
                        file_status=StatusType.FAILD, is_converted=False, is_recent=False,
                        current_user=current_user, db=db
                    )
            return {"filename": file.filename, "detail": f"Processing failed: {str(e)}"}

    # Process files concurrently
    tasks = [process_file(file) for file in files]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    for result in results:
        if isinstance(result, dict):
            uploaded_files.append(result)
        else:
            logger.error(f"Unexpected result type: {type(result)}")
            uploaded_files.append({"filename": "unknown", "detail": "Processing failed due to unexpected result"})

    # Determine the response message
    total_files = len(files)
    failed_files = sum(1 for file_info in uploaded_files if "detail" in file_info)

    if failed_files == total_files:
        logger.warning(f"All {total_files} file(s) failed to process for user {current_user.email}")
        if total_files == 1:
            message = f"1 file(s) failed to process: {uploaded_files[0]['detail']}"
        else:
            message = f"{failed_files} file(s) failed to process. Check details for more information."
        return JSONResponse(
            status_code=422,
            content={
                "message": message,
                "uploaded_files": uploaded_files,
            }
        )
    elif failed_files > 0:
        logger.warning(f"{failed_files} file(s) partially failed for user {current_user.email}")
        message = f"{failed_files} file(s) failed to process. Check details for more information."
    else:
        logger.info(f"All {total_files} file(s) successfully processed for user {current_user.email}")
        message = "Your file(s) processed successfully."

    return {
        "message": message,
        "uploaded_files": uploaded_files,
    }






@router.get("/downloads/{file_path:path}")
async def download_file(file_path: str):
    try:
        logger.info(f"Download request received for: {file_path}")
        # Decode the URL-encoded file path (e.g., spaces and special characters)
        file_path = unquote(file_path)

        is_folder = file_path.endswith('/') 

        if is_folder:
            logger.info(f"Detected folder download request for: {file_path}")
            zs = zipstream.ZipFile(mode='w', compression=zipstream.ZIP_DEFLATED)
            blob_list = list(container_client.list_blobs(name_starts_with=file_path))

            if not file_path.endswith('/'):
                file_path = f"{file_path}/"

            if not blob_list:
                logger.warning(f"No files found in folder: {file_path}")
                raise HTTPException(status_code=404, detail=f"No files found in folder: {file_path}")

            folder_name = file_path.strip('/').split('/')[-1]

            for blob in blob_list:
                blob_client = container_client.get_blob_client(blob.name)
                # Stream each file into the zip
                zs.write_iter(blob.name[len(file_path):], blob_client.download_blob().chunks())

            return StreamingResponse(
                zs,
                media_type="application/zip",
                headers={"Content-Disposition": f"attachment; filename={folder_name}.zip"}
            )
            # List all blobs in the folder
            # blob_list = container_client.list_blobs(name_starts_with=file_path)
            # blob_list = list(blob_list)  # Convert to list to check if empty

            # Create a ZIP file in memory
            # zip_buffer = io.BytesIO()
            # with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            #     folder_name = file_path.strip('/').split('/')[-1]  # Extract folder name
                
            #     for blob in blob_list:
            #         # Download each blob
            #         blob_data = await asyncio.to_thread(download_blob_to_bytes, blob.name)
            #         relative_path = blob.name[len(file_path):]
            #         zip_path = f"{folder_name}/{relative_path}"
            #         zip_file.writestr(zip_path, blob_data)

            # zip_buffer.seek(0)
            # # Create a ZIP filename based on the folder name
            # folder_name = file_path.strip('/').split('/')[-1]
            # zip_filename = f"{folder_name}.zip"

            # logger.info(f"Successfully created zip for folder: {file_path}")
            # return StreamingResponse(
            #     zip_buffer,
            #     media_type="application/zip",
            #     headers={"Content-Disposition": f"attachment; filename={zip_filename}"}
            # )
        else:

            blob_client = container_client.get_blob_client(file_path)
            stream = blob_client.download_blob()

            def file_iterator():
                for chunk in stream.chunks():
                    yield chunk

            return StreamingResponse(
                file_iterator(),
                media_type="application/octet-stream",
                headers={"Content-Disposition": f"attachment; filename={file_path.split('/')[-1]}"}
            )
            # logger.info(f"Detected single file download request for: {file_path}")
            # file_bytes = await asyncio.to_thread(download_blob_to_bytes,file_path)
            # if not file_bytes:
            #     logger.warning(f"File not found: {file_path}")
            #     raise HTTPException(status_code=404, detail="File not found.")

            # logger.info(f"Successfully prepared single file for download: {file_path}")
            # return StreamingResponse(
            #     io.BytesIO(file_bytes),
            #     media_type="application/octet-stream",
            #     headers={"Content-Disposition": f"attachment; filename={file_path.split('/')[-1]}"}
            # )

    except HTTPException as e:
        logger.warning(f"HTTP error during download for {file_path}: {e.detail}")
        raise e
    except Exception as e:
        logger.error(f"Unexpected error during download for {file_path}: {str(e)}")
        logger.error(f"Download Error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")




@router.get("/list-blobs")
async def list_blobs():
    list_all_blobs()
    return {"message": "Blobs printed in server console"}



@router.get("/get_all_converted_files/{user_id}")
async def get_all_converted_files_endpoint(
    user_id: int, 
    db: Session = Depends(get_db),
    page: int = 1,
    page_size: int =100,
    original_file_name:Optional[str]=None,
    converted_file_name: Optional[str]=None,
    convert_type: Optional[ConvertedType] = None,
    user_name : Optional[str] = None,
    file_status : Optional[StatusType] = None,
    ):

    logger.info(f"Fetching converted files for user_id={user_id}, page={page}, page_size={page_size}")
    skip = (page - 1) * page_size
    limit = page_size
    # First, fetch user role
    user = db.query(UserModel).filter(UserModel.user_id == user_id, UserModel.is_deleted == False).first()

    if not user:
        logger.warning(f"User with ID {user_id} not found or deleted.")
        return {"message": "User not found."}
    
    now = datetime.utcnow()
    time_threshold = now - timedelta(minutes=30)

    stale_files = (
        db.query(ImageFileModel)
        .filter(
            and_(
                ImageFileModel.file_status == StatusType.PENDING.value,
                ImageFileModel.created_at <= time_threshold,
                ImageFileModel.is_deleted == False
            )
        )
        .all()
    )

    if stale_files:
        logger.info(f"Found {len(stale_files)} stale 'in-progress' files older than 30 mins — updating them.")
        for file in stale_files:
            file.is_converted = False
            file.file_status = StatusType.FAILD.value
            file.conversion_failed_reason = file.conversion_failed_reason or "Conversion failed due to timeout or network issue."
            db.add(file)

        db.commit()
        logger.info("Stale in-progress files updated to failed status successfully.")

    query = db.query(ImageFileModel, UserModel)\
        .join(UserModel, ImageFileModel.user_id == UserModel.user_id)\
        .filter(ImageFileModel.is_deleted == False)
    
    # Apply filters
    if original_file_name:
        logger.info(f"Filtering by original_file_name: {original_file_name}")
        query = query.filter(ImageFileModel.original_file_name.ilike(f"%{original_file_name}%"))

    if converted_file_name:
        logger.info(f"Filtering by converted_file_name: {converted_file_name}")
        query = query.filter(ImageFileModel.converted_file_name.ilike(f"%{converted_file_name}%"))

    if convert_type:
        logger.info(f"Filtering by convert_type: {convert_type}")
        query = query.filter(ImageFileModel.convert_type == convert_type.value)

    if user_name:
        logger.info(f"Filtering by user_name: {user_name}")
        query = query.filter(
            (UserModel.first_name + " " + UserModel.last_name).ilike(f"%{user_name}%")
        )

    if file_status:
        logger.info(f"Filtering by file_status: {file_status}")
        query = query.filter(ImageFileModel.file_status == file_status.value)

    if user.role_id != 1:
        logger.info(f"User role_id={user.role_id} is not super admin. Restricting to own files.")
        query = query.filter(ImageFileModel.user_id == user_id)

    logger.info("User is super admin. Accessing all user data.")
    
    query = query.order_by(ImageFileModel.created_at.desc())
    total = query.count()
    results = query.offset(skip).limit(limit).all()

    # Super admin logic: get all converted files
    converted_files = []
    for file, user_info in results:
        # blob_relative_path = os.path.join(file.converted_file_path)
        
        # download_url = f"{blob_relative_path}"

        # user_full_name = f"{user_info.first_name} {user_info.last_name}" if user_info else "Unknown User"
        if file.converted_file_path:
            blob_relative_path = file.converted_file_path
            download_url = blob_relative_path
        else:
            logger.warning(f"File {file.file_id} has no converted_file_path yet (status={file.file_status})")
            blob_relative_path = ""
            download_url = None   # you can also set it to the original_file_path if you prefer

        user_full_name = f"{user_info.first_name} {user_info.last_name}" if user_info else "Unknown User"

        file_info = {
            "file_id": file.file_id,
            "converted_file_name": file.converted_file_name,
            "original_file_name": file.original_file_name,
            "download_url": download_url,
            "converted_file_size": file.converted_file_size,
            "convert_type": file.convert_type,
            "created_at": file.created_at,
            "is_converted": file.is_converted,
            "file_status":file.file_status,
            "conversion_failed_reason": file.conversion_failed_reason,
            
        }

        if user.role_id == 1:
            file_info["user_id"] = file.user_id
            file_info["user_name"] = user_full_name

        converted_files.append(file_info)

    if not converted_files:
        logger.info(f"No converted files found for user_id={user_id}")
        # return {"message": "No data found."}
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No data found"
    )

    logger.info(f"Retrieved {len(converted_files)} converted files for user_id={user_id}")
    return {"message": "Images retrieved successfully",
            "total": total,
            "page": page,
            "page_size": page_size,
            "converted_files": converted_files,}



@router.get("/get_converted_img/{file_id}")
async def get_dicom_file(file_id: int, db: Session = Depends(get_db)):
    try:
        logger.info(f"Fetching DICOM file for file_id={file_id}")
        file_record = db.query(ImageFileModel).filter(ImageFileModel.file_id == file_id).first()

        if not file_record:
            logger.warning(f"No file record found in DB for file_id={file_id}")
            raise HTTPException(status_code=404, detail="File not found in database.")

        # Construct the blob path where the converted file is stored
        blob_path = f"{file_record.user_id}/converted_img/{file_record.converted_file_name}"
        logger.info(f"Constructed blob path: {blob_path}")
        # Download the file bytes from blob storage
        file_bytes = download_blob_to_bytes(blob_path)

        if not file_bytes:
            logger.warning(f"DICOM file not found in blob storage at path: {blob_path}")
            raise HTTPException(status_code=404, detail="DICOM file not found in blob storage.")

        logger.info(f"DICOM file fetched successfully for file_id={file_id}")

        return StreamingResponse(
            io.BytesIO(file_bytes),
            media_type="application/dicom",
            headers={"Content-Disposition": f"attachment; filename={blob_path.split('/')[-1]}"}
        )

    except Exception as e:
        logger.error(f"Download Error for file_id={file_id}: {str(e)}")
        print(f"Download Error: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal Server Error")



@router.get("/get_multiple_converted_imgs/")
async def get_multiple_dicom_files(file_ids: List[int] = Query(...), db: Session = Depends(get_db)):
    logger.info(f"Fetching multiple DICOM files for file_ids={file_ids}")
    
    zs = zipstream.ZipFile(mode='w', compression=zipstream.ZIP_DEFLATED)
    
    files_added = 0
    for file_id in file_ids:
        file_record = db.query(ImageFileModel).filter(ImageFileModel.file_id == file_id).first()
        if not file_record:
            continue

        blob_path = file_record.converted_file_path
        is_folder = blob_path.endswith('/') or '.' not in blob_path.split('/')[-1]

        if is_folder:
            if not blob_path.endswith('/'):
                blob_path += '/'
            blob_list = list(container_client.list_blobs(name_starts_with=blob_path))
            folder_name = os.path.basename(blob_path.strip('/'))

            for blob in blob_list:
                blob_client = container_client.get_blob_client(blob.name)
                zs.write_iter(f"{folder_name}/{blob.name[len(blob_path):]}", blob_client.download_blob().chunks())
                files_added += 1
        else:
            blob_client = container_client.get_blob_client(blob_path)
            zs.write_iter(os.path.basename(blob_path), blob_client.download_blob().chunks())
            files_added += 1

    if files_added == 0:
        raise HTTPException(status_code=404, detail="No valid converted images found.")

    return StreamingResponse(
        zs,
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="converted_files.zip"'}
    )

# @router.get("/get_multiple_converted_imgs/")
# async def get_multiple_dicom_files(
#     file_ids: List[int] = Query(...),
#     db: Session = Depends(get_db)
# ):
#     logger.info(f"Fetching multiple DICOM files for file_ids={file_ids}")
    
#     # Collect files first
#     files_to_add = []
#     for file_id in file_ids:
#         file_record = db.query(ImageFileModel).filter(ImageFileModel.file_id == file_id).first()
#         if not file_record:
#             continue

#         blob_path = file_record.converted_file_path
#         is_folder = blob_path.endswith('/') or '.' not in blob_path.split('/')[-1]

#         if is_folder:
#             if not blob_path.endswith('/'):
#                 blob_path += '/'
#             blob_list = list(container_client.list_blobs(name_starts_with=blob_path))
#             folder_name = os.path.basename(blob_path.strip('/'))

#             for blob in blob_list:
#                 blob_data = download_blob_to_bytes(blob.name)
#                 relative_path = blob.name[len(blob_path):]
#                 zip_path = f"{folder_name}/{relative_path}"
#                 files_to_add.append((zip_path, blob_data))
#         else:
#             file_bytes = download_blob_to_bytes(blob_path)
#             if not file_bytes:
#                 continue
#             filename = os.path.basename(blob_path)
#             files_to_add.append((filename, file_bytes))

#     if not files_to_add:
#         raise HTTPException(status_code=404, detail="No valid converted images found.")

#     # Always build one outer zip
#     in_memory_zip = io.BytesIO()
#     with zipfile.ZipFile(in_memory_zip, mode="w", compression=zipfile.ZIP_DEFLATED) as outer_zip:

#         if len(files_to_add) == 1:
#             # --- CASE A: one file ---
#             filename, file_bytes = files_to_add[0]
#             file_stream = io.BytesIO(file_bytes)

#             if zipfile.is_zipfile(file_stream):
#                 # Unpack into outer zip
#                 logger.info(f"Unpacking single zip {filename} into outer zip")
#                 with zipfile.ZipFile(file_stream, "r") as inner_zip:
#                     for inner_name in inner_zip.namelist():
#                         inner_bytes = inner_zip.read(inner_name)
#                         outer_zip.writestr(inner_name, inner_bytes)
#             else:
#                 # Add directly
#                 logger.info(f"Adding single non-zip {filename} directly")
#                 outer_zip.writestr(filename, file_bytes)

#         else:
#             # --- CASE B/C/D: multiple files ---
#             for filename, file_bytes in files_to_add:
#                 file_stream = io.BytesIO(file_bytes)
#                 if zipfile.is_zipfile(file_stream):
#                     # Unpack nested zips instead of keeping them
#                     logger.info(f"Unpacking nested zip {filename} into outer zip")
#                     with zipfile.ZipFile(file_stream, "r") as inner_zip:
#                         for inner_name in inner_zip.namelist():
#                             inner_bytes = inner_zip.read(inner_name)
#                             # prefix with zip filename to avoid clashes
#                             prefixed_name = f"{os.path.splitext(filename)[0]}/{inner_name}"
#                             outer_zip.writestr(prefixed_name, inner_bytes)
                            
#                 else:
#                     logger.info(f"Adding file {filename}")
#                     outer_zip.writestr(filename, file_bytes)

#     in_memory_zip.seek(0)
#     return StreamingResponse(
#         in_memory_zip,
#         media_type="application/zip",
#         headers={"Content-Disposition": "attachment; filename=demo.zip"}
#     )


@router.post("/check_segmentation_file/")
async def check_segmentation_file(file: UploadFile = File(...)):
    try:
        logger.info(f"Received file for segmentation check: {file.filename}")
        # Save file temporarily
        contents = await file.read()
        with tempfile.NamedTemporaryFile(suffix=".nrrd", delete=False) as tmp_file:
            tmp_file.write(contents)
            tmp_path = tmp_file.name

        logger.debug(f"Temporary file saved at: {tmp_path}")
        # Read NRRD using a thread
        data, _ = await asyncio.to_thread(nrrd.read, tmp_path)
        logger.debug(f"NRRD file read successfully: shape={data.shape}")

        if len(data.shape) != 3:
            logger.warning(f"File {file.filename} is not a 3D image — likely a segmentation or unsupported format.")
            return {
                "filename": file.filename,
                "is_segmentation": True,
                "reason": "Not a 3D image — likely a segmentation or unsupported file."
            }

        is_segmented = is_segmentation_file(data)
        logger.info(f"Segmentation check completed for {file.filename}, is_segmentation={is_segmented}")

        return {
            "filename": file.filename,
            "is_segmentation": bool(is_segmented)
        }

    except Exception as e:
        logger.error(f"Segmentation check failed: {e}")
        logger.error(f"Segmentation check failed for {file.filename}: {e}")
        return {
            "error": str(e),
            "filename": file.filename
        }