import cv2
import os, shutil
import tempfile
from app.utils.blob_helper import upload_file_to_blob


def video_to_jpegs(video_path:bytes , converted_img_path:str):
    print("Starting video_to_jpegs function")
    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as temp_video:
        temp_video.write(video_path)
        temp_video_path = temp_video.name
    print(f"Temporary video file created at: {temp_video_path}")



    cap = cv2.VideoCapture(temp_video_path)
    if not cap.isOpened():
        raise IOError(f"Cannot open video: {temp_video_path}")
    print("VideoCapture successfully opened the video")

    output_dir = os.path.join(os.path.dirname(converted_img_path), "temp_jpeg_slices")
    os.makedirs(output_dir, exist_ok=True)
    print(f"Output directory for JPEGs: {output_dir}")
    frame_idx = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            print("No more frames to read, exiting loop")
            break

        output_filepath = os.path.join(output_dir , f"frame_{frame_idx:04d}.jpeg")
        cv2.imwrite(output_filepath, frame)
        print(f"Saved frame {frame_idx} to {output_filepath}")
        frame_idx += 1

    cap.release() 
    print("Released VideoCapture")

    output_zip_path = os.path.splitext(converted_img_path)[0]
    print(f"Creating ZIP archive at: {output_zip_path}.zip")
    shutil.make_archive(output_zip_path, 'zip', output_dir)
    print(f"Uploading ZIP to blob: {output_zip_path}.zip")
    print(f"Final blob file path : {output_zip_path}.zip")

    zip_file_path = f"{output_zip_path}.zip"
    print(f"Uploading ZIP file: {zip_file_path}")

    with open(zip_file_path, 'rb') as f:
        zip_bytes = f.read()
    print(f"Read ZIP file into memory, size: {len(zip_bytes)} bytes")

    upload_file_to_blob(zip_bytes, zip_file_path, is_dicom=False)
            
            # Clean up temporary files
    shutil.rmtree(output_dir)

    os.remove(zip_file_path)
    os.remove(temp_video_path)

    print(f"Saved {frame_idx} frames to '{output_dir}'")
    return zip_bytes, zip_file_path


