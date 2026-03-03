import os
import requests
from fastapi import FastAPI, Request, Depends, Body, Query
from fastapi.openapi.utils import get_openapi
from fastapi.security import OAuth2PasswordBearer
from app.api.routes import routes
from app.core.config import settings
from app.utils.logger_config import logger
import time
from app.db.session import get_db
from sqlalchemy.orm import Session
from app.modules.imageFiles.imageFile_model import ImageFileModel, StatusType
from azure.storage.blob import generate_blob_sas, BlobSasPermissions
from datetime import datetime, timedelta
import uuid
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
from fastapi.staticfiles import StaticFiles
from app.modules.userUsaseList.userUsaseList_model import UserUsaseListModel
from app.modules.user.user_model import UserModel
import os
from app.core.config import settings
from fastapi import Body
# from app.utils.auth import get_current_user


# # Define the OAuth2 scheme for JWT
account_name = settings.ACCOUNT_NAME
account_key = settings.AZURE_ACCOUNT_KEY
container_name = settings.AZURE_STORAGE_CONTAINER_NAME


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")

class CustomProxyHeaderMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.headers.get("x-forwarded-proto") == "https":
            request.scope["scheme"] = "https"
        return await call_next(request)

app = FastAPI(title="PMS FAST API")
app.add_middleware(CustomProxyHeaderMiddleware)
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.on_event("startup")
async def on_startup():
    db = next(get_db())

SENSITIVE_KEYS = {"password", "token", "access_token", "refresh_token", "email"}

def redact_sensitive_data(data: str) -> str:
    try:
        parsed = dict(x.split("=") for x in data.split("&") if "=" in x)
        for key in parsed:
            if key.lower() in SENSITIVE_KEYS:
                parsed[key] = "****"
        return "&".join(f"{k}={v}" for k, v in parsed.items())
    except Exception:
        return "[REDACTED]"

@app.middleware("http")
async def log_requests(request: Request, call_next):
    request_time = time.time()

    body = await request.body()
    body_str = ""
    try:
        body_str = body.decode("utf-8")
        redacted_body = redact_sensitive_data(body_str)
    except:
        redacted_body = "[UNREADABLE]"

    logger.info(f"Request: {request.method} {request.url.path}")
    logger.debug(f"Sanitized Body: {redacted_body}")

    try:
        response: Response = await call_next(request)
    except Exception as e:
        logger.exception(f"Error while handling request: {e}")
        raise e

    duration = (time.time() - request_time) * 1000
    logger.info(f"Response: {response.status_code} | Duration: {duration:.2f}ms")

    return response

# Include routers
app.include_router(routes)

# --- Trigger Conversion Endpoint ---

# --- Endpoint to get file status by file_id or blob_name ---
@app.get("/api/file-status")
async def get_file_status(file_id: int = None, blob_name: str = None, db: Session = Depends(get_db)):
    """
    Get the status of a file by file_id or blob_name.
    """
    if file_id is not None:
        file_record = db.query(ImageFileModel).filter(ImageFileModel.file_id == file_id).first()
    elif blob_name is not None:
        file_record = db.query(ImageFileModel).filter(ImageFileModel.original_file_path == blob_name).first()
    else:
        return {"error": "file_id or blob_name required"}
    if not file_record:
        return {"error": "File record not found"}
    return {
        "file_id": file_record.file_id,
        "blob_name": file_record.original_file_path,
        "status": str(file_record.file_status),
        "is_converted": file_record.is_converted,
        "updated_at": file_record.updated_at,
        "convert_type": str(file_record.convert_type) if file_record.convert_type else None
    }

# --- Large File Upload: SAS URL Generation Endpoint ---


