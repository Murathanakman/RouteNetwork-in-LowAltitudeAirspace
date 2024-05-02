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

# Constants
NUMBER_OF_LAYERS = 5
DIST_BETWEEN_LAYERS = 7.62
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

# Calculate the efficiency and noise cost of each horizontal edges --- Tested
min_efficiency_cost = math.inf 
max_efficiency_cost = -math.inf

# min_noise = math.inf
# max_noise = -math.inf
# amabbs = geopandas.read_file("Datasets/Subzone AMABBs/SubzoneAMABBs3414.geojson")

for i, layer in enumerate(layers):
    # Lh = NOISE_LEVELS[i]
    # h = ALTITUDES[i]

    for j in range(0, len(layer["edges"]), 2):
        edge = layer["edges"][j]
        next_edge = layer["edges"][j + 1]

        # Efficiency cost
        efficiency_cost = 0.005 * (LineString([all_points[edge[0]]["pointObj"], all_points[edge[1]]["pointObj"]]).length)
        edge.append(efficiency_cost)
        next_edge.append(efficiency_cost)

        if (efficiency_cost < min_efficiency_cost):
            min_efficiency_cost = efficiency_cost
        
        if (efficiency_cost > max_efficiency_cost):
            max_efficiency_cost = efficiency_cost

        # # Noise cost
        # edge_noise = 0
        # x0 = all_points[edge[0]]["pointObj"].x
        # y0 = all_points[edge[0]]["pointObj"].y
        # x1 = all_points[edge[1]]["pointObj"].x
        # y1 = all_points[edge[1]]["pointObj"].y
        # is_x_coordinates_different = True

        # if (abs(x0 - x1) < ERROR_MARGIN):
        #     is_x_coordinates_different = False

        # for k in range(0, len(amabbs)):
        #     x_min = amabbs.x_min[k]
        #     x_max = amabbs.x_max[k]
        #     y_min = amabbs.y_min[k]
        #     y_max = amabbs.y_max[k]
        #     area = amabbs.area[k]

        #     # Calculate the distance between edge and polygon --- Tested
        #     distance = 0

        #     if (is_x_coordinates_different):
        #         f = lambda y, x, u: math.sqrt( (x - u)**2 + ( y - y0 - ( (u - x0) * (y1 - y0) ) / (x1 - x0) )**2 )
        #         distance = (1 / (area * edge_length)) * tplquad(f, min(x0, x1), max(x0, x1), x_min, x_max, y_min, y_max)[0]
        #     else:
        #         f = lambda y, x, v: math.sqrt( (x - x0)**2 + (y - v)**2 )
        #         distance = (1 / (area * edge_length)) * tplquad(f, min(y0, y1), max(y0, y1), x_min, x_max, y_min, y_max)[0]

        #     # If distance is greater than threshold, continue to the next subzone
        #     if ( distance > 2000 + ERROR_MARGIN):
        #         continue

        #     noise = 0
        #     # Calculate the noise impact of the link on the subzone --- Tested
        #     if (is_x_coordinates_different):
        #         f = lambda y, x, u: Lh + 10 * log10( h**2 / ( h**2 + (x - u)**2 + ( y - y0 - ( (u - x0) * (y1 - y0) ) / (x1 - x0) )**2 ) )
        #         noise = (1 / (area * edge_length)) * tplquad(f, min(x0, x1), max(x0, x1), x_min, x_max, y_min, y_max)[0]
        #     else:
        #         f = lambda y, x, v: Lh + 10 * log10( h**2 / ( h**2 + (x - x0)**2 + (y - v)**2 ) )
        #         noise = (1 / (area * edge_length)) * tplquad(f, min(y0, y1), max(y0, y1), x_min, x_max, y_min, y_max)[0]

        #     edge_noise += noise

        # edge.append(edge_noise)

        # if (edge_noise < min_noise):
        #     min_noise = edge_noise

        # if (edge_noise > max_noise):
        #     max_noise = edge_noise   
    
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

# Find the efficiency and noise cost of vertical edges --- Not tested
upward_edge_eff_cost = DIST_BETWEEN_LAYERS
downward_edge_eff_cost = 0.5 * DIST_BETWEEN_LAYERS

if (upward_edge_eff_cost < min_efficiency_cost):
    min_efficiency_cost = upward_edge_eff_cost

if (upward_edge_eff_cost > max_efficiency_cost):
    max_efficiency_cost = upward_edge_eff_cost

if (downward_edge_eff_cost < min_efficiency_cost):
    min_efficiency_cost = downward_edge_eff_cost

if (downward_edge_eff_cost > max_efficiency_cost):
    max_efficiency_cost = downward_edge_eff_cost

