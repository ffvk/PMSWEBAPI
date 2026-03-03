import logging
from logging.handlers import RotatingFileHandler
import os
from datetime import datetime

# Base directory for logs
base_log_dir = "logs"

# Get current date
now = datetime.now()
date_str = now.strftime("%d-%m-%y")  
# date_str = now.strftime("%-d.%-m.%y")  # e.g., '7.6.25'

# Create directory for current date
log_dir = os.path.join(base_log_dir, date_str)
os.makedirs(log_dir, exist_ok=True)

# Define log file path
log_path = os.path.join(log_dir, "app.log")

# Configure logger
logger = logging.getLogger("pms_logger")
logger.setLevel(logging.INFO)

# Create file handler with rotation
file_handler = RotatingFileHandler(log_path, maxBytes=5*1024*1024, backupCount=3)
formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
file_handler.setFormatter(formatter)

# Add handler to logger if not already added
if not logger.hasHandlers():
    logger.addHandler(file_handler)