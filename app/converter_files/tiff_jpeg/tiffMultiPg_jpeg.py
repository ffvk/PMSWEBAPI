
import tifffile as tf 
from PIL import Image  
import numpy as np
import os, shutil
import io
import zipfile
from app.utils.blob_helper import upload_file_to_blob
import logging
from fastapi import HTTPException


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)



def tiffMulti_jpeg(image_arr: np.ndarray, converted_file_path: str) -> tuple[bytes, str]:
    """
    Convert a multi-page TIFF to JPEGs, create a ZIP archive, and return the ZIP bytes and path.
    """
    if converted_file_path.lower().endswith('.jpeg'):
        converted_file_path = converted_file_path[:-5]
    
    zip_filename = os.path.basename(converted_file_path) + '.zip'
    zip_blob_path = f"{converted_file_path}/{zip_filename}"
    
    try:
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            for page in range(image_arr.shape[0]):
                image_array = image_arr[page, :, :]
                image_array = ((image_array - image_array.min()) / (image_array.max() - image_array.min())) * 255.0
                image_array = image_array.astype(np.uint8)
                image = Image.fromarray(image_array)
                img_byte_arr = io.BytesIO()
                image.save(img_byte_arr, format='JPEG')
                img_byte_arr.seek(0)
                zip_file.writestr(f"page{page:03d}.jpeg", img_byte_arr.read())
        
        zip_buffer.seek(0)
        zip_bytes = zip_buffer.getvalue()
        return zip_bytes, zip_blob_path
    except Exception as e:
        logger.error(f"Failed to create ZIP file: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to create ZIP file: {str(e)}")

