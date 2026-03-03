#convert 3D DICOM to jpeg image 
import os  
from PIL import Image  
import pydicom  
import numpy as np
import shutil  
import logging



# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def convertDcmDir4D(input_dir, output_dir):

    try:
        # Create temporary output directory
        os.makedirs(output_dir, exist_ok=True)
        output_zip = os.path.join(output_dir, "dicom_4d_output")
        num_slices = 0

        # Get list of DICOM files
        dcm_files = [os.path.join(input_dir, f) for f in os.listdir(input_dir) if f.endswith('.dcm')]
        if not dcm_files:
            raise ValueError("No DICOM files found in directory")

        for dcm_file in dcm_files:
            ds = pydicom.dcmread(dcm_file)
            if 'PixelData' not in ds:
                continue

            pixel_array = ds.pixel_array
            if len(pixel_array.shape) != 4:
                logger.warning(f"Skipping {dcm_file}: Expected 4D array, got shape {pixel_array.shape}")
                continue

            # Process each frame and slice
            for frame_idx in range(pixel_array.shape[0]):  # Time frames
                for slice_idx in range(pixel_array.shape[1]):  # Slices
                    image_array = pixel_array[frame_idx, slice_idx]
                    # Normalize pixel values to 0-255
                    image_array = ((image_array - image_array.min()) / (image_array.max() - image_array.min() + 1e-6)) * 255.0
                    image_array = np.array(image_array, dtype=np.uint8)
                    image = Image.fromarray(image_array)

                    # Save JPEG
                    output_filepath = os.path.join(output_dir, f"frame_{frame_idx:03d}_slice_{slice_idx:03d}.jpeg")
                    image.save(output_filepath, 'JPEG')
                    num_slices += 1

        # Create zip archive
        shutil.make_archive(output_zip, 'zip', output_dir)
        zip_path = output_zip + '.zip'

        # Read zip file as bytes
        with open(zip_path, 'rb') as f:
            zip_bytes = f.read()

        return zip_bytes, zip_path, num_slices

    except Exception as e:
        logger.error(f"4D DICOM conversion failed: {str(e)}")
        raise