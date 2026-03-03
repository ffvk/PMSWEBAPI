"""
    Convert 4D NIfTI to JPEG.
    Each timepoint (volume) is saved in a separate folder.
"""    

import numpy as np
import nibabel as nib
from PIL import Image
import matplotlib.pyplot as plt
import os, io, zipfile, math
from fastapi import HTTPException
from app.utils.logger_config import logger

def nifti4D_to_jpeg(nifti_array: np.ndarray, converted_file_path: str):
    
    try:
        # --- NaN handling ---
        if np.isnan(nifti_array).any():
            logger.info("NaN values found, replacing with 0")
            nifti_array = np.nan_to_num(nifti_array)

        if math.isnan(np.min(nifti_array)):
            raise ValueError("Input still has NaN values after cleaning.")

        if nifti_array.ndim != 4:
            raise ValueError("Input must be a 4D NIfTI array")

        slice_axis = 2  # default axis
        timepoints = nifti_array.shape[3]

        zip_filename = converted_file_path.rstrip(".jpeg") + ".zip"
        zip_buffer = io.BytesIO()

        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zipf:
            for t in range(timepoints):
                vol = nifti_array[..., t]
                num_slices = vol.shape[slice_axis]

                for i in range(num_slices):
                    slice_data = np.take(vol, i, axis=slice_axis)

                    # Normalize slice
                    if np.max(slice_data) > np.min(slice_data):
                        slice_norm = (slice_data - np.min(slice_data)) / (np.max(slice_data) - np.min(slice_data))
                    else:
                        slice_norm = np.zeros_like(slice_data)
                    slice_img = (slice_norm * 255).astype(np.uint8)

                    # Convert to JPEG in memory
                    img_buffer = io.BytesIO()
                    Image.fromarray(slice_img).save(img_buffer, format="JPEG")
                    img_buffer.seek(0)

                    # Add to ZIP under its timepoint folder
                    zipf.writestr(f"timepoint_{t:03d}/slice_{i:03d}.jpeg", img_buffer.read())

        zip_buffer.seek(0)
        return zip_buffer.getvalue(), zip_filename, timepoints

    except Exception as e:
        logger.error(f"NIfTI 4D to JPEG conversion failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"NIfTI 4D to JPEG conversion failed: {str(e)}")

   