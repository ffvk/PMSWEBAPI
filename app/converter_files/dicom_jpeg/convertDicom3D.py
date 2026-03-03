import os
import io
import zipfile
from PIL import Image
import pydicom
import numpy as np
import shutil

def convertDicom3Dcm(file_data, converted_img_path):
    try:
        # Read DICOM file from bytes
        input_stream = io.BytesIO(file_data)
        dcm = pydicom.dcmread(input_stream, force=True)
        
        # Create temporary output directory
        output_dir = os.path.join(os.path.dirname(converted_img_path), "temp_dicom_slices")
        os.makedirs(output_dir, exist_ok=True)
        
        # Extract pixel data from DICOM file
        dicom_image = dcm.pixel_array
        dims = dicom_image.shape
        num_slices = dims[0]  # Assuming first dimension is the number of slices
        
        # Process each slice
        for slice_idx in range(num_slices):
            # Extract single slice
            image_array = dicom_image[slice_idx, :, :]  # Adjusted for [slices, height, width]
            
            # Normalize pixel values to 0-255
            image_array = ((image_array - image_array.min()) / 
                         (image_array.max() - image_array.min() + 1e-6)) * 255.0
            image_array = np.array(image_array, dtype=np.uint8)
            
            # Convert to PIL Image and save as JPEG
            image = Image.fromarray(image_array)
            output_filepath = os.path.join(output_dir, f"slice_{slice_idx:03d}.jpeg")
            image.save(output_filepath, 'JPEG', quality=95)
        
        # Create zip archive
        output_zip = os.path.splitext(converted_img_path)[0]
        shutil.make_archive(output_zip, 'zip', output_dir)
        
        # Read zip file bytes
        zip_path = f"{output_zip}.zip"
        with open(zip_path, 'rb') as f:
            zip_bytes = f.read()
        
        # Clean up temporary files
        shutil.rmtree(output_dir)
        if os.path.exists(zip_path):
            os.remove(zip_path)
        
        # Define final blob path
        final_blob_path = f"{output_zip}.zip"
        
        return zip_bytes, final_blob_path, num_slices
    
    except Exception as e:
        raise Exception(f"Error in convertDicom3Dcm: {str(e)}")