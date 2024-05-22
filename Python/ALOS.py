import rasterio
from rasterio.plot import show, plotting_extent
import matplotlib.pyplot as plt
import numpy as np

# Open the raster file
with rasterio.open("Datasets/ALOS/output_AW3D30.tif") as src:
    # Read the first band (assuming single-band raster)
    data = src.read(1)
    # Get the extent of the raster
    extent = plotting_extent(src)

# Create a plot with matplotlib
fig, ax = plt.subplots(figsize=(10, 10))

# Plot the raster data with the 'jet' colormap and set the color scale to start from 0
cax = ax.imshow(data, cmap='jet', extent=extent)

# Add labels to the axes with larger font sizes
ax.set_xlabel('Longitude', fontsize=28)
ax.set_ylabel('Latitude', fontsize=28)

# Make the axes tick labels bigger
ax.tick_params(axis='both', which='major', labelsize=20)

# Add a colorbar to show the altitude legend
cbar = fig.colorbar(cax, ax=ax, shrink=0.5, aspect=10)
cbar.set_label('Altitude (m)', fontsize=20)
cbar.ax.tick_params(labelsize=16)

# Show the plot with the added labels, title, and larger tick labels
plt.show()
