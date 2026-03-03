import pydicom
import numpy as np
import imageio
import os, io
import tempfile
from app.utils.blob_helper import upload_file_in_chunks
from app.utils.logger_config import logger
import zipfile
import py7zr


async def mfdicom_to_video(input_stream, filename_without_ext, original_filename=None):
    fps = 5
    extracted_dir = None

    try:
        if input_stream is None:
            raise ValueError("Input stream is None.")

        # Create temp dir for extraction
        extracted_dir = tempfile.mkdtemp()

        # Save input stream to temp file (keep suffix for identification)
        suffix = ""
        if original_filename:
            lower_name = original_filename.lower()
            if lower_name.endswith(".7z"):
                suffix = ".7z"
            elif lower_name.endswith(".zip"):
                suffix = ".zip"
            else:
                suffix = ".dcm"
        else:
            suffix = ".dcm"

        input_stream.seek(0)
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_in:
            file_bytes = input_stream.read()
            temp_in.write(file_bytes)
            temp_in_path = temp_in.name

        dicom_path = None

        # --- Unified Archive Handling ---
        try:
            with zipfile.ZipFile(io.BytesIO(file_bytes), "r") as zf:
                zf.extractall(extracted_dir)
                logger.info(f"Extracted ZIP to {extracted_dir}")
        except zipfile.BadZipFile:
            try:
                with py7zr.SevenZipFile(io.BytesIO(file_bytes), mode="r") as zf:
                    zf.extractall(path=extracted_dir)
                    logger.info(f"Extracted .7z files: {os.listdir(extracted_dir)}")
            except Exception:
                # Not an archive → treat as raw DICOM
                dicom_path = os.path.join(extracted_dir, "input.dcm")
                with open(dicom_path, "wb") as f:
                    f.write(file_bytes)
                logger.info("Treated input as direct DICOM file.")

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
                            logger.info(f"Valid DICOM detected: {path}")
                    except Exception:
                        logger.debug(f"Skipping non-DICOM file: {path}")
        else:
            dicom_files = [dicom_path]

        if not dicom_files:
            raise ValueError("No DICOM files found.")

        # --- Pick dataset ---
        ds = None
        for f in dicom_files:
            try:
                tmp_ds = pydicom.dcmread(f, force=True)
                if hasattr(tmp_ds, "NumberOfFrames") and "PixelData" in tmp_ds:
                    ds = tmp_ds
                    logger.info(f"Using multi-frame DICOM: {f}")
                    break
            except Exception as e:
                logger.debug(f"Skipping {f} due to error: {e}")

        if ds is None:
            if len(dicom_files) <= 1:
                raise ValueError("You can't upload 2D file, only 3D or multi-frame is supported")
            else:
                datasets = [pydicom.dcmread(f, force=True) for f in dicom_files]

        # --- Extract frames ---
        frames = []

        if ds and hasattr(ds, "NumberOfFrames"):
            slices = ds.pixel_array
            min_val, max_val = slices.min(), slices.max()
            for i in range(ds.NumberOfFrames):
                frame = slices[i]
                frame = ((frame - min_val) / (max_val - min_val) * 255).astype(np.uint8)
                if frame.ndim == 2:
                    frame = np.stack([frame]*3, axis=-1)
                frames.append(frame)

        else:
            datasets = [pydicom.dcmread(f) for f in dicom_files]
            def sort_key(ds):
                if hasattr(ds, "InstanceNumber"):
                    return int(ds.InstanceNumber)
                elif hasattr(ds, "ImagePositionPatient"):
                    return float(ds.ImagePositionPatient[2])
                elif hasattr(ds, "SliceLocation"):
                    return float(ds.SliceLocation)
                return 0

            datasets.sort(key=sort_key)
            slices = [ds.pixel_array for ds in datasets]
            volume = np.stack(slices, axis=0)
            min_val, max_val = volume.min(), volume.max()

            for i in range(volume.shape[0]):
                frame = ((volume[i] - min_val) / (max_val - min_val) * 255).astype(np.uint8)
                if frame.ndim == 2:
                    frame = np.stack([frame]*3, axis=-1)
                frames.append(frame)

        # --- Write video ---
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as temp_video_file:
            temp_path = temp_video_file.name

        writer = imageio.get_writer(temp_path, fps=fps, format='ffmpeg')
        for frame in frames:
            writer.append_data(frame)
        writer.close()

        logger.info(f"Video temporarily saved to {temp_path}")

        with open(temp_path, 'rb') as f:
            video_bytes = f.read()

        upload_filename = f"{filename_without_ext}.mp4"
        await upload_file_in_chunks(video_bytes, upload_filename, len(video_bytes))
        logger.info(f"Uploaded video to: {upload_filename}")

        # Clean up
        os.remove(temp_path)
        if extracted_dir and os.path.exists(extracted_dir):
            for root, dirs, files in os.walk(extracted_dir, topdown=False):
                for name in files:
                    os.remove(os.path.join(root, name))
                for name in dirs:
                    os.rmdir(os.path.join(root, name))
            os.rmdir(extracted_dir)
        os.remove(temp_in_path)

        return upload_filename

    except Exception as e:
        logger.error(f"DICOM to video conversion failed: {e}")
        return None





# WITHOUT ZIP

# async def mfdicom_to_video(input_stream, filename_without_ext):
#     fps = 5

#     try:
#         if input_stream is None:
#             raise ValueError("Input stream is None.")
#         ds = pydicom.dcmread(input_stream)

#         if 'NumberOfFrames' not in ds:
#             raise ValueError("Not a multi-frame DICOM.")

#         slices = ds.pixel_array
#         min_val = slices.min()
#         max_val = slices.max()

#         # Create a temporary file
#         with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as temp_video_file:
#             temp_path = temp_video_file.name

#         writer = imageio.get_writer(temp_path, fps=fps, format='ffmpeg')

#         for i in range(ds.NumberOfFrames):
#             frame = slices[i]
#             frame = ((frame - min_val) / (max_val - min_val) * 255).astype(np.uint8)
#             if frame.ndim == 2:
#                 frame = np.stack([frame]*3, axis=-1)
#             writer.append_data(frame)

#         writer.close()
#         logger.info(f"Video temporarily saved to {temp_path}")

#         with open(temp_path, 'rb') as f:
#             video_bytes = f.read()

#         # Use original filename for upload
#         upload_filename = f"{filename_without_ext}.mp4"
#         await upload_file_in_chunks(video_bytes, upload_filename, len(video_bytes))
#         logger.info(f"Uploaded video to: {upload_filename}")

#         # Clean up
#         os.remove(temp_path)

#         return upload_filename

#     except Exception as e:
#         logger.error(f"DICOM to video conversion failed: {e}")
#         return None
