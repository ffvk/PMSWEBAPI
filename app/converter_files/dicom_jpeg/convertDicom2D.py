import pydicom
from pydicom.pixel_data_handlers.util import apply_voi_lut
from PIL import Image
import numpy as np
from io import BytesIO


def convert2DDcm(dicom_bytes):
    dicom_file = pydicom.dcmread(BytesIO(dicom_bytes))
    photometric = dicom_file.PhotometricInterpretation
    image_array = dicom_file.pixel_array

    if photometric in ["MONOCHROME1", "MONOCHROME2"]:
        image_array = apply_voi_lut(image_array, dicom_file)

        if photometric == "MONOCHROME1":
            image_array = np.amax(image_array) - image_array

        image_array = ((image_array - np.min(image_array)) / np.ptp(image_array)) * 255.0
        image_array = image_array.astype(np.uint8)

        image = Image.fromarray(image_array)

    elif photometric == "RGB":
        # Handle RGB
        if hasattr(dicom_file, 'PlanarConfiguration') and dicom_file.PlanarConfiguration == 1:
            # Only transpose if shape is (3, H, W)
            if image_array.shape[0] == 3 and image_array.ndim == 3:
                image_array = image_array.transpose(1, 2, 0)
            elif image_array.ndim == 3 and image_array.shape[2] == 3:
                # Already in HWC (interleaved) — do nothing
                pass
            else:
                raise ValueError(f"Unexpected shape with PlanarConfiguration=1: {image_array.shape}")
        elif image_array.ndim != 3 or image_array.shape[2] != 3:
            raise ValueError(f"Unexpected RGB image shape: {image_array.shape}")

        if image_array.dtype != np.uint8:
            image_array = image_array.astype(np.float32)
            for c in range(3):
                channel = image_array[..., c]
                ptp = np.ptp(channel)
                if ptp > 0:
                    image_array[..., c] = (channel - np.min(channel)) / ptp * 255.0
                else:
                    image_array[..., c] = 0
            image_array = image_array.astype(np.uint8)

        image = Image.fromarray(image_array, mode='RGB')

    else:
        raise ValueError(f"Unsupported Photometric Interpretation: {photometric}")

    buffer = BytesIO()
    image.save(buffer, format='JPEG')

    return buffer.getvalue()

