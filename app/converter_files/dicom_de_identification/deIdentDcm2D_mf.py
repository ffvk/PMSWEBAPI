import pydicom
from app.utils.blob_helper import upload_file_to_blob
import io
import logging
import os
logger = logging.getLogger(__name__)

def deidentify_2D(input_file, converted_file_path: str):
    try:
        # Read the original DICOM file
        ds = pydicom.dcmread(input_file)

        # List of tags to remove for de-identification
        tags_to_remove = [
            (0x0008, 0x0014), (0x0008, 0x0018), (0x0008, 0x0050), (0x0008, 0x0080),
            (0x0008, 0x0081), (0x0008, 0x0090), (0x0008, 0x0092), (0x0008, 0x0094),
            (0x0008, 0x1010), (0x0008, 0x1030), (0x0008, 0x103E), (0x0008, 0x1040),
            (0x0008, 0x1048), (0x0008, 0x1050), (0x0008, 0x1060), (0x0008, 0x1070),
            (0x0008, 0x1080), (0x0008, 0x1155), (0x0008, 0x2111), (0x0010, 0x0010),
            (0x0010, 0x0020), (0x0010, 0x0030), (0x0010, 0x0032), (0x0010, 0x0040),
            (0x0010, 0x1000), (0x0010, 0x1001), (0x0010, 0x1010), (0x0010, 0x1020),
            (0x0010, 0x1030), (0x0010, 0x1090), (0x0010, 0x2160), (0x0010, 0x2180),
            (0x0010, 0x21B0), (0x0010, 0x4000), (0x0018, 0x1000), (0x0018, 0x1030),
            (0x0020, 0x000D), (0x0020, 0x000E), (0x0020, 0x0010), (0x0020, 0x0052),
            (0x0020, 0x0200), (0x0020, 0x4000), (0x0040, 0x0275), (0x0040, 0xA124),
            (0x0040, 0xA730), (0x0088, 0x0140), (0x3006, 0x0024), (0x3006, 0x00C2)
        ]

        for tag in tags_to_remove:
            if tag in ds:
                ds[tag].value = ""

        # Modify UIDs for full anonymization
        ds.SOPInstanceUID = pydicom.uid.generate_uid()
        ds.StudyInstanceUID = pydicom.uid.generate_uid()
        ds.SeriesInstanceUID = pydicom.uid.generate_uid()

        # Save the de-identified DICOM file to memory
        with io.BytesIO() as buffer:
            ds.save_as(buffer)
            buffer.seek(0)
            data_bytes = buffer.read()

            # Upload to blob storage
            return data_bytes
            

    except Exception as e:
        logger.error(f"Error in deidentify_2D for {converted_file_path}: {str(e)}")
        raise