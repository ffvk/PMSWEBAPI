import os
import io
import numpy as np
import nibabel as nib
from app.converter_files.nifti_dicom import nifti2D3D_dicom, nifti4D_dicom
from app.utils.blob_helper import upload_file_in_chunks
import asyncio
from app.utils.logger_config import logger
import py7zr
import tempfile 
import zipfile
import shutil
from fastapi import HTTPException




# async def nifti_to_dicom_conversion(file_data: bytes, file_ext: str, converted_img_path: str) -> dict:
#     logger.info(f"Starting NIfTI to DICOM conversion for extension: {file_ext}")

#     try:
#         is_zip = zipfile.is_zipfile(io.BytesIO(file_data))
#         is_7z = file_ext.lower() == '.7z'

#         if is_zip or is_7z:
#             logger.info(f"Detected {'7z' if is_7z else 'ZIP'} archive. Extracting and converting NIfTI files.")
#             temp_dir = tempfile.mkdtemp()

#             if is_zip:
#                 with zipfile.ZipFile(io.BytesIO(file_data)) as archive:
#                     archive.extractall(temp_dir)
#             elif is_7z:
#                 with tempfile.NamedTemporaryFile(suffix=".7z", delete=False) as tmp_7z:
#                     tmp_7z.write(file_data)
#                     tmp_7z.flush()
#                     with py7zr.SevenZipFile(tmp_7z.name, mode='r') as archive:
#                         archive.extractall(path=temp_dir)

#             nifti_files = [
#                 os.path.join(root, f)
#                 for root, _, files in os.walk(temp_dir)
#                 for f in files if f.lower().endswith(('.nii', '.nii.gz'))
#             ]

#             if not nifti_files:
#                 raise HTTPException(status_code=400, detail="No NIfTI files found in the archive.")

#             zip_buffer = io.BytesIO()
#             slice_count_total = 0

#             with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_out:
#                 for nifti_path in nifti_files:
#                     try:
#                         image = nib.load(nifti_path)
#                         nifti_array = np.array(image.get_fdata())
#                         dims = nifti_array.shape
#                         base_name = os.path.basename(nifti_path).replace('.nii.gz', '').replace('.nii', '')

#                         if len(dims) in [2, 3]:
#                             dicom_data, _, num_slices = await asyncio.to_thread(
#                                 nifti2D3D_dicom.nifti2D3D_to_dicom, nifti_array, image.affine, base_name
#                             )
#                         elif len(dims) == 4:
#                             dicom_data, _, num_slices = await asyncio.to_thread(
#                                 nifti4D_dicom.nifti4D_to_dicom, nifti_array, image.affine, base_name
#                             )
#                         else:
#                             logger.warning(f"Skipping unsupported shape: {dims} in {nifti_path}")
#                             continue

#                         if isinstance(dicom_data, bytes):
#                             zip_out.writestr(f"{base_name}.zip", dicom_data)
#                         else:
#                             for i, dcm_bytes in enumerate(dicom_data):
#                                 zip_out.writestr(f"{base_name}/slice_{i:04d}.dcm", dcm_bytes)

#                         slice_count_total += num_slices

#                     except Exception as e:
#                         logger.warning(f"Failed to convert {nifti_path}: {e}")

#             final_blob_path = f"{converted_img_path}.zip"
#             zip_buffer.seek(0)
#             await upload_file_in_chunks(zip_buffer.read(), final_blob_path, zip_buffer.getbuffer().nbytes)
#             shutil.rmtree(temp_dir)

#             return {
#                 "size": round(zip_buffer.getbuffer().nbytes / (1024 * 1024), 4),
#                 "converted_filename": os.path.basename(final_blob_path),
#                 "converted_type": "NIFTI_DICOM",
#                 "converted_blob_path": final_blob_path,
#                 "num_slices": slice_count_total
#             }

#         # ✅ Handle single .nii or .nii.gz
#         if file_ext not in ['.nii', '.nii.gz']:
#             raise HTTPException(status_code=400, detail="Unsupported file type for NIfTI to DICOM conversion.")

#         with tempfile.NamedTemporaryFile(suffix=file_ext, delete=False) as temp_file:
#             temp_file.write(file_data)
#             temp_file_path = temp_file.name

#         image = await asyncio.to_thread(nib.load, temp_file_path)
#         nifti_array = np.array(image.get_fdata())
#         dims = nifti_array.shape
#         base_name = os.path.basename(converted_img_path)

