import geopandas as gpd
import matplotlib.pyplot as plt

# Read the GeoJSON files
file1 = "file1.geojson"
file2 = "file2.geojson"
file3 = "file3.geojson"

# Load GeoJSON data into GeoDataFrames
gdf1 = gpd.read_file("Datasets/Singapore Boundary/SingaporeBoundary.geojson")
gdf2 = gpd.read_file("Datasets/Vertiports/Vertiports.geojson")
gdf3 = gpd.read_file("Datasets/Delivery Sites/DeliverySites.geojson")

# Set the CRS to EPSG:4326 (WGS84) for all GeoDataFrames
gdf1 = gdf1.to_crs(epsg=4326)
gdf2 = gdf2.to_crs(epsg=4326)
gdf3 = gdf3.to_crs(epsg=4326)

# Plot each GeoDataFrame
fig, ax = plt.subplots(figsize=(10, 8))

# Plot the first GeoDataFrame
gdf1.plot(ax=ax, color='lightgray')

# Plot the second GeoDataFrame
gdf2.plot(ax=ax, color='red', label='Vertiports')

# Plot the third GeoDataFrame
gdf3.plot(ax=ax, color='blue', label='Delivery Sites')

# Set labels for axes with increased font size
ax.set_xlabel('Longitude', fontsize=28)
ax.set_ylabel('Latitude', fontsize=28)

# Increase size of tick labels
ax.tick_params(axis='both', which='major', labelsize=18)

# Add legend with increased font size
plt.legend(fontsize=18)

# Show the plot
plt.show()
