# NifTI4D_JPEG.py
import nibabel as nib
import numpy as np
import math
from PIL import Image
import io
import os
from fastapi import HTTPException
import logging
import zipfile

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def nifti4D_to_jpeg(nifti_array: np.ndarray, converted_file_path: str) -> tuple[bytes, str, int]:
    """
    Convert a 4D NIfTI image to JPEGs, create a ZIP archive, and return the ZIP bytes, path, and slice count.
    """
    try:
        # Replace NaN values with 0
        if np.isnan(nifti_array).any():
            logger.info("NaN values found in NIfTI image. Replacing with 0.")
            nifti_array = np.nan_to_num(nifti_array)

        # Final NaN check
        if math.isnan(np.min(nifti_array)):
            raise ValueError("Input NIfTI image still has NaN values after cleaning.")

        dims = nifti_array.shape

        # Ensure the output path ends with '/' to treat it as folder
        if not converted_file_path.endswith('/'):
            converted_file_path += '/'

        zip_filename = os.path.basename(converted_file_path.rstrip('/')) + '.zip'
        zip_blob_path = converted_file_path + zip_filename
        total_slices = 0

        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            for vol in range(dims[3]):
                for slice_idx in range(dims[2]):
                    image_array = nifti_array[:, :, slice_idx, vol]
                    # Normalize to 0–255 safely
                    if image_array.max() == image_array.min():
                        image_array = np.zeros_like(image_array)
                    else:
                        image_array = ((image_array - image_array.min()) / (image_array.max() - image_array.min())) * 255.0
                    image_array = image_array.astype(np.uint8)
                    image = Image.fromarray(image_array)
                    img_byte_arr = io.BytesIO()
                    image.save(img_byte_arr, format="JPEG")
                    img_byte_arr.seek(0)
                    slice_filename = f"vol_{vol+1:03d}/slice_{slice_idx:03d}.jpeg"
                    zip_file.writestr(slice_filename, img_byte_arr.read())
                    total_slices += 1

        zip_buffer.seek(0)
        zip_bytes = zip_buffer.getvalue()
        return zip_bytes, zip_blob_path, total_slices

    except Exception as e:
        logger.error(f"4D NIfTI to JPEG conversion failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"4D NIfTI to JPEG conversion failed: {str(e)}")
