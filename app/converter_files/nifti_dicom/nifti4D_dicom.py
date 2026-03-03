import pydicom
from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.uid import generate_uid, MRImageStorage, ExplicitVRLittleEndian
import numpy as np
import datetime
import os
import io
import zipfile
import math
from fastapi import HTTPException
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def nifti4D_to_dicom(nifti_array: np.ndarray, affine: np.ndarray, converted_file_path: str) -> tuple[bytes, str, int]:
    """
    Convert a 4D NIfTI image to DICOM files, zip them, and return ZIP bytes, path, and slice count.
    """
    try:
        # Replace NaNs and infinite values with 0
        if np.isnan(nifti_array).any() or np.isinf(nifti_array).any():
            logger.info("NaN or infinite values found in NIfTI image. Replacing with 0.")
            nifti_array = np.nan_to_num(nifti_array, nan=0.0, posinf=0.0, neginf=0.0)

        if math.isnan(np.min(nifti_array)):
            raise ValueError("Input NIfTI image still has NaN values after cleaning.")

        if not converted_file_path.endswith('/'):
            converted_file_path += '/'

        zip_filename = os.path.basename(converted_file_path.rstrip('/')) + '_dicom.zip'
        zip_blob_path = converted_file_path + zip_filename

        pixel_spacing_x = round(np.linalg.norm(affine[:3, 0]), 6)
        pixel_spacing_y = round(np.linalg.norm(affine[:3, 1]), 6)
        slice_thickness = round(np.linalg.norm(affine[:3, 2]), 6)

        dims = nifti_array.shape
        study_instance_uid = generate_uid()
        series_instance_uid = generate_uid()
        dt = datetime.datetime.now()
        date_string = dt.strftime("%Y%m%d")
        time_string = dt.strftime("%H%M%S")

        total_slices = 0
        zip_buffer = io.BytesIO()

        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            for vol in range(dims[3]):
                for slice_idx in range(dims[2]):
                    file_meta = FileMetaDataset()
                    file_meta.MediaStorageSOPClassUID = MRImageStorage
                    file_meta.MediaStorageSOPInstanceUID = generate_uid()
                    file_meta.ImplementationClassUID = generate_uid()
                    file_meta.TransferSyntaxUID = ExplicitVRLittleEndian

                    ds = Dataset()
                    ds.file_meta = file_meta
                    ds.preamble = b"\0" * 128

                    ds.PatientName = 'Anonymous'
                    ds.PatientID = '12345'
                    ds.StudyInstanceUID = study_instance_uid
                    ds.SeriesInstanceUID = series_instance_uid
                    ds.SOPInstanceUID = file_meta.MediaStorageSOPInstanceUID
                    ds.SOPClassUID = file_meta.MediaStorageSOPClassUID
                    ds.Modality = "MR"
                    ds.SeriesNumber = vol + 1
                    ds.InstanceNumber = slice_idx + 1
                    ds.ImagePositionPatient = [str(round(x, 6)) for x in affine[:3, 3]]
                    ds.ImageOrientationPatient = [str(round(x, 6)) for x in np.concatenate([
                        affine[:3, 0] / np.linalg.norm(affine[:3, 0]),
                        affine[:3, 1] / np.linalg.norm(affine[:3, 1])
                    ])]
                    ds.SamplesPerPixel = 1
                    ds.PhotometricInterpretation = "MONOCHROME2"
                    ds.Rows = dims[0]
                    ds.Columns = dims[1]
                    ds.BitsAllocated = 16
                    ds.BitsStored = 16
                    ds.HighBit = 15
                    ds.PixelRepresentation = 0
                    ds.PixelSpacing = [pixel_spacing_x, pixel_spacing_y]
                    ds.SliceThickness = slice_thickness
                    ds.ContentDate = date_string
                    ds.ContentTime = time_string

                    image_array = nifti_array[:, :, slice_idx, vol]
                    min_val = np.min(image_array)
                    max_val = np.max(image_array)
                    pixel_array = np.zeros_like(image_array, dtype=np.uint16) if max_val == min_val else \
                        ((image_array - min_val) / (max_val - min_val) * 65535).astype(np.uint16)

                    ds.PixelData = pixel_array.tobytes()

                    dicom_bytes_io = io.BytesIO()
                    ds.save_as(dicom_bytes_io)
                    dicom_bytes_io.seek(0)
                    dicom_filename = f"vol_{vol+1:03d}/slice_{slice_idx:03d}.dcm"
                    zip_file.writestr(dicom_filename, dicom_bytes_io.read())
                    total_slices += 1

        zip_buffer.seek(0)
        zip_bytes = zip_buffer.getvalue()
        return zip_bytes, zip_blob_path, total_slices

    except Exception as e:
        logger.error(f"4D NIfTI to DICOM conversion failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"4D NIfTI to DICOM conversion failed: {str(e)}")
