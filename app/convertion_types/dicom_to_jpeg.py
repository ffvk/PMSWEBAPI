import os
import io
import numpy as np
# from app.converter_files.dicom_jpeg import convertDicom2D, convertDicom3D, convertDicomDir
import tempfile
import pydicom 
from app.utils.blob_helper import upload_file_in_chunks
import asyncio
from app.utils.logger_config import logger
import py7zr
import zipfile
import shutil
from PIL import Image
# from app.converter_files.dicom_jpeg.convertDicomDir import convertDcmDir4D
# from app.converter_files.dicom_jpeg.convertDicom2D import convert2DDcm
# from app.converter_files.dicom_jpeg.convertDicom3D import convertDicom3Dcm
from app.converter_files.dicom_jpeg_updatedV.convertDicom2D import convert2DDcm
from app.converter_files.dicom_jpeg_updatedV.convertDicom3D import convertDicom3Dcm
from app.converter_files.dicom_jpeg_updatedV.convertDicomMF import convertDcmDir4D


 

async def dicom_jpeg_conversion(file_data, converted_img_path):
    try:
        logger.info("Starting DICOM to JPEG conversion service")
        input_stream = io.BytesIO(file_data)
        logger.info(f"File size received: {len(file_data)} bytes, target path: {converted_img_path}")

        is_zip = zipfile.is_zipfile(io.BytesIO(file_data))
        is_7z = file_data[:6] == b"7z\xbc\xaf\x27\x1c"
        logger.info(f"Archive check -> is_zip={is_zip}, is_7z={is_7z}")

        # ---------------------------
        # Case 1: Archive (.zip / .7z)
        # ---------------------------
        if is_zip or is_7z:
            logger.info("Detected archive (ZIP or 7z)")
            temp_dir = tempfile.mkdtemp()
            logger.info(f"Temporary extraction directory created: {temp_dir}")

            try:
                input_stream.seek(0)
                if is_zip:
                    logger.info("Extracting ZIP archive")
                    with zipfile.ZipFile(input_stream) as archive:
                        archive.extractall(temp_dir)
                else:
                    logger.info("Extracting 7z archive")
                    with py7zr.SevenZipFile(io.BytesIO(file_data)) as archive:
                        archive.extractall(temp_dir)
            except Exception as e:
                logger.error(f"Archive extraction failed: {str(e)}")
                raise Exception(f"Failed to extract archive: {str(e)}")

            # Collect .dcm files
            dicom_files = [
                os.path.join(root, f)
                for root, _, files in os.walk(temp_dir)
                for f in files if f.lower().endswith(".dcm")
            ]
            logger.info(f"Found {len(dicom_files)} DICOM file(s) in archive")

            if not dicom_files:
                raise Exception("No DICOM files found in archive")

            # Now decide whether archive contains 2D slices, 3D or 4D
            jpeg_zip_buffer = io.BytesIO()
            num_slices = 0

            with zipfile.ZipFile(jpeg_zip_buffer, "w", zipfile.ZIP_DEFLATED) as jpeg_zip:
                for dicom_path in sorted(dicom_files):
                    logger.info(f"Processing file from archive: {dicom_path}")
                    try:
                        dcm = pydicom.dcmread(dicom_path, force=True)
                        if not hasattr(dcm, "PixelData"):
                            logger.warning(f"Skipping no-pixel DICOM: {dicom_path}")
                            continue

                        # 4D
                        if hasattr(dcm, "NumberOfFrames") and dcm.NumberOfFrames > 1 and \
                           (hasattr(dcm, "TemporalPositionIdentifier") or hasattr(dcm, "CardiacNumberOfImages")):
                            logger.info(f"Processing 4D DICOM: {dicom_path}")
                            zip_bytes, _, slices = convertDcmDir4D(os.path.dirname(dicom_path), converted_img_path)
                            jpeg_zip.writestr(f"{os.path.basename(dicom_path)}.zip", zip_bytes)
                            num_slices += slices

                        # 3D multi-frame
                        elif hasattr(dcm, "NumberOfFrames") and dcm.NumberOfFrames > 1:
                            logger.info(f"Processing 3D DICOM: {dicom_path}")
                            with open(dicom_path, "rb") as f:
                                file_bytes = f.read()
                            zip_bytes, _, slices = convertDicom3Dcm(file_bytes, converted_img_path)
                            jpeg_zip.writestr(f"{os.path.basename(dicom_path)}.zip", zip_bytes)
                            num_slices += slices

                        # 2D single frame
                        else:
                            logger.info(f"Processing 2D DICOM: {dicom_path}")
                            with open(dicom_path, "rb") as f:
                                file_bytes = f.read()
                            jpeg_bytes = convert2DDcm(file_bytes)
                            jpeg_zip.writestr(f"{os.path.basename(dicom_path)}.jpeg", jpeg_bytes)
                            num_slices += 1

                    except Exception as e:
                        logger.warning(f"Skipping invalid DICOM {dicom_path}: {str(e)}")

            if num_slices == 0:
                logger.error("No valid DICOM slices found in archive")
                raise Exception("No valid DICOM slices found in archive")

            jpeg_zip_buffer.seek(0)
            zip_bytes = jpeg_zip_buffer.read()
            final_blob_path = f"{converted_img_path}.zip"
            logger.info(f"Uploading converted ZIP to {final_blob_path}, total slices={num_slices}")

            await upload_file_in_chunks(zip_bytes, final_blob_path, len(zip_bytes))
            shutil.rmtree(temp_dir)
            logger.info(f"Cleaned up temp directory: {temp_dir}")

        # ---------------------------
        # Case 2: Single file (.dcm)
        # ---------------------------
        else:
            logger.info("Detected single DICOM file")
            input_stream.seek(0)
            dcm = pydicom.dcmread(input_stream, force=True)
            logger.info("DICOM header successfully read")

            if not hasattr(dcm, "PixelData"):
                logger.error("No pixel data in DICOM")
                raise Exception("No pixel data in DICOM")
            
            shape = dcm.pixel_array.shape
            logger.info(f"DICOM pixel_array shape={shape}")

            if hasattr(dcm, "NumberOfFrames") and dcm.NumberOfFrames > 1:
                is_4d = hasattr(dcm, "TemporalPositionIdentifier") or hasattr(dcm, "CardiacNumberOfImages")
                logger.info(f"Multi-frame detected -> is_4d={is_4d}")
    
                if is_4d:
                    logger.info("Processing 4D DICOM file")
                    temp_dir = tempfile.mkdtemp()
                    dcm_path = os.path.join(temp_dir, "input.dcm")
                    with open(dcm_path, "wb") as f:
                        f.write(file_data)
                    logger.info(f"Temporary DICOM written at {dcm_path}")

                    zip_bytes, final_blob_path, num_slices = await asyncio.to_thread(
                        convertDcmDir4D, temp_dir, converted_img_path
                    )
                    shutil.rmtree(temp_dir)
                    logger.info(f"Cleaned up temp dir after 4D processing: {temp_dir}")

                else:
                    if len(shape) == 3 and shape[2] <= 3:
                        logger.info("Treating as 2D RGB DICOM (shape[2] <= 3)")
                        jpeg_bytes = convert2DDcm(file_data)
                        final_blob_path = converted_img_path + ".jpeg"
                        await upload_file_in_chunks(jpeg_bytes, final_blob_path, len(jpeg_bytes))
                        num_slices = 1
                        return {
                            "size": round(len(file_data) / (1024 * 1024), 4),
                            "converted_filename": os.path.basename(final_blob_path),
                            "converted_type": "DICOM_JPEG",
                            "converted_blob_path": final_blob_path,
                            "num_slices": num_slices,
                        }
                    
                    else:
                        logger.info("Processing 3D DICOM file")
                        zip_bytes, final_blob_path, num_slices = await asyncio.to_thread(
                            convertDicom3Dcm, file_data, converted_img_path
                        )

                logger.info(f"Uploading converted multi-frame file to {final_blob_path}, slices={num_slices}")
                await upload_file_in_chunks(zip_bytes, final_blob_path, len(zip_bytes))

            else:
                logger.info("Processing 2D DICOM file")
                jpeg_bytes = convert2DDcm(file_data)
                final_blob_path = converted_img_path + ".jpeg"
                logger.info(f"Uploading 2D JPEG to {final_blob_path}")
                await upload_file_in_chunks(jpeg_bytes, final_blob_path, len(jpeg_bytes))
                num_slices = 1

        # ---------------------------
        # Final response
        # ---------------------------
        size = round(len(file_data) / (1024 * 1024), 4)
        filename = os.path.basename(final_blob_path)
        logger.info(f"Conversion complete: filename={filename}, size={size} MB, slices={num_slices}")

        return {
            "size": size,
            "converted_filename": filename,
            "converted_type": "DICOM_JPEG",
            "converted_blob_path": final_blob_path,
            "num_slices": num_slices,
        }

    except Exception as e:
        logger.error(f"dicom_jpeg_conversion failed: {str(e)}")
        raise




