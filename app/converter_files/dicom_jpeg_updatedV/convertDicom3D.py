#convert 3D DICOM to JPEG

import os,io
import pydicom
import numpy as np
from PIL import Image
import shutil
import zipfile
import tempfile
from app.utils.logger_config import logger


def convertDicom3Dcm(file_data, converted_img_path):
    logger.info("Entered convertDicom3Dcm()")

    input_stream = io.BytesIO(file_data)
    dcm = pydicom.dcmread(input_stream, force=True)

    # Create a temp dir for slices
    temp_dir = tempfile.mkdtemp(prefix="dicom_3d_")
    logger.debug(f"[3D] Created temp dir: {temp_dir}")

    arr = dcm.pixel_array.astype(np.float32)
    logger.info(f"[3D] Pixel array shape={arr.shape}, dtype={arr.dtype}")

    # Apply rescale slope/intercept
    slope = getattr(dcm, "RescaleSlope", 1)
    intercept = getattr(dcm, "RescaleIntercept", 0)
    arr = arr * slope + intercept

    # Windowing
    if hasattr(dcm, "WindowCenter") and hasattr(dcm, "WindowWidth"):
        center = dcm.WindowCenter[0] if isinstance(dcm.WindowCenter, pydicom.multival.MultiValue) else dcm.WindowCenter
        width = dcm.WindowWidth[0] if isinstance(dcm.WindowWidth, pydicom.multival.MultiValue) else dcm.WindowWidth
        lower, upper = center - (width / 2), center + (width / 2)
    else:
        lower, upper = arr.min(), arr.max()
    logger.info(f"[3D] Windowing: lower={lower}, upper={upper}")

    # Generate slices
    if arr.ndim == 3:
        num_slices = arr.shape[0]
        for i in range(num_slices):
            frame = arr[i, :, :]
            frame = np.clip(frame, lower, upper)
            frame = ((frame - lower) / (upper - lower)) * 255.0
            frame = frame.astype(np.uint8)

            img = Image.fromarray(frame)
            if img.mode != "RGB":
                img = img.convert("RGB")

            out_path = os.path.join(temp_dir, f"slice_{i:03d}.jpg")
            img.save(out_path, "JPEG")
            logger.debug(f"[3D] Saved slice {i} → {out_path}")
    else:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise ValueError(f"[3D] Unexpected array shape: {arr.shape}")

    # Build in-memory zip
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for fname in sorted(os.listdir(temp_dir)):
            fpath = os.path.join(temp_dir, fname)
            zf.write(fpath, arcname=fname)

    # Cleanup local temp files
    shutil.rmtree(temp_dir, ignore_errors=True)
    logger.debug(f"[3D] Cleaned up temp dir: {temp_dir}")

    # Define final blob path (for upload)
    final_blob_path = converted_img_path + ".zip"

    zip_buffer.seek(0)
    logger.info(f"[3D] Conversion complete → {final_blob_path}, total slices={num_slices}")
    return zip_buffer.getvalue(), final_blob_path, num_slices



# GOOD WORKING CODE
# def convertDicom3Dcm(file_data,converted_img_path):

#     input_stream = io.BytesIO(file_data)
#     dcm = pydicom.dcmread(input_stream, force=True)
    
#     output_dir = os.path.join(os.path.dirname(converted_img_path), "temp_dicom_slices")
#     # Ensure output folder exists
#     if os.path.exists(output_dir):
#         shutil.rmtree(output_dir)
#     os.mkdir(output_dir)
   
#     # Step 1: Load all DICOM files in the folder
#     dicom_files = [pydicom.dcmread(os.path.join(file_data, f))
#                    for f in os.listdir(file_data)
#                    if f.lower().endswith(".dcm")]

#     if len(dicom_files) == 0:
#         raise ValueError("No DICOM files found in input folder")

#     # Step 2: Sort by InstanceNumber or SliceLocation
#     dicom_files.sort(key=lambda d: int(getattr(d, "InstanceNumber", 0)))

#     # Step 3: Build 3D volume
#     slices = [ds.pixel_array.astype(np.float32) for ds in dicom_files]
#     volume = np.stack(slices, axis=0)   # shape: (num_slices, rows, cols)

#     # Step 4: Apply RescaleSlope/Intercept
#     slope = getattr(dicom_files[0], "RescaleSlope", 1)
#     intercept = getattr(dicom_files[0], "RescaleIntercept", 0)
#     volume = volume * slope + intercept

#     # Step 5: Get WindowCenter/Width (use first slice metadata)
#     if hasattr(dicom_files[0], "WindowCenter") and hasattr(dicom_files[0], "WindowWidth"):
#         center = dicom_files[0].WindowCenter
#         width = dicom_files[0].WindowWidth

#         if isinstance(center, pydicom.multival.MultiValue):
#             center = center[0]
#         if isinstance(width, pydicom.multival.MultiValue):
#             width = width[0]

#         lower = center - (width / 2)
#         upper = center + (width / 2)
#     else:
#         lower, upper = np.min(volume), np.max(volume)

    
#     # Step 6: Process and save each slice
#     for i, frame in enumerate(volume):
#         frame = np.clip(frame, lower, upper)
#         frame = ((frame - lower) / (upper - lower)) * 255.0
#         frame = frame.astype(np.uint8)

#         img = Image.fromarray(frame)
#         if img.mode != "RGB":
#             img = img.convert("RGB")

#         out_path = os.path.join(output_dir, f"slice_{i:03d}.jpg")
#         img.save(out_path, "JPEG")

    