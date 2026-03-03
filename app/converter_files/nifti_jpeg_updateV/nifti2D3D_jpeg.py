"""
    Convert a 2D and 3D NIfTI image to JPEG slices.
"""    

import nibabel as nib
import numpy as np
from PIL import Image
import io, zipfile, math
from fastapi import HTTPException
from app.utils.logger_config import logger

def nifti2D3D_to_jpeg(nifti_array: np.ndarray, converted_file_path: str):
    try:
        # --- Apply NaN handling ---
        if np.isnan(nifti_array).any():
            logger.info("NaN values found, replacing with 0")
            nifti_array = np.nan_to_num(nifti_array)

        if math.isnan(np.min(nifti_array)):
            raise ValueError("Input still has NaN values after cleaning.")

        # --- If 2D NIfTI ---
        if nifti_array.ndim == 2:
            slice_data = np.nan_to_num(nifti_array, nan=0.0)
            min_val, max_val = np.min(slice_data), np.max(slice_data)

            if max_val == min_val:
                slice_norm = np.full(slice_data.shape, 128, dtype=np.uint8)
            else:
                slice_norm = ((slice_data - min_val) / (max_val - min_val) * 255).astype(np.uint8)

            # Save JPEG in memory
            buffer = io.BytesIO()
            Image.fromarray(slice_norm).save(buffer, format="JPEG")
            buffer.seek(0)

            return buffer.read(), converted_file_path.rstrip('.jpeg') + ".jpeg", 1

        # --- If 3D NIfTI ---
        slice_axis = 2  # default axis
        num_slices = nifti_array.shape[slice_axis]

        zip_filename = converted_file_path.rstrip('.jpeg') + ".zip"
        zip_buffer = io.BytesIO()

        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zipf:
            for i in range(num_slices):
                slice_data = np.take(nifti_array, i, axis=slice_axis)
                slice_data = np.nan_to_num(slice_data, nan=0.0)
                min_val, max_val = np.min(slice_data), np.max(slice_data)

                if max_val == min_val:
                    img_arr = np.full(slice_data.shape, 128, dtype=np.uint8)
                else:
                    img_arr = ((slice_data - min_val) / (max_val - min_val) * 255).astype(np.uint8)

                # Save each slice as JPEG in memory
                img_buffer = io.BytesIO()
                Image.fromarray(img_arr).save(img_buffer, format="JPEG")
                img_buffer.seek(0)
                zipf.writestr(f"slice_{i:03d}.jpeg", img_buffer.read())

        zip_buffer.seek(0)
        return zip_buffer.getvalue(), zip_filename, num_slices

    except Exception as e:
        logger.error(f"NIfTI to JPEG conversion failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"NIfTI to JPEG conversion failed: {str(e)}")
    
