# 
import geopandas as gpd
import matplotlib.pyplot as plt

# Load GeoJSON data into GeoDataFrames
gdf1 = gpd.read_file("Datasets/Subzones/MasterPlan2019SubzoneBoundaryNoSeaGEOJSON.geojson")

# Set the CRS to EPSG:4326 (WGS84) for all GeoDataFrames
gdf1 = gdf1.to_crs(epsg=4326)

# Plot each GeoDataFrame
fig, ax = plt.subplots(figsize=(10, 8))

# Plot the first GeoDataFrame
gdf1.plot(ax=ax, color='lightgray', edgecolor="black", linewidth=0.25)

# Set labels for axes with increased font size
ax.set_xlabel('Longitude', fontsize=28)
ax.set_ylabel('Latitude', fontsize=28)

# Increase size of tick labels
ax.tick_params(axis='both', which='major', labelsize=18)


# Show the plot
plt.show()