# GOOD WORKING CODE: (without zipped file )

# async def dicom_jpeg_conversion(file_data, converted_img_path):
#     try:
#         logger.info("Starting DICOM to JPEG conversion service")
#         input_stream = io.BytesIO(file_data)
#         logger.error("dicom_jpeg_conversion start service")

#         is_zip = zipfile.is_zipfile(io.BytesIO(file_data))
#         is_7z = file_data[:6] == b"7z\xbc\xaf\x27\x1c"

#         if is_zip or is_7z:
#             logger.info("Detected archive (ZIP or 7z) for DICOM slices")
#             temp_dir = tempfile.mkdtemp()

#             try:
#                 input_stream.seek(0)
#                 if is_zip:
#                     with zipfile.ZipFile(input_stream) as archive:
#                         archive.extractall(temp_dir)
#                 else:
#                     with py7zr.SevenZipFile(io.BytesIO(file_data)) as archive:
#                         archive.extractall(temp_dir)
#             except Exception as e:
#                 logger.error(f"Archive extraction failed: {str(e)}")
#                 raise Exception(f"Failed to extract archive: {str(e)}")

#             # Find all .dcm files
#             dicom_files = [
#                 os.path.join(root, f)
#                 for root, _, files in os.walk(temp_dir)
#                 for f in files if f.lower().endswith('.dcm')
#             ]

