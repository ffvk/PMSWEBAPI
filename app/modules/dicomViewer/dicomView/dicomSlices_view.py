"""2D view of stacked slices"""
"""Input: 2D, 3D multiframe DICOM image"""
import os
import numpy as np
import pydicom
import matplotlib.pyplot as plt
from matplotlib.widgets import Slider

def load_dicom(file_path):
    """Load a single DICOM file."""
    return pydicom.dcmread(file_path, force=True)

def show_2d_image(ds):
    """Display a single 2D DICOM image."""
    plt.imshow(ds.pixel_array, cmap='gray')
    plt.title("2D DICOM Image")
    plt.axis('off')
    plt.show()

def show_multiframe(ds):
    """Display multiframe DICOM using a slider."""
    frames = ds.pixel_array
    fig, ax = plt.subplots()
    plt.subplots_adjust(bottom=0.25)
    img = ax.imshow(frames[0], cmap='gray')
    ax.set_title("Multiframe DICOM")
    ax.axis('off')

    ax_slider = plt.axes([0.25, 0.1, 0.5, 0.03])
    slider = Slider(ax_slider, 'Frame', 0, frames.shape[0] - 1, valinit=0, valstep=1)

    def update(val):
        idx = int(slider.val)
        img.set_data(frames[idx])
        fig.canvas.draw_idle()

    slider.on_changed(update)
    plt.show()

def show_3d_series(folder_path):
    """Display slices from a 3D DICOM series using a slider."""
    slices = []
    for file in sorted(os.listdir(folder_path)):
        path = os.path.join(folder_path, file)
        try:
            ds = pydicom.dcmread(path)
            if hasattr(ds, 'PixelData'):
                slices.append(ds)
        except Exception:
            continue

    if not slices:
        print("No DICOM slices found.")
        return
    
    slices.sort(key=lambda x: float(x.ImagePositionPatient[2]))  # sort by Z-axis
    volume = np.stack([s.pixel_array for s in slices], axis=0)

    fig, ax = plt.subplots()
    plt.subplots_adjust(bottom=0.25)
    img = ax.imshow(volume[0], cmap='gray')
    ax.set_title("3D DICOM Series")
    ax.axis('off')

    ax_slider = plt.axes([0.25, 0.1, 0.5, 0.03])
    slider = Slider(ax_slider, 'Slice', 0, volume.shape[0] - 1, valinit=0, valstep=1)

    def update(val):
        idx = int(slider.val)
        img.set_data(volume[idx])
        fig.canvas.draw_idle()

    slider.on_changed(update)
    plt.show()

