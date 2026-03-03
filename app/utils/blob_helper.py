from app.core.config import settings
from PIL import Image, UnidentifiedImageError
import io
import logging
from azure.storage.blob import BlobServiceClient
import asyncio
from fastapi import  HTTPException
import base64


# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


AZURE_STORAGE_CONNECTION_STRING = settings.AZURE_STORAGE_CONNECTION_STRING
AZURE_CONTAINER_NAME = settings.AZURE_STORAGE_CONTAINER_NAME

if not AZURE_STORAGE_CONNECTION_STRING:
    raise ValueError("AZURE_STORAGE_CONNECTION_STRING is not set in environment variables")

blob_service_client = BlobServiceClient.from_connection_string(AZURE_STORAGE_CONNECTION_STRING)
container_client = blob_service_client.get_container_client(AZURE_CONTAINER_NAME)


# Chunk size configuration
CHUNK_SIZE = 1 * 1024 * 1024  # 4 MB chunks
FILE_SIZE_THRESHOLD = 5 * 1024 * 1024  # 5 MB threshold for chunking




def download_blob_to_bytes(blob_path: str) -> bytes:
    blob_client = blob_service_client.get_blob_client(container=AZURE_CONTAINER_NAME, blob=blob_path)
    downloader = blob_client.download_blob()
    return downloader.readall()



def list_all_blobs():
    container_client = blob_service_client.get_container_client(settings.AZURE_STORAGE_CONTAINER_NAME)
    blobs = container_client.list_blobs()
    for blob in blobs:
        print(blob.name)



def download_file_from_blob(file_path: str) -> bytes:
    """
    Downloads file data from Azure Blob Storage.
    """
    try:
        blob_client = blob_service_client.get_blob_client(container=AZURE_CONTAINER_NAME, blob=file_path)
        download_stream = blob_client.download_blob()
        file_data = download_stream.readall()
        
        if not file_data:
            raise ValueError(f"Downloaded file {file_path} is empty")
        
        logger.info(f"Downloaded file {file_path}, size: {len(file_data)} bytes")
        logger.info(f"First 10 bytes: {file_data[:10]}")
        return file_data
    except Exception as e:
        logger.error(f"Failed to download file {file_path}: {str(e)}")
        raise Exception(f"Blob download failed: {str(e)}")

def upload_file_to_blob(file_data: bytes, blob_name: str, is_dicom: bool = False) -> str:
    """
    Uploads file data to Azure Blob Storage.
    """
    try:
        if not file_data:
            raise ValueError("File data is empty")

        blob_client = container_client.get_blob_client(blob_name)
        blob_client.upload_blob(file_data, overwrite=True)

        logger.info(f"Uploaded file to blob: {blob_name}, size: {len(file_data)} bytes")
        return blob_client.url
    except Exception as e:
        logger.error(f"Blob upload failed for {blob_name}: {str(e)}")
        raise Exception(f"Blob upload failed: {str(e)}")







async def upload_file_in_chunks(file_data: bytes, blob_path: str, file_size: int) -> None:
    """
    Upload a file to Azure Blob Storage in chunks.
    """
    blob_client = container_client.get_blob_client(blob_path)
    block_list = []
    
    try:
        block_id = 0
        for i in range(0, file_size, CHUNK_SIZE):
            chunk = file_data[i:i + CHUNK_SIZE]
            block_id_str = base64.b64encode(str(block_id).encode()).decode()
            await asyncio.to_thread(blob_client.stage_block, block_id_str, chunk ,)
            block_list.append(block_id_str)
            block_id += 1
        
        if block_list:
            await asyncio.to_thread(blob_client.commit_block_list, block_list)
        else:
            logger.warning(f"No data to upload for blob: {blob_path}")
            raise HTTPException(status_code=400, detail="No data to upload")
    
    except Exception as e:
        if block_list:
            try:
                await asyncio.to_thread(blob_client.delete_blob)
                logger.info(f"Cleaned up staged blocks for {blob_path}")
            except:
                logger.warning(f"Failed to clean up staged blocks for {blob_path}")
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")

