import geopandas as gpd
import matplotlib.pyplot as plt

# Read the GeoJSON files
file1 = "file1.geojson"
file2 = "file2.geojson"
file3 = "file3.geojson"

# Load GeoJSON data into GeoDataFrames
gdf1 = gpd.read_file("Datasets/Singapore Boundary/SingaporeBoundary.geojson")
gdf2 = gpd.read_file("Datasets/Protected Areas/ProtectedAreas.geojson")

# Set the CRS to EPSG:4326 (WGS84) for all GeoDataFrames
gdf1 = gdf1.to_crs(epsg=4326)
gdf2 = gdf2.to_crs(epsg=4326)

# Plot each GeoDataFrame
fig, ax = plt.subplots(figsize=(10, 8))

# Plot the first GeoDataFrame
gdf1.plot(ax=ax, color='lightgray')

# Plot the second GeoDataFrame
gdf2.plot(ax=ax, color='#f4e48d', label='Vertiports', edgecolor="black")


# Set labels for axes with increased font size
ax.set_xlabel('Longitude', fontsize=28)
ax.set_ylabel('Latitude', fontsize=28)

# Increase size of tick labels
ax.tick_params(axis='both', which='major', labelsize=18)


# Show the plot
plt.show()