# --- Large File Upload: SAS URL Generation Endpoint (with conversion_type) ---
@app.get("/generate-upload-url")
async def generate_upload_url(
    filename: str = Query(...),
    user_id: str = Query(...),
    conversion_type: str = Query(...),
    file_size: float = Query(None),
    file_type: str = Query(None),
    db: Session = Depends(get_db)
):

    try:
        # ext = filename.split(".")[-1]
        # blob_name = f"{user_id}/{conversion_type}/{uuid.uuid4()}.{ext}"
        # filename_without_ext = ".".join(filename.split(".")[:-1])
        if filename.lower().endswith('.nii.gz'):
            # Handle .nii.gz files specially
            ext = 'nii.gz'
            filename_without_ext = filename[:-7]  # Remove .nii.gz
        elif filename.lower().endswith('.tar.gz'):
            # Handle other double extensions if needed
            ext = 'tar.gz'
            filename_without_ext = filename[:-7]  # Remove .tar.gz
        else:
            # Regular single extension files
            ext = filename.split(".")[-1]
            filename_without_ext = ".".join(filename.split(".")[:-1])

        original_filename = filename_without_ext.replace(" ", "_").replace("/", "_")
        timestamp = datetime.utcnow().strftime("%Y-%m-%d_%H%M%S")

        env_prefix_map = {
            "preprodcontainer": "preprod",
            "prodcontainer": "prod",
            "development": "dev"
        }

        env_prefix = env_prefix_map.get(container_name, "preprod")

        # blob_name = f"{env_prefix}/{user_id}/{conversion_type}/original-files/{uuid.uuid4()}.{ext}"
        blob_name = f"{env_prefix}/{user_id}/{conversion_type}/original-files/{original_filename}_{timestamp}.{ext}"


       
        
        if not account_name or not account_key or not container_name:
            logger.error(f"Missing Azure Storage config: account_name={account_name}, account_key={'set' if account_key else 'unset'}, container_name={container_name}")
            return {"error": "Azure Storage configuration missing on server."}

        

        sas_token = generate_blob_sas(
            account_name=account_name,
            container_name=container_name,
            blob_name=blob_name,
            account_key=account_key,
            permission=BlobSasPermissions(write=True, create=True),
            expiry=datetime.utcnow() + timedelta(hours=1)
        )
        upload_url = f"https://{account_name}.blob.core.windows.net/{container_name}/{blob_name}?{sas_token}"

        timestamp = datetime.utcnow().strftime("%Y-%m-%d %H%M%S")
        converted_file_name = f"{filename_without_ext}_{timestamp}_Converted" 
        # Insert DB record with status 'PENDING' and conversion_type
        new_file = ImageFileModel(
            user_id=user_id,
            original_file_name=filename,
            original_file_size=file_size,       
            original_file_type=file_type,
            original_file_path=blob_name,
            converted_file_name=converted_file_name,
            file_status=StatusType.PENDING,
            is_converted=False,
            is_recent=True,
            is_active=True,
            is_deleted=False,
            created_by=user_id,
            updated_by=user_id,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
            convert_type=conversion_type
        )
        db.add(new_file)
        db.commit()
        db.refresh(new_file)

        return {"upload_url": upload_url, "blob_name": blob_name, "file_id": new_file.file_id, "converted_file_name": converted_file_name, "file_size": file_size, "conversion_type": conversion_type,}
    except Exception as e:
        logger.exception(f"Error in /generate-upload-url: {e}")
        return {"error": f"Internal server error: {str(e)}"}


# --- Endpoint to get conversion type by blob_name ---
@app.get("/api/get-conversion-type")
async def get_conversion_type(blob_name: str, db: Session = Depends(get_db)):
    file_record = db.query(ImageFileModel).filter(ImageFileModel.original_file_path == blob_name).first()
    if not file_record:
        return {"error": "File record not found for blob_name"}
    return {"conversion_type": str(file_record.convert_type) if file_record.convert_type else None}


# --- Large File Upload: Status Update Endpoint ---
@app.post("/api/update-status")
async def update_status(payload: dict = Body(...), db: Session = Depends(get_db)):
    blob_name = payload.get("blob_name")
    status = payload.get("status", "COMPLETED")

    logger.info(f"status {status}")

    converted_file_size = payload.get("converted_file_size")
    logger.info(f"converted file size = {converted_file_size}")
    converted_file_path = payload.get("converted_file_path")
    logger.info(f"converted file path = {converted_file_path}")

    error_message = payload.get("error_message")
    if error_message:
        logger.error(f"Conversion error: {error_message}")

    user_id = int(converted_file_path.split("/")[1])

    file_record = db.query(ImageFileModel).filter(ImageFileModel.original_file_path == blob_name).first()

    if not file_record:
        return {"error": "File record not found for blob_name"}
    
    user = db.query(UserModel).filter(UserModel.user_id == user_id).first()

    if not user:
        return{"error":"User not found"}

    logger.info(f"file data {file_record}")


    file_record.file_status = StatusType[status] if status in StatusType.__members__ else StatusType.COMPLETED

    logger.info(f"file sataus {file_record.file_status}")

    file_record.updated_at = datetime.utcnow()
    if status == "COMPLETED":
        file_record.is_converted = True
        file_record.is_recent = False
        
        if converted_file_size:
            file_record.converted_file_size = converted_file_size
        if converted_file_path:
            file_record.converted_file_path = converted_file_path

    else:
        # For failed files, store reason if provided
        if error_message:
            file_record.conversion_failed_reason = error_message

    new_userUsase = UserUsaseListModel(
            user_id=user_id,
            file_id=file_record.file_id,
            subscription_plan_id=user.subscription_plan_id,       
            is_plan_renew=True,
            created_by=user_id,
            is_active=True,
        )
    
    db.add(new_userUsase)
    db.commit()
    db.refresh(file_record)
    return {"message": f"DB updated for {blob_name}: {status}"}


