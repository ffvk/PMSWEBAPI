import pandas as pd
import json, os, io, zipfile, tempfile
from app.utils.blob_helper import upload_file_in_chunks
from app.utils.logger_config import logger

def replace_spaces_in_header(df):
    for col in df.select_dtypes(include='object').columns:
      df[col] = df[col].astype(str)

    # Replace spaces with underscores in column names
    df.columns = [col.strip().replace(" ", "_") for col in df.columns]
    return df 

def convert_to_dataframe(file_path):
    ext = os.path.splitext(file_path)[1].lower()

    if ext == '.csv':
        return replace_spaces_in_header(pd.read_csv(file_path, encoding='utf-8'))
        
    elif ext == '.tsv':
        return replace_spaces_in_header(pd.read_csv(file_path, sep='\t', encoding='utf-8'))
    elif ext == '.xlsx':
        return replace_spaces_in_header(pd.read_excel(file_path))
    elif ext == '.json':
        with open(file_path, 'r') as f:
            data = json.load(f)
        return replace_spaces_in_header(pd.json_normalize(data))
    else:
        raise ValueError(f"Unsupported file format: {ext}")

async def convert_files_to_hdf5(file_list, converted_file_path) -> dict:

    try:
        logger.info("Starting conversion to HDF5")

        with tempfile.NamedTemporaryFile(suffix=".h5", delete=False) as tmp_h5:
            temp_h5_path = tmp_h5.name  
    
        with pd.HDFStore(temp_h5_path, mode='w') as store:
            for file_path in file_list:
                try:
                    df = convert_to_dataframe(file_path)
                    key = os.path.splitext(os.path.basename(file_path))[0]
                    store.put(key, df, format='table')
                    logger.info(f"Converted {file_path} → key: '{key}'")
                except Exception as e:
                    logger.warning(f"Failed to convert {file_path}: {e}")


        zip_buffer = io.BytesIO()
        zip_filename = os.path.splitext(os.path.basename(converted_file_path))[0] + ".zip"
        final_blob_path = f"{os.path.dirname(converted_file_path)}/{zip_filename}"


        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            with open(temp_h5_path, 'rb') as h5_file:
                zip_file.writestr(os.path.basename(converted_file_path), h5_file.read())


        zip_buffer.seek(0)
        zip_bytes = zip_buffer.getvalue()

        os.remove(temp_h5_path)
        # Step 3: Upload to blob
        await upload_file_in_chunks(zip_bytes, final_blob_path, len(zip_bytes))
        logger.info(f"Successfully uploaded ZIP to blob: {final_blob_path}")

        return {
            "size": round(len(zip_bytes) / (1024 * 1024), 4),
            "converted_filename": zip_filename,
            "converted_type": "FILES_HDF5",
            "converted_blob_path": final_blob_path
        }

    except Exception as e:
        logger.error(f"HDF5 conversion failed: {str(e)}")
        return {"error": str(e)}