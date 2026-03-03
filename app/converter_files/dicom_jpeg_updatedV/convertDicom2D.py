from PIL import Image  
import numpy as np  
import pydicom
from io import BytesIO

def convert2DDcm(dicom_bytes):
    ds = pydicom.dcmread(BytesIO(dicom_bytes))
    image_array = ds.pixel_array.astype(np.float32)

    # Apply rescale slope/intercept
    slope = getattr(ds, 'RescaleSlope', 1)
    intercept = getattr(ds, 'RescaleIntercept', 0)
    image_array = image_array * slope + intercept

    # Use DICOM windowing if available
    if hasattr(ds, 'WindowCenter') and hasattr(ds, 'WindowWidth'):
        center = ds.WindowCenter
        width = ds.WindowWidth
        # Handle sequences or arrays
        if isinstance(center, pydicom.multival.MultiValue):
            center = center[0]
        if isinstance(width, pydicom.multival.MultiValue):
            width = width[0]

        lower = center - (width / 2)
        upper = center + (width / 2)
        image_array = np.clip(image_array, lower, upper)
    else:
        # Fallback: use min–max scaling
        image_array = np.clip(image_array, np.min(image_array), np.max(image_array))
    # Normalize pixel values to 0-255
    image_array = ((image_array - image_array.min()) / (image_array.max() - image_array.min())) * 255.0
    image_array = np.array(image_array, dtype=np.uint8)
        
    # Create PIL Image object from numpy array
    image = Image.fromarray(image_array)#, col)
                
    # Save the image as JPEG
    buffer = BytesIO()
    image.save(buffer, format="JPEG")
    return buffer.getvalue()