#         if len(dims) in [2, 3]:
#             dicom_data, _, num_slices = await asyncio.to_thread(
#                 nifti2D3D_dicom.nifti2D3D_to_dicom, nifti_array, image.affine, base_name
#             )
#         elif len(dims) == 4:
#             dicom_data, _, num_slices = await asyncio.to_thread(
#                 nifti4D_dicom.nifti4D_to_dicom, nifti_array, image.affine, base_name
#             )
#         else:
#             raise HTTPException(status_code=400, detail=f"Unsupported NIfTI shape: {dims}")

#         zip_buffer = io.BytesIO()
#         with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_out:
#             if isinstance(dicom_data, bytes):
#                 zip_out.writestr(f"{base_name}.zip", dicom_data)
#             else:
#                 for i, dcm_bytes in enumerate(dicom_data):
#                     zip_out.writestr(f"{base_name}/slice_{i:04d}.dcm", dcm_bytes)

#         final_blob_path = f"{converted_img_path}.zip"
#         zip_buffer.seek(0)
#         await upload_file_in_chunks(zip_buffer.read(), final_blob_path, zip_buffer.getbuffer().nbytes)

#         return {
#             "size": round(zip_buffer.getbuffer().nbytes / (1024 * 1024), 4),
#             "converted_filename": os.path.basename(final_blob_path),
#             "converted_type": "NIFTI_DICOM",
#             "converted_blob_path": final_blob_path,
#             "num_slices": num_slices
#         }

#     except Exception as e:
#         logger.error(f"Error during NIfTI to DICOM conversion: {e}")
#         # raise HTTPException(status_code=500, detail=f"NIfTI to DICOM conversion failed: {str(e)}")
#         raise e
    


# WITHOUT ZIP
    
async def nifti_to_dicom_conversion(file_data: bytes, file_ext: str, converted_img_path: str) -> dict:
    """
    Convert a NIfTI file to DICOM in memory and upload the result in chunks.
    """
    logger.info(f"Starting NIfTI to DICOM conversion for file with extension: {file_ext}")
    if file_ext not in ['.nii', '.nii.gz']:
        return {"error": "Only NIfTI files can be converted to DICOM in NIFTI-to-DICOM mode."}

    try:
        
        try:
            # Create a temporary file to store the NIfTI data
            with tempfile.NamedTemporaryFile(suffix=file_ext, delete=False) as temp_file:
                temp_file.write(file_data)
                temp_file_path = temp_file.name
                logger.debug(f"Created temporary file at: {temp_file_path}")
            
            logger.info("Loading NIfTI file...")
            image = await asyncio.to_thread(nib.load, temp_file_path)
            nifti_array = np.array(image.get_fdata())
            logger.info(f"Loaded NIfTI array shape: {nifti_array.shape}")

            converted_type = "NIFTI_DICOM"

            dims = nifti_array.shape
            logger.debug(f"Processing NIfTI with dimensions: {dims}")
            if len(dims) == 3 or len(dims) == 2:
                logger.info("Processing 2D/3D NIfTI to DICOM conversion")
                dicom_data, final_blob_path, num_slices = await asyncio.to_thread(nifti2D3D_dicom.nifti2D3D_to_dicom, nifti_array, image.affine, converted_img_path)
                logger.info(f"Converted to DICOM, starting upload of {len(dicom_data)} bytes")
                await upload_file_in_chunks( dicom_data, final_blob_path, len(dicom_data))
                logger.error(f"converted file upload path: {final_blob_path}")
                
            elif len(dims) == 4:
                logger.info("Processing 4D NIfTI to DICOM conversion")
                dicom_bytes, final_blob_path, num_slices = await asyncio.to_thread(nifti4D_dicom.nifti4D_to_dicom, nifti_array, image.affine, converted_img_path)
                logger.info(f"Converted to DICOM, starting upload of {len(dicom_bytes)} bytes")
                await upload_file_in_chunks(dicom_bytes, final_blob_path, len(dicom_bytes))

                logger.error(f"converted file upload path: {final_blob_path}")
                     
            else:
                logger.error( f"Unsupported NIfTI dimensions {dims}. Expected 3D or 4D.")
                raise ValueError("Unsupported NIfTI dimensions. Expected 3D or 4D.")

            size = round(len(file_data) / (1024 * 1024), 4)
            filename = os.path.basename(final_blob_path)

            logger.info(f"Conversion successful. File size: {size}MB, Slices: {num_slices}")

            return {
                "size": size,
                "converted_filename": filename,
                "converted_type": converted_type,
                "converted_blob_path": final_blob_path,
                "num_slices": num_slices
            }
        finally:
            # Clean up temporary file
            await asyncio.to_thread(os.remove, temp_file_path)
            logger.debug(f"Cleaning up temporary file: {temp_file_path}")

    except Exception as e:
        logger.error(f"NIfTI to DICOM conversion failed: {str(e)}")
        return {"error": f"NIfTI to DICOM conversion failed: {str(e)}"}
