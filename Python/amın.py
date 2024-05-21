import geopandas
import rasterio
from pyproj import Transformer
from shapely import Point, LineString
from shapely.geometry import shape
import math
import fiona
from scipy.integrate import tplquad
from math import log10
from math import exp
import csv

# Constants
NUMBER_OF_LAYERS = 5
DIST_BETWEEN_LAYERS = 6.096
ALTITUDES = [60.96, 67.056, 73.152, 79.248, 85.344]
NOISE_LEVELS = [76, 74, 72, 70, 68]
ERROR_MARGIN = 1
MAX_LENGTH = 2000 * math.sqrt(2) + ERROR_MARGIN
STEP_SIZE = 3

# Variables
all_points = []

# Read the protected areas --- Tested
with fiona.open("Datasets/Protected Areas/ProtectedAreas.geojson", "r") as protected_areas_file:
    # Extract the geometries from each feature and create a list of Shapely geometries
    protected_areas = [shape(feature["geometry"])
                       for feature in protected_areas_file]

# Read vertiports from file --- Tested
vports_file = geopandas.read_file("Datasets/Vertiports/Vertiports.geojson")

for i in range(vports_file.geometry.size):
    all_points.append({
        "pointObj": Point(vports_file.geometry.x[i], vports_file.geometry.y[i])
    })

# Read delivery sites from file --- Tested
dsites_file = geopandas.read_file(
    "Datasets/Delivery Sites/DeliverySites.geojson")

for i in range(dsites_file.geometry.size):
    all_points.append({
        "pointObj": Point(dsites_file.geometry.x[i], dsites_file.geometry.y[i])
    })

# Read the grid points from file --- Tested
grid_file = geopandas.read_file("Datasets/Grid/Grid.geojson")
grid_coordinates = grid_file.geometry.get_coordinates()

for i in range(grid_file.geometry.size):
    all_points.append({
        "pointObj": Point(grid_coordinates.x[i], grid_coordinates.y[i])
    })

number_of_all_points = len(all_points)

# Create a transformer to convert points from EPSG:3414 to EPSG:4326, and open the ALOS dataset --- Tested
transformer = Transformer.from_crs("EPSG:3414", "EPSG:4326")
dataset = rasterio.open("Datasets/ALOS/output_AW3D30.tif")
band1 = dataset.read(1)

# Create the layers --- Tested
layers = [{
    "nodes": [0 for i in range(number_of_all_points)],
    "potential_nodes": [0 for i in range(number_of_all_points)],
    "edges": [],
    "altitude": ALTITUDES[i]
} for i in range(NUMBER_OF_LAYERS)]

# Select the potential nodes for each layer --- Tested
for i, point in enumerate(all_points):
    y, x = transformer.transform(point["pointObj"].y, point["pointObj"].x)
    row, col = dataset.index(x, y)
    altitude = band1[row][col]

    for layer in layers:
        if (altitude < layer["altitude"]):
            layer["potential_nodes"][i] = 1

# Find the edges for each layer --- Tested
for i in range(number_of_all_points - 1):
    first_node_min_layer = -1

    for k, layer in enumerate(layers):
        if (layer["potential_nodes"][i] == 1):
            first_node_min_layer = k
            break

    if (first_node_min_layer == -1):
        continue

    for j in range(i + 1, number_of_all_points):
        second_node_min_layer = -1

        for k, layer in enumerate(layers):
            if (layer["potential_nodes"][j] == 1):
                second_node_min_layer = k
                break

        if (second_node_min_layer == -1):
            continue

        line = LineString([all_points[i]["pointObj"],
                          all_points[j]["pointObj"]])
        line_length = line.length

        if (line_length > MAX_LENGTH):
            continue

        # Check if the line intersects with any of the protected areas
        is_intersects = False

        for protected_area in protected_areas:
            if line.intersects(protected_area):
                is_intersects = True
                break

        if (is_intersects):
            continue

        max_layer = max(first_node_min_layer, second_node_min_layer)

        for k in range(max_layer, NUMBER_OF_LAYERS):
            is_successful = True
            is_end = False
            step = 0

            while (not is_end):
                interpolation_length = step * STEP_SIZE

                if (interpolation_length > line_length):
                    interpolation_length = line_length
                    is_end = True

                point_on_line = line.interpolate(interpolation_length)

                y, x = transformer.transform(point_on_line.y, point_on_line.x)
                row, col = dataset.index(x, y)

                altitude = 0
                row_index = row - 1
                col_index = col - 1

                for l in range(row_index, row_index + 3):
                    for m in range(col_index, col_index + 3):
                        if (altitude < band1[l][m]):
                            altitude = band1[l][m]

                if (not (altitude < layers[k]["altitude"])):
                    is_successful = False
                    break

                step += 1

            if (is_successful):
                for l in range(k, NUMBER_OF_LAYERS):
                    layers[l]["edges"].append([i, j])  # Add edge in one direction
                    layers[l]["edges"].append([j, i])  # Add edge in the reverse direction
                    layers[l]["nodes"][i] = 1
                    layers[l]["nodes"][j] = 1
                break

# Find upward and downward edges --- Tested
upward_edges = []
downward_edges = []
vertical_edge_counter = 0

for i in range(0, len(vports_file) + len(dsites_file)):
    min_position = -1
    
    for j, layer in enumerate(layers):
        if (layer["nodes"][i] == 0):
            continue

        min_position = j
        break

    if (min_position == -1):
        continue

    for j in reversed(range(min_position + 1, NUMBER_OF_LAYERS)):
        vertical_edge_counter += 1
        upward_edges.append([vertical_edge_counter, i, i, j - 1, j])

    for j in reversed(range(min_position + 1, NUMBER_OF_LAYERS)):
        downward_edges.append([0, i, i, j, j - 1])

for i, item in enumerate(downward_edges):
    item[0] = vertical_edge_counter + i + 1


# Print the number of nodes and edges of each layer --- Tested
for layer in layers:
    node_counter = 0

    for elem in layer["nodes"]:
        if (elem == 1):
            node_counter += 1

    print("Nodes: ", node_counter, "   Edges: ", len(layer["edges"]))





edges_file = open("layer_4_edges_temp.txt", "w")
edges_file_path = "Outputs5/layer_4_edges.txt"

edge_id = 1375 # Başlangıç değeri 1 olan ID'yi başlat

with open(edges_file_path, "r") as file:
    for line in file:
        edge = line.split(" ")
        id_point1 = int(edge[0])
        id_point2 = int(edge[1])
        x = float(edge[2])
        y = float(edge[3])
        point1 = all_points[id_point1]["pointObj"]
        point2 = all_points[id_point2]["pointObj"]
        distance = math.sqrt((point1.x - point2.x) ** 2 + (point1.y - point2.y) ** 2)
        line = f"{edge_id} {id_point1} {id_point2} {x} {y} {distance}\n"
        edges_file.write(line)
        edge_id += 1  # ID'yi her döngüde bir arttır

edges_file.close()
