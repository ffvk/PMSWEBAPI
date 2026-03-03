from PIL import Image  
import numpy as np
import io
from fastapi import HTTPException
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def tiff2D_jpeg(image_array: np.ndarray, converted_file_path: str) -> bytes:
    """
    Convert a 2D TIFF image to JPEG and return the JPEG bytes.
    """
    try:
        image_array = ((image_array - image_array.min()) / (image_array.max() - image_array.min())) * 255.0
        image_array = image_array.astype(np.uint8)
        image = Image.fromarray(image_array)
        
        with io.BytesIO() as buffer:
            image.save(buffer, format='JPEG')
            buffer.seek(0)
            jpeg_bytes = buffer.read()
        return jpeg_bytes
    except Exception as e:
        logger.error(f"TIFF to JPEG conversion failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"TIFF to JPEG conversion failed: {str(e)}")

       


