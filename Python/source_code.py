import geopandas
import rasterio
from pyproj import Transformer
from shapely import Point, LineString
from shapely.geometry import shape
import math
import fiona
from scipy.integrate import tplquad
from math import log10

# Constants
NUMBER_OF_LAYERS = 5
ALTITUDES = [45.72, 53.34, 60.96, 68.58, 76.2]
NOISE_LEVELS = [80, 78, 76, 74, 72]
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

# Calculate the noise cost of each link --- Tested
min_noise = math.inf
max_noise = -math.inf

amabbs = geopandas.read_file("Datasets/Subzone AMABBs/SubzoneAMABBs3414.geojson")

for i, layer in enumerate(layers):
    Lh = NOISE_LEVELS[i]
    h = ALTITUDES[i]

    for edge in layer["edges"]:
        edge_noise = 0
        edge_length = LineString([all_points[edge[0]]["pointObj"], all_points[edge[1]]["pointObj"]]).length

        x0 = all_points[edge[0]]["pointObj"].x
        y0 = all_points[edge[0]]["pointObj"].y

        x1 = all_points[edge[1]]["pointObj"].x
        y1 = all_points[edge[1]]["pointObj"].y

        is_x_coordinates_different = True

        if (abs(x0 - x1) < ERROR_MARGIN):
            is_x_coordinates_different = False

        for j in range(0, len(amabbs)):
            x_min = amabbs.x_min[j]
            x_max = amabbs.x_max[j]
            y_min = amabbs.y_min[j]
            y_max = amabbs.y_max[j]
            area = amabbs.area[j]

            # Calculate the distance between edge and polygon --- Tested
            distance = 0

            if (is_x_coordinates_different):
                f = lambda y, x, u: math.sqrt( (x - u)**2 + ( y - y0 - ( (u - x0) * (y1 - y0) ) / (x1 - x0) )**2 )
                distance = (1 / (area * edge_length)) * tplquad(f, min(x0, x1), max(x0, x1), x_min, x_max, y_min, y_max)[0]
            else:
                f = lambda y, x, v: math.sqrt( (x - x0)**2 + (y - v)**2 )
                distance = (1 / (area * edge_length)) * tplquad(f, min(y0, y1), max(y0, y1), x_min, x_max, y_min, y_max)[0]

            # If distance is greater than threshold, continue to the next subzone
            if ( distance > 2000 + ERROR_MARGIN):
                continue

            noise = 0
            # Calculate the noise impact of the link on the subzone --- Tested
            if (is_x_coordinates_different):
                f = lambda y, x, u: Lh + 10 * log10( h**2 / ( h**2 + (x - u)**2 + ( y - y0 - ( (u - x0) * (y1 - y0) ) / (x1 - x0) )**2 ) )
                noise = (1 / (area * edge_length)) * tplquad(f, min(x0, x1), max(x0, x1), x_min, x_max, y_min, y_max)[0]
            else:
                f = lambda y, x, v: Lh + 10 * log10( h**2 / ( h**2 + (x - x0)**2 + (y - v)**2 ) )
                noise = (1 / (area * edge_length)) * tplquad(f, min(y0, y1), max(y0, y1), x_min, x_max, y_min, y_max)[0]

            edge_noise += noise

        edge.append(edge_noise)

        if (edge_noise < min_noise):
            min_noise = edge_noise

        if (edge_noise > max_noise):
            max_noise = edge_noise

        print("End edge")          

# Min-max normalization --- Tested
for layer in layers:
    for edge in layer["edges"]:
        edge[2] = (edge[2] - min_noise) / (max_noise - min_noise)

# Find vertical edges and their noise costs --- Not tested
for i in range(0, len(vports_file) + len(dsites_file)):
    min_position = -1
    # TODO



# Print the number of nodes and edges of each layer --- Tested
for layer in layers:
    node_counter = 0

    for elem in layer["nodes"]:
        if (elem == 1):
            node_counter += 1

    print("Nodes: ", node_counter, "   Edges: ", len(layer["edges"]))

# Write all the points in a file --- Tested
all_points_file = open("Outputs/all_points.txt", "w")

for i, point in enumerate(all_points):
    line = str(i) + " " + str(point["pointObj"].x) + \
        " " + str(point["pointObj"].y) + "\n"
    all_points_file.write(line)

all_points_file.close()

# Write the nodes and edges of layers in files --- Tested
for i, layer in enumerate(layers):
    nodes_file_path = "Outputs/layer_" + str(i) + "_nodes.txt"
    edges_file_path = "Outputs/layer_" + str(i) + "_edges.txt"

    nodes_file = open(nodes_file_path, "w")
    edges_file = open(edges_file_path, "w")

    for j, node in enumerate(layer["nodes"]):
        if (node == 0):
            continue

        line = str(j) + "\n"
        nodes_file.write(line)

    for j, edge in enumerate(layer["edges"]):
        line = str(edge[0]) + " " + str(edge[1]) + str(edge[2]) + "\n"
        edges_file.write(line)

    nodes_file.close()
    edges_file.close()

'''
# Calculate all edges' distance then Write in a file. Firstly read the edges from the file then calculate the distance between the points of the edges.(id_points, id_points) --- NOT TESTED
# x'ler ve y'ler farkının karesi toplamının karekökü alınarak uzaklık hesaplanır.
edges_file = open("../C/Datasets/layer_4_edges.txt", "w")
edges_file_path = "Outputs/layer_4_edges.txt"

with open(edges_file_path, "r") as file:
    a = 1475 # for the count of the id of edges. And Print it to the file for first row.
    for line in file:
        edge = line.split(" ")
        id_point1 = int(edge[0])
        id_point2 = int(edge[1])
        point1 = all_points[id_point1]["pointObj"]
        point2 = all_points[id_point2]["pointObj"]
        distance = math.sqrt(
            (point1.x - point2.x) ** 2 + (point1.y - point2.y) ** 2)
        line = f"{a} {id_point1} {id_point2} {distance:.2f}\n"
        edges_file.write(line)
        a += 1

edges_file.close()
'''







