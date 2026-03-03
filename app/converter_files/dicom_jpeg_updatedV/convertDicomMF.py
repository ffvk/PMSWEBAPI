#convert Multiframe DICOM to JPEG

import os  
from PIL import Image  
import pydicom  
import numpy as np
import shutil  
from app.utils.logger_config import logger
      
def convertDcmDir4D(input_dir , output_dir):

    logger.info("Entered convertDcmDir4D()")
    logger.info(f"input_dir={input_dir}, output_dir={output_dir}")

    try:
        logger.debug(f"[DIR] Checking if output_dir exists: {os.path.exists(output_dir)}")
        if os.path.exists(output_dir):
            logger.debug(f"[DIR] Removing existing output_dir: {output_dir}")
            shutil.rmtree(output_dir)
        logger.debug(f"[DIR] Creating output_dir: {output_dir}")
        os.mkdir(output_dir)

        output_zip = os.path.join(output_dir, "dicom_multiframe_output")
        num_slices = 0

        # dcm_files = [os.path.join(input_dir , f) for f in os.listdir(input_dir ) if f.endswith('.dcm')]
        # if not dcm_files:
        #     raise ValueError("No DICOM files found in directory")
        input_dir = os.path.abspath(input_dir)
        logger.debug(f"[PATH] Normalized input_dir={repr(input_dir)}, "
                     f"isdir={os.path.isdir(input_dir)}, isfile={os.path.isfile(input_dir)}")


        if os.path.isdir(input_dir):
            try:
                logger.debug(f"[LISTDIR] Listing files in {input_dir}")
                dcm_files = [
                    os.path.join(input_dir, f)
                    for f in os.listdir(input_dir)
                    if f.lower().endswith(".dcm") and '\x00' not in f
                ]
                logger.debug(f"[LISTDIR] Found {len(dcm_files)} .dcm files")
            except Exception as e:
                logger.error(f"[ERROR] Failed os.listdir({input_dir}): {str(e)}", exc_info=True)
                raise ValueError(f"Failed to list directory {input_dir}: {e}")

        elif os.path.isfile(input_dir) and input_dir.lower().endswith(".dcm"):
            logger.debug(f"[FILE] Single DICOM file input: {input_dir}")
            dcm_files = [input_dir]

        else:
            logger.error(f"[ERROR] Invalid input path {input_dir}")
            raise ValueError(f"Invalid input: {input_dir} (must be a .dcm file or directory)")
        
        if not dcm_files:
            logger.error("[ERROR] No DICOM files found after filtering")
            raise ValueError("No DICOM files found")
        
        for dcm_file in dcm_files:
            logger.info(f"[PROCESS] Reading DICOM: {dcm_file}")
            ds = pydicom.dcmread(dcm_file)
            logger.debug(f"[DICOM] Loaded file, SOPInstanceUID={getattr(ds, 'SOPInstanceUID', 'N/A')}")

            arr = ds.pixel_array.astype(np.float32)
            logger.debug(f"[ARRAY] Shape={arr.shape}, dtype={arr.dtype}")
        
            # Step 1: Apply RescaleSlope/Intercept
            slope = getattr(ds, "RescaleSlope", 1)
            intercept = getattr(ds, "RescaleIntercept", 0)
            arr = arr * slope + intercept

            logger.debug(f"[RESCALE] slope={slope}, intercept={intercept}")

            # Step 2: Get WindowCenter/Width (if present)
            if hasattr(ds, "WindowCenter") and hasattr(ds, "WindowWidth"):
                center = ds.WindowCenter
                width = ds.WindowWidth

                if isinstance(center, pydicom.multival.MultiValue):
                    center = center[0]
                if isinstance(width, pydicom.multival.MultiValue):
                    width = width[0]

                lower = center - (width / 2)
                upper = center + (width / 2)
                logger.info(f"[4D] Windowing applied: center={center}, width={width}, lower={lower}, upper={upper}")
            else:
                # fallback: use min/max of entire dataset
                lower, upper = arr.min(), arr.max()
                logger.info(f"[4D] No windowing found. Using min/max: lower={lower}, upper={upper}")

        
            # Step 3: Handle single-frame vs multi-frame
            if arr.ndim == 2:  # Single-frame
                frames = [arr]
                logger.info("[4D] Detected single-frame DICOM")

            elif arr.ndim == 3:  # Multi-frame
                frames = [arr[i, :, :] for i in range(arr.shape[0])]
                logger.info(f"[4D] Detected multi-frame DICOM with {len(frames)} frames")

            else:
                logger.error(f"[ERROR] Unsupported pixel array shape: {arr.shape}")
                raise ValueError(f"Unsupported pixel array shape: {arr.shape}")

            # Step 4: Process each frame
            for i, frame in enumerate(frames):
                logger.debug(f"[FRAME {i}] Processing start")
                frame = np.clip(frame, lower, upper)
                frame = ((frame - lower) / (upper - lower)) * 255.0
                frame = frame.astype(np.uint8)

                img = Image.fromarray(frame)
                if img.mode != "RGB":
                    logger.debug(f"[FRAME {i}] Converting image mode {img.mode} → RGB")
                    img = img.convert("RGB")

                out_path = os.path.join(output_dir, f"frame_{i:03d}.jpg")
                logger.debug(f"[FRAME {i}] Saving JPEG → {out_path}")
                img.save(out_path, "JPEG")

                num_slices += 1
                logger.info(f"[FRAME {i}] Saved successfully")

        logger.debug(f"[ZIP] Creating archive at {output_zip}.zip")
        shutil.make_archive(output_zip, 'zip', output_dir)
        zip_path = output_zip + '.zip'

            # Read zip file as bytes
        with open(zip_path, 'rb') as f:
            zip_bytes = f.read()
        logger.debug(f"[ZIP] Read zip file {zip_path} ({len(zip_bytes)} bytes)")

        logger.info(f"[DONE] Conversion complete. Total slices={num_slices}, zip={zip_path}")
        return zip_bytes, zip_path, num_slices
    
    except Exception as e:
        logger.error(f"[FATAL] Conversion failed: {str(e)}", exc_info=True)
        raise Exception(f"Error in convertDcmMF: {str(e)}")
