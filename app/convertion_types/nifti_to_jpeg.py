import io, os
import numpy as np
import nibabel as nib
# from app.converter_files.nifti_jpeg.nifti2D3D_jpeg import nifti2D3D_to_jpeg
# from app.converter_files.nifti_jpeg.nifti4D_jpeg import nifti4D_to_jpeg
import tempfile
from app.utils.blob_helper import upload_file_in_chunks
import asyncio
from app.utils.logger_config import logger
# import zipfile
# import shutil
# import py7zr
from app.converter_files.nifti_jpeg_updateV.nifti2D3D_jpeg import nifti2D3D_to_jpeg
from app.converter_files.nifti_jpeg_updateV.nigti4D_jpeg import nifti4D_to_jpeg



# async def nifti_to_jpeg_conversion(file_data: bytes, file_ext: str, converted_img_path: str) -> dict:
#     logger.info(f"Starting NIfTI to JPEG conversion for extension: {file_ext}")

#     try:
#         # ✅ Check if file is .zip or .7z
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
#                 raise Exception("No NIfTI files found in the archive.")

#             zip_buffer = io.BytesIO()
#             with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_out:
#                 slice_count_total = 0
#                 for nifti_path in nifti_files:
#                     try:
#                         image = nib.load(nifti_path)
#                         arr = np.array(image.get_fdata())
#                         base_name = os.path.basename(nifti_path).replace('.nii.gz', '').replace('.nii', '')

#                         if len(arr.shape) == 3:
#                             jpeg_bytes, _, num_slices = await asyncio.to_thread(
#                                 nifti2D3D_to_jpeg, arr, base_name
#                             )
#                         elif len(arr.shape) == 4:
#                             jpeg_bytes, _, num_slices = await asyncio.to_thread(
#                                 nifti4D_to_jpeg, arr, base_name
#                             )
#                         else:
#                             logger.warning(f"Skipping unsupported file: {nifti_path}")
#                             continue

#                         temp_zip = zipfile.ZipFile(io.BytesIO(jpeg_bytes))
#                         for file_info in temp_zip.infolist():
#                             zip_out.writestr(f"{base_name}/{file_info.filename}", temp_zip.read(file_info.filename))
#                         slice_count_total += num_slices

#                     except Exception as e:
#                         logger.warning(f"Failed to convert {nifti_path}: {e}")

#             zip_buffer.seek(0)
#             final_blob_path = f"{converted_img_path}.zip"
#             await upload_file_in_chunks(zip_buffer.read(), final_blob_path, zip_buffer.getbuffer().nbytes)

#             shutil.rmtree(temp_dir)
#             return {
#                 "size": zip_buffer.getbuffer().nbytes / (1024 * 1024),
#                 "converted_filename": os.path.basename(final_blob_path),
#                 "converted_type": "NIFTI_JPEG",
#                 "converted_blob_path": final_blob_path,
#                 "num_slices": slice_count_total
#             }

#         # ✅ Single .nii/.nii.gz file
#         if file_ext not in ['.nii', '.nii.gz']:
#             return {"error": "Only NIFTI files can be converted to JPEG in this mode."}

#         with tempfile.NamedTemporaryFile(suffix=file_ext, delete=False) as temp_file:
#             temp_file.write(file_data)
#             temp_nifti_path = temp_file.name

#         try:
#             image = await asyncio.to_thread(nib.load, temp_nifti_path)
#             image_arr = np.array(image.get_fdata())

#             if len(image_arr.shape) in [2, 3]:
#                 jpeg_bytes, final_blob_path, num_slices = await asyncio.to_thread(
#                     nifti2D3D_to_jpeg, image_arr, converted_img_path
#                 )
#             elif len(image_arr.shape) == 4:
#                 jpeg_bytes, final_blob_path, num_slices = await asyncio.to_thread(
#                     nifti4D_to_jpeg, image_arr, converted_img_path
#                 )
#             else:
#                 return {"error": "Only 2D/3D/4D NIfTI images are supported for JPEG conversion."}

#             await upload_file_in_chunks(jpeg_bytes, final_blob_path, len(jpeg_bytes))

