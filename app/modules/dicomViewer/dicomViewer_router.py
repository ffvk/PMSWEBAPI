from fastapi import APIRouter, HTTPException, File, UploadFile
from app.utils.logger_config import logger
from fastapi.responses import JSONResponse
import tempfile
import shutil
import os
import uuid
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from app.modules.dicomViewer.dicomView.dicom3D_view import load_dicom, load_multiframe_dicom
import asyncio


router = APIRouter()

STATIC_PREVIEW_DIR = "static/previews"
os.makedirs(STATIC_PREVIEW_DIR, exist_ok=True) 



def save_volume_snapshot(volume: np.ndarray, filename: str) -> str:
    """Save the middle slice of a 3D volume as PNG and return path."""
    mid_slice = volume[volume.shape[0] // 2]
    plt.imshow(mid_slice, cmap="gray")
    plt.axis("off")
    preview_path = os.path.join(STATIC_PREVIEW_DIR, filename)
    plt.savefig(preview_path, bbox_inches="tight", pad_inches=0)
    plt.close()

    logger.info(f"Saved volume snapshot: {preview_path}")

    return preview_path


async def delete_file_after_delay(filename: str, delay: int = 180):
    """Wait 'delay' seconds then delete the file if it exists."""
    await asyncio.sleep(delay)
    file_path = os.path.join(STATIC_PREVIEW_DIR, filename)
    if os.path.exists(file_path):
        try:
            os.remove(file_path)
            print(f"Deleted {file_path}")
            logger.info(f"Deleted preview file: {file_path}")
        except Exception as e:
            print(f"Error deleting {file_path}: {e}")
            logger.error(f"Error deleting {file_path}: {e}")


@router.post("/preview-dicom/")
async def preview_dicom_api(file: UploadFile = File(...)):
    tmp_dir = tempfile.mkdtemp()
    logger.info(f"Received file upload: {file.filename}")

    try:
        file_path = os.path.join(tmp_dir, file.filename)

        # Save uploaded file
        with open(file_path, "wb") as f:
            shutil.copyfileobj(file.file, f)
        logger.info(f"Saved uploaded file to temporary directory: {file_path}")

        ext = os.path.splitext(file.filename)[1].lower()

        # Prepare preview filename & path
        preview_filename = f"{uuid.uuid4()}.png"
        static_preview_dir = os.path.join("static", "previews")
        os.makedirs(static_preview_dir, exist_ok=True)
        preview_path = os.path.join(static_preview_dir, preview_filename)

        if ext == ".dcm":
            ds = load_dicom(file_path)
            if hasattr(ds, "NumberOfFrames") and ds.NumberOfFrames > 1:
                # Multiframe (3D) DICOM
                volume = load_multiframe_dicom(file_path)
                save_volume_snapshot(volume, preview_filename)
                logger.info(f"Generated 3D preview for file: {file.filename}")

            else:
                # Single-frame (2D) DICOM
                pixel_array = ds.pixel_array
                plt.imshow(pixel_array, cmap="gray")
                plt.axis("off")
                plt.savefig(preview_path, bbox_inches="tight", pad_inches=0)
                plt.close()

                logger.info(f"Generated 2D preview for file: {file.filename}")

        # elif ext == ".zip":
        #     unzip_path = os.path.join(tmp_dir, "dicom_series")
        #     os.makedirs(unzip_path, exist_ok=True)
        #     with zipfile.ZipFile(file_path, "r") as zip_ref:
        #         zip_ref.extractall(unzip_path)
        #     volume = load_3d_dicom_series(unzip_path)
        #     save_volume_snapshot(volume, preview_filename)

        else:
            logger.warning(f"Unsupported file extension uploaded: {ext}")
            raise HTTPException(status_code=400, detail="File must be a .dcm or .zip")

        # Auto-delete preview after 3 minutes
        asyncio.create_task(delete_file_after_delay(preview_filename, 180))

        return JSONResponse(content={
            "message": "Preview generated successfully",
            "preview_url": f"/static/previews/{preview_filename}"
        })

    except Exception as e:
        logger.error(f"Error processing file {file.filename}: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        logger.info(f"Cleaned up temporary directory: {tmp_dir}")