for i, edge in enumerate(upward_edges):
    # Efficiency cost
    edge.append(upward_edge_eff_cost)
    downward_edges[i].append(downward_edge_eff_cost)

    # # Noise cost
    # edge_noise = 0
    # x0 = all_points[edge[0]]["pointObj"].x
    # y0 = all_points[edge[0]]["pointObj"].y
    # x1 = all_points[edge[1]]["pointObj"].x
    # y1 = all_points[edge[1]]["pointObj"].y
    # is_x_coordinates_different = True

    # if (abs(x0 - x1) < ERROR_MARGIN):
    #     is_x_coordinates_different = False

    # for k in range(0, len(amabbs)):
    #     x_min = amabbs.x_min[k]
    #     x_max = amabbs.x_max[k]
    #     y_min = amabbs.y_min[k]
    #     y_max = amabbs.y_max[k]
    #     area = amabbs.area[k]

    #     # Calculate the distance between edge and polygon --- Tested
    #     distance = 0

    #     if (is_x_coordinates_different):
    #         f = lambda y, x, u: math.sqrt( (x - u)**2 + ( y - y0 - ( (u - x0) * (y1 - y0) ) / (x1 - x0) )**2 )
    #         distance = (1 / (area * edge_length)) * tplquad(f, min(x0, x1), max(x0, x1), x_min, x_max, y_min, y_max)[0]
    #     else:
    #         f = lambda y, x, v: math.sqrt( (x - x0)**2 + (y - v)**2 )
    #         distance = (1 / (area * edge_length)) * tplquad(f, min(y0, y1), max(y0, y1), x_min, x_max, y_min, y_max)[0]

    #     # If distance is greater than threshold, continue to the next subzone
    #     if ( distance > 2000 + ERROR_MARGIN):
    #         continue

    #     noise = 0
    #     # Calculate the noise impact of the link on the subzone --- Tested
    #     if (is_x_coordinates_different):
    #         f = lambda y, x, u: Lh + 10 * log10( h**2 / ( h**2 + (x - u)**2 + ( y - y0 - ( (u - x0) * (y1 - y0) ) / (x1 - x0) )**2 ) )
    #         noise = (1 / (area * edge_length)) * tplquad(f, min(x0, x1), max(x0, x1), x_min, x_max, y_min, y_max)[0]
    #     else:
    #         f = lambda y, x, v: Lh + 10 * log10( h**2 / ( h**2 + (x - x0)**2 + (y - v)**2 ) )
    #         noise = (1 / (area * edge_length)) * tplquad(f, min(y0, y1), max(y0, y1), x_min, x_max, y_min, y_max)[0]

    #     edge_noise += noise

    # edge.append(edge_noise)

    # if (edge_noise < min_noise):
    #     min_noise = edge_noise

    # if (edge_noise > max_noise):
    #     max_noise = edge_noise   

# Min-max normalization of horizontal edges --- Tested
for layer in layers:
    for j in range(0, len(layer["edges"]), 2):
        edge = layer["edges"][j]
        next_edge = layer["edges"][j + 1]

        # Efficiency cost normalization
        normalized_length = (edge[2] - min_efficiency_cost) / (max_efficiency_cost - min_efficiency_cost)
        normalized_length = round(normalized_length, 5)
        edge[2] = normalized_length
        next_edge[2] = normalized_length

        # # Noise cost normalization
        # normalized_noise = (edge[3] - min_noise) / (max_noise - min_noise)
        # normalized_noise = round(normalized_noise, 5)
        # edge[3] = normalized_noise
        # next_edge[3] = normalized_noise

# Min-max normalization of vertical edges
for edges in [upward_edges, downward_edges]:
    for edge in edges:
        # Efficiency cost normalization
        normalized_length = (edge[5] - min_efficiency_cost) / (max_efficiency_cost - min_efficiency_cost)
        normalized_length = round(normalized_length, 5)
        edge[5] = normalized_length

        # # Noise cost normalization
        # normalized_noise = (edge[6] - min_noise) / (max_noise - min_noise)
        # normalized_noise = round(normalized_noise, 5)
        # edge[6] = normalized_noise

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
        line = str(edge[0]) + " " + str(edge[1]) + " " + str(edge[2])+ " " + str(1) + "\n"
        edges_file.write(line)

    nodes_file.close()
    edges_file.close()

# Print vertical edges in files --- Tested
upward_edges_file = open("Outputs/Upward_edges.txt", "w")
downward_edges_file = open("Outputs/Downward_edges.txt", "w")

for edge in upward_edges:
    line = str(edge[0]) + " " + str(edge[1]) + " " + str(edge[2]) + " " + str(edge[3]) + " " + str(edge[4]) + " " + str(edge[5]) + " " + str(1) + "\n"
    upward_edges_file.write(line)

for edge in downward_edges:
    line = str(edge[0]) + " " + str(edge[1]) + " " + str(edge[2]) + " " + str(edge[3]) + " " + str(edge[4]) + " " + str(edge[5]) + " " + str(1) + "\n"
    downward_edges_file.write(line)

upward_edges_file.close()
downward_edges_file.close() 