@app.get("/api/get-file-status/{file_id}")
async def get_conversion_type(file_id: int, db: Session = Depends(get_db)):
    file_record = db.query(ImageFileModel).filter(ImageFileModel.file_id == file_id).first()
    if not file_record:
        return {"error": "File status not found for {file_id}"}
    return {"file_id":file_id,
            "file_status": str(file_record.file_status) if file_record.file_status else None,
            "converted_file_path": file_record.converted_file_path,
            }


@app.get("/generate-download-url")
async def generate_download_url(
    file_path: str = Query(..., description="Blob path inside converted-files container"),
):
    try:
        
       

        if not account_name or not account_key or not container_name:
            logger.error(
                f"Missing Azure Storage config: "
                f"account_name={account_name}, account_key={'set' if account_key else 'unset'}, container_name={container_name}"
            )
            return {"error": "Azure Storage configuration missing on server."}

        user_id = int(file_path.split("/")[1])

        # ✅ Generate SAS token for read-only access (valid for 1 hour)
        sas_token = generate_blob_sas(
            account_name=account_name,
            container_name=container_name,
            blob_name=file_path,
            account_key=account_key,
            permission=BlobSasPermissions(read=True),
            expiry=datetime.utcnow() + timedelta(hours=1)
        )

        download_url = f"https://{account_name}.blob.core.windows.net/{container_name}/{file_path}?{sas_token}"

        logger.info(f"✅ Generated SAS download URL for user={user_id}, file_path={file_path}")

        return {
            "download_url": download_url,
            "file_path": file_path,
            "expiry": (datetime.utcnow() + timedelta(hours=1)).isoformat(),
        }

    except Exception as e:
        logger.exception(f"Error in /generate-download-url: {e}")
        return {"error": f"Internal server error: {str(e)}"}
    
# Add a root endpoint
@app.get("/")
def read_root():
    logger.info("Root endpoint hit")
    return settings.app_name

# CORS Middleware configuration
origins = [
    "http://localhost:5173",  # Your frontend URL
    "http://localhost:5174",  # Your frontend URL
    "http://127.0.0.1:5173", # Alternative frontend URL
    
    "http://209.105.242.30:7778", # live frontend URL
    # "https://demo.avirise.in",
    "http://localhost:3000",
    "http://209.105.242.30:1234"

]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Customize the OpenAPI schema to include JWT authorization
def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema

    openapi_schema = get_openapi(
        title="PMS FAST API",
        version="1.0.0",
        description="API documentation for PMS Application",
        routes=app.routes,
    )

    # Add security schemes (JWT)
    openapi_schema["components"]["securitySchemes"] = {
        "BearerAuth": {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
        }
    }

    # Apply security to all routes
    for path in openapi_schema["paths"].values():
        for operation in path.values():
            operation["security"] = [{"BearerAuth": []}]
    
    # Ensure the email field isn't clickable if empty in UpdateUserSchema schema
    try:
        user_update_schema = openapi_schema["components"]["schemas"]["UpdateUserSchema"]["properties"]
        if "email" in user_update_schema:
            user_update_schema["email"]["default"] = None
            user_update_schema["email"].pop("nullable", None)
    except KeyError:
        pass  # Handle case if "UpdateUserSchema" schema is not found
    
    app.openapi_schema = openapi_schema
    return app.openapi_schema


# Assign the custom OpenAPI schema
app.openapi = custom_openapi