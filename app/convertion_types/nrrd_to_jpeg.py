import os
import io
import numpy as np
from app.utils.blob_helper import upload_file_in_chunks
import asyncio
import nrrd
from app.utils.logger_config import logger
import tempfile 
import zipfile
import shutil
from PIL import Image
from app.converter_files.nrrd_jpeg.nrrd_jpeg import nrrd_to_jpeg
from app.modules.imageFiles.imageFile_service import is_segmentation_file



async def nrrd_jpeg_conversion(file_data, converted_img_path):
    try:
        logger.info("Starting NRRD to JPEG conversion service")
        logger.debug("Checking if input is a ZIP archive")

        is_zip = zipfile.is_zipfile(io.BytesIO(file_data))
        logger.debug(f"is_zip: {is_zip}")

        # If ZIP file: extract and process each .nrrd
        if is_zip:
            logger.info("Detected ZIP archive for NRRD 3D slices")
            temp_dir = tempfile.mkdtemp()
            input_stream = io.BytesIO(file_data)
            try:
                with zipfile.ZipFile(input_stream) as archive:
                    archive.extractall(temp_dir)
            except Exception as e:
                logger.error(f"ZIP extraction failed: {str(e)}")
                raise Exception(f"Failed to extract NRRD ZIP archive: {str(e)}")

            # Find all .nrrd files
            nrrd_files = [
                os.path.join(root, f)
                for root, _, files in os.walk(temp_dir)
                for f in files if f.lower().endswith('.nrrd')
            ]

            if not nrrd_files:
                raise Exception("No NRRD files found in ZIP archive.")

            # Convert valid NRRD slices
            all_jpeg_zip_bytes = io.BytesIO()
            with zipfile.ZipFile(all_jpeg_zip_bytes, 'w', zipfile.ZIP_DEFLATED) as zip_out:
                for nrrd_path in nrrd_files:
                    try:
                        data, header = nrrd.read(nrrd_path)
                        if len(data.shape) != 3 or is_segmentation_file(data):
                            logger.warning(f"Skipping non-3D or segmentation file: {nrrd_path}")
                            continue

                        output_dir = tempfile.mkdtemp()
                        for idx in range(data.shape[2]):
                            slice_data = data[:, :, idx]
                            norm_slice = ((slice_data - slice_data.min()) / (slice_data.max() - slice_data.min() + 1e-6)) * 255.0
                            img = Image.fromarray(norm_slice.astype(np.uint8))
                            slice_io = io.BytesIO()
                            img.save(slice_io, format="JPEG")
                            zip_out.writestr(f"{os.path.basename(nrrd_path).replace('.nrrd','')}_slice{idx:03d}.jpeg", slice_io.getvalue())
                        shutil.rmtree(output_dir)
                    except Exception as e:
                        logger.warning(f"Failed to process NRRD file: {nrrd_path}, error: {str(e)}")

            all_jpeg_zip_bytes.seek(0)
            final_blob_path = f"{converted_img_path}.zip"
            await upload_file_in_chunks(all_jpeg_zip_bytes.read(), final_blob_path, all_jpeg_zip_bytes.getbuffer().nbytes)
            shutil.rmtree(temp_dir)

            return {
                "size": all_jpeg_zip_bytes.getbuffer().nbytes / (1024 * 1024),
                "converted_filename": os.path.basename(final_blob_path),
                "converted_type": "NRRD_JPEG",
                "converted_blob_path": final_blob_path,
            }

        # Not ZIP — Single NRRD File
        else:
            with tempfile.NamedTemporaryFile(suffix=".nrrd", delete=False) as tmp_file:
                tmp_file.write(file_data)
                tmp_path = tmp_file.name
                logger.debug(f"Temporary NRRD file created at: {tmp_path}")

            data, header = await asyncio.to_thread(nrrd.read, tmp_path)

            if len(data.shape) == 3:
                if is_segmentation_file(data):
                    logger.warning("Detected segmentation file — skipping conversion.")
                    return {
                        "error": "Your file is a segmentation file, so we can't convert it to JPEG."
                    }

                jpeg_bytes, final_blob_path = await asyncio.to_thread(
                    nrrd_to_jpeg, tmp_path, converted_img_path
                )
                logger.info(f"JPEG conversion complete, uploading to blob: {final_blob_path}")
                await upload_file_in_chunks(jpeg_bytes, final_blob_path, len(jpeg_bytes))

                return {
                    "size": len(jpeg_bytes) / (1024 * 1024),
                    "converted_filename": os.path.basename(final_blob_path),
                    "converted_type": "NRRD_JPEG",
                    "converted_blob_path": final_blob_path,
                }
            else:
                logger.warning("Image is likely a segmentation file (non-3D), skipping conversion")
                return {
                    "error": "Your file is not a 3D NRRD file — skipping conversion."
                }

    except Exception as e:
        logger.error(f"Error in nrrd_jpeg_conversion: {str(e)}")
        # raise Exception(f"Error processing NRRD file: {str(e)}")
        raise e
    



# WITHOUT ZIP
    

# async def nrrd_jpeg_conversion(file_data, converted_img_path):
    
#     try:
#         logger.error(f"nrrd_jpeg_conversion start servic")
        
#         with tempfile.NamedTemporaryFile(suffix=".nrrd", delete=False) as tmp_file:
#             tmp_file.write(file_data)
#             tmp_path = tmp_file.name
#             logger.debug(f"Temporary NRRD file created at: {tmp_path}")

#         data, header = await asyncio.to_thread(nrrd.read, tmp_path)
#         logger.debug(f"NRRD file successfully read {data}")

#         if len(data.shape) == 3:
#             if is_segmentation_file(data):
#                 logger.warning("Detected segmentation file — skipping conversion.")
#                 return {
#                     "error": "Your file is a segmentation file, so we can't convert it to JPEG."
#                 }

#             jpeg_bytes,final_blob_path = await asyncio.to_thread(nrrd_jpeg.nrrd_to_jpeg, tmp_path, converted_img_path)
#             logger.info(f"JPEG conversion complete, uploading to blob: {final_blob_path}")
               
#             await upload_file_in_chunks(jpeg_bytes, final_blob_path, len(jpeg_bytes))
#             logger.error(f"nrrd_jpeg_conversion push in blob")
#             return {
#                 "size": len(jpeg_bytes) / (1024 * 1024),
#                 "converted_filename": os.path.basename(final_blob_path),
#                 "converted_type": "NRRD_JPEG",
#                 "converted_blob_path": final_blob_path,
#                 }   
#         else:
#             print("Image is segmentation file")  
#             logger.warning("Image is likely a segmentation file (non-3D), skipping conversion") 

        

#     except Exception as e:
#         logger.error(f"Error in nrrd_jpeg_conversion: {str(e)}")
#         raise Exception(f"Error processing NRRD file: {str(e)}")