#             return {
#                 "size": round(len(jpeg_bytes) / (1024 * 1024), 4),
#                 "converted_filename": os.path.basename(final_blob_path),
#                 "converted_type": "NIFTI_JPEG",
#                 "converted_blob_path": final_blob_path,
#                 "num_slices": num_slices
#             }

#         finally:
#             await asyncio.to_thread(os.remove, temp_nifti_path)

#     except Exception as e:
#         logger.error(f"NIfTI to JPEG conversion failed: {str(e)}")
#         # raise Exception(status_code=500, detail=f"NIfTI to JPEG conversion failed: {str(e)}")
#         raise e
    


# WITHOUT ZIP   


    
async def nifti_to_jpeg_conversion(file_data: bytes, file_ext: str, converted_img_path: str) -> dict:

    logger.info(f"Starting NIfTI to JPEG conversion for file with extension: {file_ext}")
    logger.debug(f"Output path will be: {converted_img_path}")
    if file_ext not in ['.nii', '.nii.gz']:
        logger.error("Only NIFTI files can be converted to JPEG in NIFTI-to-JPEG mode.")
        return {"error": "Only NIFTI files can be converted to JPEG in NIFTI-to-JPEG mode."}

    try:
        # Save NIfTI data to a temporary file
        with tempfile.NamedTemporaryFile(suffix=file_ext, delete=False) as temp_file:
            temp_file.write(file_data)
            temp_nifti_path = temp_file.name
            logger.debug(f"Created temporary NIfTI file at: {temp_nifti_path}")

        try:
            logger.info("Loading NIfTI file data...")
            # Load NIfTI data
            image = await asyncio.to_thread(nib.load, temp_nifti_path)
            image_arr = np.array(image.get_fdata())
            logger.info(f"Loaded NIfTI array shape: {image_arr.shape}")

            # Base path without extension
            base_converted_path = converted_img_path.rstrip('.jpeg')
            converted_type = "NIFTI_JPEG"
            logger.debug(f"Base output path: {base_converted_path}")

            if len(image_arr.shape) == 2 or len(image_arr.shape) == 3:  # Grayscale or color image
                logger.info("Processing 2D/3D NIfTI to JPEG conversion")
                jpeg_bytes, final_blob_path, num_slices = await asyncio.to_thread(nifti2D3D_to_jpeg, image_arr, base_converted_path)
                logger.info(f"Generated JPEG of size: {len(jpeg_bytes)} bytes")

                await upload_file_in_chunks(jpeg_bytes, final_blob_path, len(jpeg_bytes))
                logger.info(f"Successfully uploaded JPEG to: {final_blob_path}")
                size = round(len(file_data) / (1024 * 1024), 4)
                filename = os.path.basename(final_blob_path)
            else:  # Multi-page image
                logger.info("Processing multi-dimensional NIfTI to JPEG conversion")
                dicom_bytes, final_blob_path, num_slices = await asyncio.to_thread(nifti4D_to_jpeg, image_arr, converted_img_path)
                logger.info(f"Generated multi-page JPEG of size: {len(dicom_bytes)} bytes")

                await upload_file_in_chunks(dicom_bytes, final_blob_path, len(dicom_bytes))
                logger.info(f"Successfully uploaded multi-page JPEG to: {final_blob_path}")
                size = round(len(file_data) / (1024 * 1024), 4)
                filename = os.path.basename(final_blob_path)

            logger.info(
                f"Conversion successful. "
                f"Original size: {size}MB, "
                f"Slices: {num_slices}, "
                f"Output file: {filename}"
            )

            return {
                "size": size,
                "converted_filename": filename,
                "converted_type": converted_type,
                "converted_blob_path": final_blob_path,
                "num_slices": num_slices
            }

        finally:
            # Clean up temporary file
            await asyncio.to_thread(os.remove, temp_nifti_path)
            logger.debug(f"Removing temporary file: {temp_nifti_path}")

    except Exception as e:
        logger.error(f"NIFTI to JPEG conversion failed: {str(e)}")
        logger.error(f"NIFTI conversion failed: {str(e)}")
        return {"error": str(e)}