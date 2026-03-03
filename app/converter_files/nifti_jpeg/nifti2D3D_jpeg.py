import nibabel as nib
import numpy as np
import math
from PIL import Image
import io

from fastapi import HTTPException
import logging
import zipfile
import os

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def nifti2D3D_to_jpeg(nifti_array: np.ndarray, converted_file_path: str) -> tuple[bytes, str, int]:
    """
    Convert a 2D or 3D NIfTI image to JPEG(s) and return the bytes, blob path, and number of slices.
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

        def process_slice(image_array, slice_idx):
            # Normalize to 0–255 safely
            if image_array.max() == image_array.min():
                image_array = np.zeros_like(image_array)
            else:
                image_array = ((image_array - image_array.min()) / (image_array.max() - image_array.min())) * 255.0
            image_array = image_array.astype(np.uint8)
            image = Image.fromarray(image_array)
            with io.BytesIO() as buffer:
                image.save(buffer, format="JPEG")
                buffer.seek(0)
                return buffer.read()

        if len(dims) == 2 or (len(dims) == 3 and dims[2] ==1):
            # Single JPEG for 2D image
            final_blob_path = converted_file_path.rstrip('.jpeg') + '.jpeg'
            slice_2d = nifti_array if len(dims) == 2 else nifti_array[:, :, 0]
            jpeg_bytes = process_slice(slice_2d, 0)
            return jpeg_bytes, final_blob_path, 1
        else:
            # ZIP file for 3D image slices
            zip_filename = os.path.basename(converted_file_path.rstrip('.jpeg')) + '.zip'
            zip_blob_path = f"{converted_file_path.rstrip('.jpeg')}/{zip_filename}"
            zip_buffer = io.BytesIO()
            with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                for slice_idx in range(dims[2]):
                    jpeg_bytes = process_slice(nifti_array[:, :, slice_idx], slice_idx)
                    zip_file.writestr(f"slice_{slice_idx:03d}.jpeg", jpeg_bytes)
            zip_buffer.seek(0)
            zip_bytes = zip_buffer.getvalue()
            return zip_bytes, zip_blob_path, dims[2]

    except Exception as e:
        logger.error(f"NIfTI to JPEG conversion failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"NIfTI to JPEG conversion failed: {str(e)}")
