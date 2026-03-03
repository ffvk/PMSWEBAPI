import io
import logging
import numpy as np
from PIL import Image
from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, UID
from app.utils.blob_helper import upload_file_to_blob


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def convert_image_to_dicom(file_data: bytes, converted_file_path: str) -> None:
    """
    Converts an image to DICOM format and uploads it to Blob Storage.
    """
    try:
        # Retrieve image data from Blob Storage
        # file_data = download_file_from_blob(original_image_path)
        inputImage = Image.open(io.BytesIO(file_data))
        
         # Convert image to grayscale ('L' mode)
        # inputImage = inputImage.convert('L')


        # Initialize DICOM dataset
        ds = Dataset()
        ds.prefix = 'DICM'
        ds.preamble = b"\0" * 128
        ds.PatientName = "Anonymous"

        # File Meta
        file_meta = FileMetaDataset()
        file_meta.MediaStorageSOPClassUID = UID("1.2.840.10008.5.1.4.1.1.2")
        file_meta.MediaStorageSOPInstanceUID = UID("1.2.3")
        file_meta.ImplementationClassUID = UID("1.2.3.4")
        file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
        ds.file_meta = file_meta

        # Convert image to appropriate DICOM format
        if inputImage.mode == 'L':
            np_image = np.array(inputImage.getdata(), dtype=np.uint8)
            ds.Rows = inputImage.height
            ds.Columns = inputImage.width
            ds.PhotometricInterpretation = "MONOCHROME1"
            ds.SamplesPerPixel = 1
            ds.BitsStored = 8
            ds.BitsAllocated = 8
            ds.HighBit = 7
            ds.PixelRepresentation = 0
            ds.PixelData = np_image.tobytes()

        # elif inputImage.mode in ['RGB', 'RGBA']:
        elif inputImage.mode == 'RGBA' or inputImage.mode=='RGB':
            np_image = np.array(inputImage.convert('RGB'), dtype=np.uint8)
            ds.Rows = inputImage.height
            ds.Columns = inputImage.width
            ds.PhotometricInterpretation = "RGB"
            ds.SamplesPerPixel = 3
            ds.BitsStored = 8
            ds.BitsAllocated = 8
            ds.HighBit = 7
            ds.PixelRepresentation = 0
            ds.PlanarConfiguration = 0
            ds.PixelData = np_image.tobytes()
        else:
            raise ValueError(f"Unsupported image mode: {inputImage.mode}")

        # Save the DICOM image to a blob
        with io.BytesIO() as dicom_file:
            ds.save_as(dicom_file)
            dicom_file.seek(0)
            dicom_bytes = dicom_file.read()
            
            upload_file_to_blob(dicom_bytes, converted_file_path, is_dicom=True)
            logger.info(f"Converted and uploaded DICOM file to {converted_file_path}")
            
            return len(dicom_bytes) / (1024 * 1024)  # return size in MB
    except Exception as e:
        logger.error(f"Failed to convert image to DICOM: {str(e)}")
        raise Exception(f"Failed to convert image to DICOM: {str(e)}")