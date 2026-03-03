import os
import pydicom
import io
import logging
import zipfile
from pydicom.uid import generate_uid
from fastapi import HTTPException

logger = logging.getLogger(__name__)

def deidentify(input_dir: str, output_dir: str) -> tuple[bytes, str, int]:
    """
    De-identify DICOM files in the input directory, zip them, and return ZIP bytes, path, and file count.
    """
    try:
        # Ensure input_dir is a valid directory
        if not os.path.isdir(input_dir):
            raise ValueError(f"Input path {input_dir} is not a valid directory")

        # Ensure output_dir ends with a slash
        if not output_dir.endswith('/'):
            output_dir += '/'

        # Create ZIP filename and path
        zip_filename = os.path.basename(output_dir.rstrip('/')) + '_deidentified_dicom.zip'
        zip_blob_path = output_dir + zip_filename

        # Initialize ZIP buffer
        zip_buffer = io.BytesIO()
        total_files = 0

        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            i = 0
            for entry in os.scandir(input_dir):
                if not entry.is_file():
                    continue

                # Read the original DICOM file
                ds = pydicom.dcmread(entry.path)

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
                ds.SOPInstanceUID = generate_uid()
                ds.StudyInstanceUID = generate_uid()
                ds.SeriesInstanceUID = generate_uid()

                # Save the de-identified DICOM file to memory
                dicom_bytes_io = io.BytesIO()
                ds.save_as(dicom_bytes_io)
                dicom_bytes_io.seek(0)
                dicom_filename = f"slice{i:03d}.dcm"
                zip_file.writestr(dicom_filename, dicom_bytes_io.read())
                total_files += 1
                logger.info(f"De-identified file {dicom_filename} added to ZIP")
                i += 1

        zip_buffer.seek(0)
        zip_bytes = zip_buffer.getvalue()
        return zip_bytes, zip_blob_path, total_files

    except Exception as e:
        logger.error(f"Error in deidentify for directory {input_dir}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"De-identification failed: {str(e)}")