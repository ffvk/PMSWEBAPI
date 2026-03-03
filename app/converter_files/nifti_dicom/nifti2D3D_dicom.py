# 2D, 3D NifTI to DICOM Image Convertor
import nibabel as nib
import pydicom
from pydicom.dataset import Dataset, FileDataset, FileMetaDataset
from pydicom.uid import UID, ExplicitVRLittleEndian, ImplicitVRLittleEndian
import numpy as np
import datetime, os, shutil, math
import io
import logging
from fastapi import HTTPException
import zipfile





logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def nifti2D3D_to_dicom(nifti_array: np.ndarray, affine: np.ndarray, converted_file_path: str) -> tuple[list[bytes] | bytes, str, int]:
    """
    Convert a 2D or 3D NIfTI image to DICOM(s) and return the DICOM bytes, blob path, and number of slices.
    """
    try:
        # Replace NaN values with 0
        if np.isnan(nifti_array).any():
            logger.info("NaN values found in NIfTI image. Replacing with 0.")
            nifti_array = np.nan_to_num(nifti_array)

        # Final NaN check
        if np.isnan(np.min(nifti_array)):
            raise ValueError("Input NIfTI image still has NaN values after cleaning.")

        # Get the affine matrix
        pixel_spacing_x = round(np.linalg.norm(affine[:3, 0]), 6)  # column direction
        pixel_spacing_y = round(np.linalg.norm(affine[:3, 1]), 6)  # row direction
        slice_thickness = round(np.linalg.norm(affine[:3, 2]), 6)  # slice direction

        # Get basic info
        dims = nifti_array.shape
        study_instance_uid = pydicom.uid.generate_uid()
        series_instance_uid = pydicom.uid.generate_uid()
        dt = datetime.datetime.now()
        date_string = dt.strftime("%Y%m%d")
        time_string = dt.strftime("%H%M%S")

        num_slices = 1 if len(dims) == 2 else dims[2]
        final_blob_path = converted_file_path

        def process_slice(image_array, slice_idx):
            # Create DICOM file
            file_meta = FileMetaDataset()
            file_meta.MediaStorageSOPClassUID = pydicom.uid.MRImageStorage
            file_meta.MediaStorageSOPInstanceUID = pydicom.uid.generate_uid()
            file_meta.ImplementationClassUID = pydicom.uid.generate_uid()
            file_meta.TransferSyntaxUID = ExplicitVRLittleEndian

            ds = Dataset()
            ds.file_meta = file_meta
            ds.prefix = 'DICM'
            ds.preamble = b"\0" * 128

            # Add data elements
            ds.PatientName = 'Anonymous'
            ds.PatientID = '12345'
            ds.StudyInstanceUID = study_instance_uid
            ds.SeriesInstanceUID = series_instance_uid
            ds.SOPInstanceUID = file_meta.MediaStorageSOPInstanceUID
            ds.SOPClassUID = file_meta.MediaStorageSOPClassUID
            ds.Modality = "MR"
            ds.SeriesNumber = 1
            ds.InstanceNumber = slice_idx + 1
            ds.ImagePositionPatient = [str(round(x, 6)) for x in affine[:3, 3]]
            ds.ImageOrientationPatient = [str(round(x, 6)) for x in np.concatenate([
                affine[:3, 0] / np.linalg.norm(affine[:3, 0]),
                affine[:3, 1] / np.linalg.norm(affine[:3, 1])])]

            # Image-specific information
            ds.SamplesPerPixel = 1
            ds.PhotometricInterpretation = "MONOCHROME2"
            ds.Rows = image_array.shape[0]
            ds.Columns = image_array.shape[1]
            ds.BitsAllocated = 16
            ds.BitsStored = 16
            ds.HighBit = 15
            ds.PixelRepresentation = 0
            ds.PixelSpacing = [pixel_spacing_x, pixel_spacing_y]
            ds.SliceThickness = slice_thickness
            ds.ContentDate = date_string
            ds.ContentTime = time_string

            # Normalize pixel data to 0–65535
            if image_array.max() == image_array.min():
                image_array = np.zeros_like(image_array)
            else:
                image_array = ((image_array - image_array.min()) / (image_array.max() - image_array.min())) * 65535
            pixel_array = image_array.astype(np.uint16)
            ds.PixelData = pixel_array.tobytes()

            # Save to bytes
            with io.BytesIO() as dicom_file:
                ds.save_as(dicom_file)
                dicom_file.seek(0)
                return dicom_file.read()

        if len(dims) == 2 or (len(dims) == 3 and dims[2] == 1):
            # Single DICOM for 2D image
            final_blob_path = converted_file_path.rstrip('.dcm') + '.dcm'
            slice_2d = nifti_array if len(dims) == 2 else nifti_array[:, :, 0]
            dicom_bytes = process_slice(slice_2d, 0)
            return dicom_bytes, final_blob_path, 1
        else:
            # ZIP file for 3D image slices
            zip_filename = os.path.basename(converted_file_path.rstrip('.dcm')) + '.zip'
            zip_blob_path = f"{converted_file_path.rstrip('.dcm')}/{zip_filename}"
            zip_buffer = io.BytesIO()
            with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                for slice_idx in range(dims[2]):
                    slice_array = process_slice(nifti_array[:, :, slice_idx], slice_idx)
                    zip_file.writestr(f"slice_{slice_idx:03d}.dcm", slice_array)
            zip_buffer.seek(0)
            zip_bytes = zip_buffer.getvalue()
            return zip_bytes, zip_blob_path, dims[2]


    except Exception as e:
        logger.error(f"NIfTI to DICOM conversion failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"NIfTI to DICOM conversion failed: {str(e)}")