#             if not dicom_files:
#                 raise Exception("No DICOM files found in archive.")

#             # Fallback to 2D/3D slices
#             jpeg_zip_buffer = io.BytesIO()
#             num_slices = 0

#             with zipfile.ZipFile(jpeg_zip_buffer, 'w', zipfile.ZIP_DEFLATED) as jpeg_zip:
#                 for dicom_path in sorted(dicom_files):
#                     try:
#                         dcm = pydicom.dcmread(dicom_path, force=True)

#                         if not hasattr(dcm, 'pixel_array'):
#                             logger.warning(f"Skipping DICOM with no pixel data: {dicom_path}")
#                             continue

#                         pixel_array = dcm.pixel_array.astype(np.uint8)
#                         image = Image.fromarray(pixel_array)
#                         slice_io = io.BytesIO()
#                         image.save(slice_io, format="JPEG")
#                         jpeg_zip.writestr(f"slice_{num_slices:03d}.jpeg", slice_io.getvalue())
#                         num_slices += 1

#                     except Exception as e:
#                         logger.warning(f"Skipping invalid DICOM file: {dicom_path}, error: {str(e)}")

#             if num_slices == 0:
#                 raise Exception("No valid DICOM slices with pixel data were found.")

#             jpeg_zip_buffer.seek(0)
#             zip_bytes = jpeg_zip_buffer.read()
#             final_blob_path = f"{converted_img_path}.zip"
#             await upload_file_in_chunks(zip_bytes, final_blob_path, len(zip_bytes))
#             shutil.rmtree(temp_dir)

#         # Not archive - Try direct DICOM
#         else:
#             logger.info("Trying to read as raw DICOM file")
#             input_stream.seek(0)
#             try:
#                 dcm = pydicom.dcmread(input_stream, force=True)
#             except Exception as e:
#                 raise Exception(f"File is not a valid DICOM: {str(e)}")

#             num_slices = None

#             if hasattr(dcm, 'NumberOfFrames') and dcm.NumberOfFrames > 1:
#                 num_slices = dcm.NumberOfFrames
#                 is_4d = hasattr(dcm, 'TemporalPositionIdentifier') or hasattr(dcm, 'CardiacNumberOfImages')

#                 if is_4d:
#                     logger.info("Detected 4D DICOM file")
#                     zip_bytes, final_blob_path, num_slices = await asyncio.to_thread(
#                         convertDcmDir4D, file_data, converted_img_path
#                     )
#                 else:
#                     logger.info("Detected 3D DICOM file")
#                     zip_bytes, final_blob_path, num_slices = await asyncio.to_thread(
#                         convertDicom3D.convertDicom3Dcm, file_data, converted_img_path
#                     )

#                 await upload_file_in_chunks(zip_bytes, final_blob_path, len(zip_bytes))

#             else:
#                 logger.info("Detected 2D single-frame DICOM file")
#                 final_blob_path = converted_img_path + '.jpeg'
#                 jpeg_bytes = convertDicom2D.convert2DDcm(file_data)
#                 await upload_file_in_chunks(jpeg_bytes, final_blob_path, len(jpeg_bytes))
#                 num_slices = 1

#         # Final response
#         size = round(len(file_data) / (1024 * 1024), 4)
#         filename = os.path.basename(final_blob_path)
#         converted_type = "DICOM_JPEG"

#         logger.info(f"Final blob path: {final_blob_path}")
#         logger.info(f"DICOM conversion successful: {filename}, Type: {converted_type}, Size: {size} MB, Slices: {num_slices}")

#         return {
#             "size": size,
#             "converted_filename": filename,
#             "converted_type": converted_type,
#             "converted_blob_path": final_blob_path,
#             "num_slices": num_slices
#         }

#     except Exception as e:
#         logger.error(f"Error in dicom_jpeg_conversion: {str(e)}")
#         # raise Exception(f"Error processing DICOM file: {str(e)}")
#         raise e
    
