import os
from app.modules.dicomViewer.dicomView.dicomSlices_view import load_dicom, show_2d_image, show_3d_series, show_multiframe
from app.modules.dicomViewer.dicomView.dicom3D_view import load_dicom, load_3d_dicom_series, load_multiframe_dicom, show_volume_visvis



# ---------- MAIN FUNCTION -------------
def preview_dicom(path):
       
    if os.path.splitext(path)[1].lower() == ".dcm":
        ds = load_dicom(path)
        if hasattr(ds, 'NumberOfFrames') and ds.NumberOfFrames > 1:
            show_multiframe(ds)
        else:
            show_2d_image(ds)
    elif os.path.isdir(path) == True:
        show_3d_series(path)
    else:
        print("Invalid path. Provide a DICOM file or folder of 3D DICOM slices.")

# ---------- USAGE EXAMPLES -------------
# preview_dicom("./images/dicom/CT.dcm")



# ---------- MAIN FUNCTION -------------
def preview_dicom(path):
    
    if os.path.splitext(path)[1].lower() == '.dcm':
        ds = load_dicom(path)
        if hasattr(ds, 'NumberOfFrames') and ds.NumberOfFrames > 1:
            multiframe_volume = load_multiframe_dicom(path)
            show_volume_visvis(multiframe_volume, title="Multiframe DICOM")

        else:
            print("Enter 3D DICOM")  
    elif os.path.isdir(path) == True:
        series_volume = load_3d_dicom_series(path)
        show_volume_visvis(series_volume, title="3D DICOM Series")
    else:
        print("Invalid path. Provide a DICOM file or folder of 3D DICOM slices.")

# ----------- USAGE EXAMPLES -----------
# preview_dicom("./images/dicom/Multiframe_anon.dcm")


