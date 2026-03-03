'''DICOM 3D view'''
'''Input: 3D and multiframe DICOM image'''
'''Note: Does not accept 2D DICOM image'''
import os
import numpy as np
import pydicom
# import visvis as vv
import pyvista as pv


def load_dicom(file_path):
    """Load a single DICOM file."""
    return pydicom.dcmread(file_path, force=True)


def load_multiframe_dicom(dicom_file):
    """Load a multiframe DICOM and return 3D volume."""
    ds = pydicom.dcmread(dicom_file)
    if hasattr(ds, 'NumberOfFrames') and ds.NumberOfFrames > 1:
        volume = ds.pixel_array
        return volume
    else:
        raise ValueError("Not a multiframe DICOM.")

def load_3d_dicom_series(folder_path):
    """Load a folder of 2D DICOM slices and return a 3D volume."""
    slices = []
    for fname in sorted(os.listdir(folder_path)):
        fpath = os.path.join(folder_path, fname)
        try:
            ds = pydicom.dcmread(fpath)
            if hasattr(ds, 'PixelData'):
                slices.append(ds)
        except Exception:
            continue

    if not slices:
        raise ValueError("No valid DICOM slices found.")

    slices.sort(key=lambda x: float(x.ImagePositionPatient[2]))  # sort by Z
    volume = np.stack([s.pixel_array for s in slices])
    return volume

def show_volume_visvis(volume, title="3D DICOM View"):
    """
    Display the 3D volume using PyVista.
    volume: numpy array (z, y, x)
    """
    # Create a PyVista UniformGrid
    grid = pv.UniformGrid()

    # Set grid dimensions
    grid.dimensions = volume.shape[::-1]  # (x, y, z) order

    # Add the data values
    grid.point_data["values"] = volume.flatten(order="F")

    # Plot the volume
    plotter = pv.Plotter()
    plotter.add_volume(grid, cmap="gray", opacity="sigmoid_6")
    plotter.add_axes()
    plotter.show(title=title)

    
# def show_volume_visvis(volume, title="3D DICOM View"):
#     ''' Display the volume '''
#     app = vv.use() 
#     vv.figure()
#     vv.volshow(volume, renderStyle='mip')  
#     vv.title(title)
#     vv.xlabel('X'), vv.ylabel('Y'), vv.zlabel('Z')
#     app.Run() 



