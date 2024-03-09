import math
import geopandas
import numpy
import rasterio

# Reading the vertiports, delivery sites and points
vd_file = geopandas.read_file("Datasets/VD/VertiportsDeliverySites.geojson")
vd = [] # Array of vertiports and delivery sites

for i in range(0, vd_file.geometry.size):
    vd.append([vd_file.geometry.x[i], vd_file.geometry.y[i], vd_file.isPort[i], i])

gp_file = geopandas.read_file("Datasets/Grid/Grid.geojson")

row_count = gp_file.row_index.max() + 1
col_count = gp_file.col_index.max() + 1
gp = [ [ [] for i in range(col_count) ] for j in range(row_count) ] # 2D array of grid points

for i in range(0, gp_file.geometry.size):
    gp[gp_file.row_index[i]][gp_file.col_index[i]] = [gp_file.geometry.x[i], gp_file.geometry.y[i], "false"]

# --------

# Eliminating points based on their altitudes
gp_150ft = [ [ [] for i in range(col_count) ] for j in range(row_count) ]
gp_175ft = [ [ [] for i in range(col_count) ] for j in range(row_count) ]
gp_200ft = [ [ [] for i in range(col_count) ] for j in range(row_count) ]
gp_225ft = [ [ [] for i in range(col_count) ] for j in range(row_count) ]
gp_250ft = [ [ [] for i in range(col_count) ] for j in range(row_count) ]

# Read the ALOS data
dataset = rasterio.open("Datasets/DSM.tif")
band1 = dataset.read(1)

counter_150ft = 0
counter_175ft = 0
counter_200ft = 0
counter_225ft = 0
counter_250ft = 0

for i in range(row_count):
    for j in range(col_count):
        if (len(gp[i][j]) == 0): 
            continue

        row, col = dataset.index(gp[i][j][0], gp[i][j][1])
        gp_altitude = band1[row][col]

        if (gp_altitude < 45.72 - 30):
            gp_150ft[i][j] = [gp[i][j][0], gp[i][j][1], gp[i][j][2], len(vd) + counter_150ft]
            gp_175ft[i][j] = [gp[i][j][0], gp[i][j][1], gp[i][j][2], len(vd) + counter_175ft]
            gp_200ft[i][j] = [gp[i][j][0], gp[i][j][1], gp[i][j][2], len(vd) + counter_200ft]
            gp_225ft[i][j] = [gp[i][j][0], gp[i][j][1], gp[i][j][2], len(vd) + counter_225ft]
            gp_250ft[i][j] = [gp[i][j][0], gp[i][j][1], gp[i][j][2], len(vd) + counter_250ft]
            counter_150ft += 1
            counter_175ft += 1
            counter_200ft += 1
            counter_225ft += 1
            counter_250ft += 1
        elif (gp_altitude < 53.34 - 30):
            gp_175ft[i][j] = [gp[i][j][0], gp[i][j][1], gp[i][j][2], len(vd) + counter_175ft]
            gp_200ft[i][j] = [gp[i][j][0], gp[i][j][1], gp[i][j][2], len(vd) + counter_200ft]
            gp_225ft[i][j] = [gp[i][j][0], gp[i][j][1], gp[i][j][2], len(vd) + counter_225ft]
            gp_250ft[i][j] = [gp[i][j][0], gp[i][j][1], gp[i][j][2], len(vd) + counter_250ft]
            counter_175ft += 1
            counter_200ft += 1
            counter_225ft += 1
            counter_250ft += 1
        elif (gp_altitude < 60.96 - 30):
            gp_200ft[i][j] = [gp[i][j][0], gp[i][j][1], gp[i][j][2], len(vd) + counter_200ft]
            gp_225ft[i][j] = [gp[i][j][0], gp[i][j][1], gp[i][j][2], len(vd) + counter_225ft]
            gp_250ft[i][j] = [gp[i][j][0], gp[i][j][1], gp[i][j][2], len(vd) + counter_250ft]
            counter_200ft += 1
            counter_225ft += 1
            counter_250ft += 1
        elif (gp_altitude < 68.58 - 30):
            gp_225ft[i][j] = [gp[i][j][0], gp[i][j][1], gp[i][j][2], len(vd) + counter_225ft]
            gp_250ft[i][j] = [gp[i][j][0], gp[i][j][1], gp[i][j][2], len(vd) + counter_250ft]
            counter_225ft += 1
            counter_250ft += 1
        elif (gp_altitude < 76.2 - 30):
            gp_250ft[i][j] = [gp[i][j][0], gp[i][j][1], gp[i][j][2], len(vd) + counter_250ft]
            counter_250ft += 1
        
# counter_150ft = 0
# counter_175ft = 0
# counter_200ft = 0
# counter_225ft = 0
# counter_250ft = 0
# for i in range(row_count):
#     for j in range(col_count):
#         if (len(gp_150ft[i][j]) != 0): 
#             counter_150ft += 1

#         if (len(gp_175ft[i][j]) != 0): 
#             counter_175ft += 1

#         if (len(gp_200ft[i][j]) != 0): 
#             counter_200ft += 1

#         if (len(gp_225ft[i][j]) != 0): 
#             counter_225ft += 1

#         if (len(gp_250ft[i][j]) != 0): 
#             counter_250ft += 1

# print(counter_150ft)
# print(counter_175ft)
# print(counter_200ft)
# print(counter_225ft)
# print(counter_250ft)
            
# Find the edges for 150ft
edges_150ft = []

for i in range(row_count):
    for j in range(col_count):
        if (len(gp_150ft[i][j]) == 0): 
            continue

        # 12 yönü
        if (i - 1 >= 0):
            if (len(gp_150ft[i - 1][j]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_150ft[i][j][0], gp_150ft[i][j][1] + step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > 15.72):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_150ft.append([gp_150ft[i][j][3], gp_150ft[i - 1][j][3]])

        # 1.5 yönü
        if (i - 1 >= 0 and j + 1 < col_count):
            if (len(gp_150ft[i - 1][j + 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000 * math.sqrt(2), 30.81430343411595274):
                    row, col = dataset.index(gp_150ft[i][j][0] + step_size, gp_150ft[i][j][1] + step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > 15.72):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_150ft.append([gp_150ft[i][j][3], gp_150ft[i - 1][j + 1][3]])

        # # 1.5 yönü
        # if (i - 1 >= 0 and j + 1 < col_count):
        #     if (len(gp_150ft[i - 1][j + 1]) != 0):
        #         isFailed = "false"

        #         for step_size in numpy.arange(0, 2000 * math.sqrt(2), 30.81430343411595274):
        #             row, col = dataset.index(gp_150ft[i][j][0] + step_size, gp_150ft[i][j][1] + step_size)
        #             altitude_temp = band1[row][col]

        #             if (altitude_temp > 15.72):
        #                 isFailed = "true"
        #                 break
            
        #         if (isFailed == "false"):
        #             edges_150ft.append([gp_150ft[i][j][3], gp_150ft[i - 1][j + 1][3]])              

for element in edges_150ft:
    print(element)