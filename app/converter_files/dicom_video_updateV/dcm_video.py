import os
import io
import cv2
import pydicom
import numpy as np
import tempfile
import zipfile
import py7zr
from app.utils.logger_config import logger
from app.utils.blob_helper import upload_file_in_chunks


def get_pixels(dcm):
    """Return pixel data after applying rescale slope/intercept."""
    data = dcm.pixel_array.astype(np.float32)
    slope = float(getattr(dcm, "RescaleSlope", 1))
    intercept = float(getattr(dcm, "RescaleIntercept", 0))
    return data * slope + intercept


def apply_window(image, dcm):
    """Apply DICOM WC/WW if available, else normalize min–max."""
    wc = getattr(dcm, "WindowCenter", None)
    ww = getattr(dcm, "WindowWidth", None)

    if isinstance(wc, pydicom.multival.MultiValue):
        wc = float(wc[0])
    if isinstance(ww, pydicom.multival.MultiValue):
        ww = float(ww[0])

    if wc is not None and ww is not None:
        img_min = wc - ww / 2
        img_max = wc + ww / 2
        windowed = np.clip(image, img_min, img_max)
    else:
        windowed = image.copy()

    windowed = windowed - np.min(windowed)
    if np.max(windowed) > 0:
        windowed = windowed / np.max(windowed)
    windowed = (windowed * 255).astype(np.uint8)

    return windowed


async def dicom_video_conversion(input_stream: io.BytesIO, filename_without_ext: str, fps: int = 10):
    """Convert DICOM (single, multi-frame, or folder in .zip/.7z) to video, upload to blob."""

    extracted_dir = None
    temp_in_path = None
    try:
        if input_stream is None:
            raise ValueError("Input stream is None")

        # Create temp dir
        extracted_dir = tempfile.mkdtemp()
        # file_bytes = input_stream.read()
        if isinstance(input_stream, (bytes, bytearray)):
            file_bytes = input_stream
        elif isinstance(input_stream, io.BytesIO):
            file_bytes = input_stream.read()
        else:
            raise TypeError(f"Unsupported input type: {type(input_stream)}")

        # Save input to temp file
        with tempfile.NamedTemporaryFile(delete=False) as temp_in:
            temp_in.write(file_bytes)
            temp_in_path = temp_in.name

        dicom_path = None

        # --- Try ZIP ---
        try:
            with zipfile.ZipFile(io.BytesIO(file_bytes), "r") as zf:
                zf.extractall(extracted_dir)
                logger.info(f"Extracted ZIP archive to {extracted_dir}")
        except zipfile.BadZipFile:
            # --- Try 7z ---
            try:
                with py7zr.SevenZipFile(io.BytesIO(file_bytes), mode="r") as zf:
                    zf.extractall(path=extracted_dir)
                    logger.info(f"Extracted .7z archive to {extracted_dir}")
            except Exception:
                # Raw DICOM
                dicom_path = os.path.join(extracted_dir, "input.dcm")
                with open(dicom_path, "wb") as f:
                    f.write(file_bytes)
                logger.info("Input treated as direct DICOM file")

        # --- Find DICOM files ---
        dicom_files = []
        if dicom_path is None:
            for root, _, files in os.walk(extracted_dir):
                for f in files:
                    path = os.path.join(root, f)
                    try:
                        ds = pydicom.dcmread(path, stop_before_pixels=True, force=True)
                        if hasattr(ds, "SOPClassUID"):
                            dicom_files.append(path)
                            logger.info(f"Valid DICOM found: {path}")
                    except Exception:
                        logger.debug(f"Skipping non-DICOM: {path}")
        else:
            dicom_files = [dicom_path]

        if not dicom_files:
            raise ValueError("No DICOM files found in input")

        # --- Load datasets ---
        ds = None
        for f in dicom_files:
            tmp_ds = pydicom.dcmread(f, force=True)
            if hasattr(tmp_ds, "NumberOfFrames") and "PixelData" in tmp_ds:
                ds = tmp_ds
                logger.info(f"Using multi-frame DICOM: {f}")
                break

        frames = []
        if ds:  # Multi-frame
            data = get_pixels(ds)
            for i in range(data.shape[0]):
                frames.append(apply_window(data[i, :, :], ds))
        else:  # Series of slices
            datasets = [pydicom.dcmread(f, force=True) for f in dicom_files]

            def sort_key(x):
                if hasattr(x, "InstanceNumber"):
                    return int(x.InstanceNumber)
                elif hasattr(x, "ImagePositionPatient"):
                    return float(x.ImagePositionPatient[2])
                return 0

            datasets.sort(key=sort_key)
            for d in datasets:
                frames.append(apply_window(get_pixels(d), d))

        # --- Setup video writer ---
        h, w = frames[0].shape
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as temp_video:
            temp_video_path = temp_video.name

        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(temp_video_path, fourcc, fps, (w, h), isColor=True)

        if not writer.isOpened():
            raise RuntimeError("Failed to open video writer")

        for frame in frames:
            img_bgr = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
            writer.write(img_bgr)

        writer.release()
        logger.info(f"Video temporarily saved at {temp_video_path}")

        # --- Upload to blob ---
        with open(temp_video_path, "rb") as f:
            video_bytes = f.read()

        upload_filename = f"{filename_without_ext}.mp4"
        await upload_file_in_chunks(video_bytes, upload_filename, len(video_bytes))
        logger.info(f"Uploaded video to blob: {upload_filename}")

        # Cleanup
        os.remove(temp_video_path)
        if extracted_dir and os.path.exists(extracted_dir):
            for root, dirs, files in os.walk(extracted_dir, topdown=False):
                for name in files:
                    os.remove(os.path.join(root, name))
                for name in dirs:
                    os.rmdir(os.path.join(root, name))
            os.rmdir(extracted_dir)
        if temp_in_path and os.path.exists(temp_in_path):
            os.remove(temp_in_path)

        size = round(len(video_bytes) / (1024 * 1024), 4)
        filename = os.path.basename(upload_filename)
        converted_type = "DICOM_VIDEO"

        logger.info(f"DICOM to video completed successfully: {filename} ({converted_type})")

        return {
            "size": size,
            "converted_filename": filename,
            "converted_type": converted_type,
            "converted_blob_path": upload_filename,
        }

    except Exception as e:
        logger.error(f"DICOM to video conversion failed: {e}")
        return {"error": str(e)}