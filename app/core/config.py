import os
from pydantic_settings import BaseSettings
from pathlib import Path

# Determine the environment (default is 'local')
ENV = os.getenv("ENVIRONMENT", "local")

# Get the absolute path of the .env file
BASE_DIR = Path(__file__).resolve().parent.parent.parent  # Points to the root directory
ENV_FILE = BASE_DIR / f".env.{ENV}"

class Settings(BaseSettings):
    app_name: str
    database_url: str
    jwt_secret_key: str
    jwt_algorithm: str
    jwt_access_token_expire_minutes: int
    email_host_user: str 
    email_host_password: str 
    domain_url: str
    email_smtp_server: str
    email_smtp_port: int
    GOOGLE_CLIENT_ID: str  # Add this line
    AZURE_STORAGE_CONNECTION_STRING: str
    AZURE_STORAGE_CONTAINER_NAME: str
    SUBSCRIPTION_EXPIRED_EMAIL_TEMPLATE: str
    SUBSCRIPTION_REMINDER_EMAIL_TEMPLATE: str
    SUBSCRIPTION_EMAIL_TEMPLATE: str
    WELCOME_EMAIL_TEMPLATE:str
    VERIFY_EMAIL_TEMPLATE:str
    PASSWORD_RESET_EMAIL_TEMPLATE:str
    LIMIT_FINISH_EMAIL_TEMPLATE:str
    MAX_FILE_SIZE:int
    EMAIL_LOGO_URL:str
    ACCOUNT_NAME:str
    AZURE_ACCOUNT_KEY:str
    class Config:
        env_file = str(ENV_FILE)       # Specify the path to your .env file
        extra = "allow"

# Create an instance of Settings to access environment variables
settings = Settings()
