
import nrrd
from PIL import Image
import numpy as np
import os, shutil, io

from PIL import Image
import pydicom
import numpy as np
import logging
import shutil

# logging.basicConfig(level=logging.INFO)
# logger = logging.getLogger(__name__)

def nrrd_to_jpeg(nrrd_file_path: str, converted_img_path:str)->bytes:

    try:
    
        data, header = nrrd.read(nrrd_file_path)

        output_dir = os.path.join(os.path.dirname(converted_img_path), "temp_jpeg_slices")
        os.makedirs(output_dir, exist_ok=True)
        # logger.error(f"nrrd_jpeg_conversion start import")

        for slice_idx in range(data.shape[2]):  
                    # Set the pixel data
                    image_array = data[:, :, slice_idx]
                    # Normalize pixel values to 0-255
                    image_array = ((image_array - image_array.min()) / (image_array.max() - image_array.min()+ 1e-6)) * 255.0
                    image_array = np.array(image_array, dtype=np.uint8)
                    
                    image = Image.fromarray(image_array)
                    output_filepath = os.path.join(output_dir,f"slice{slice_idx:03d}.jpeg")    
                    image.save(output_filepath,'JPEG')

        output_zip_path = os.path.splitext(converted_img_path)[0]
        shutil.make_archive(output_zip_path, 'zip', output_dir)

        # logger.error(f"nrrd_jpeg_conversion output zip created")

        zip_path = f"{output_zip_path}.zip"
        with open(zip_path, 'rb') as f:
            zip_bytes = f.read()
            
            # Clean up temporary files
        shutil.rmtree(output_dir)
        if os.path.exists(zip_path):
            os.remove(zip_path)
            
            # Define final blob path
        final_blob_path = zip_path  

        return zip_bytes,final_blob_path    

    except Exception as e:
            raise Exception(f"Error in nrrdJpeg: {str(e)}")