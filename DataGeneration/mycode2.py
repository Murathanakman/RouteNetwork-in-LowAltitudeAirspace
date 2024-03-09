import math
import geopandas
import numpy
import rasterio
# from igraph import Graph, summary
# import matplotlib.pyplot as plt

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

altitude_150ft = 45.72
altitude_175ft = 53.34
altitude_200ft = 60.96
altitude_225ft = 68.58
altitude_250ft = 76.2

for i in range(row_count):
    for j in range(col_count):
        if (len(gp[i][j]) == 0): 
            continue

        row, col = dataset.index(gp[i][j][0], gp[i][j][1])
        gp_altitude = band1[row][col]

        if (gp_altitude < altitude_150ft):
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
        elif (gp_altitude < altitude_175ft):
            gp_175ft[i][j] = [gp[i][j][0], gp[i][j][1], gp[i][j][2], len(vd) + counter_175ft]
            gp_200ft[i][j] = [gp[i][j][0], gp[i][j][1], gp[i][j][2], len(vd) + counter_200ft]
            gp_225ft[i][j] = [gp[i][j][0], gp[i][j][1], gp[i][j][2], len(vd) + counter_225ft]
            gp_250ft[i][j] = [gp[i][j][0], gp[i][j][1], gp[i][j][2], len(vd) + counter_250ft]
            counter_175ft += 1
            counter_200ft += 1
            counter_225ft += 1
            counter_250ft += 1
        elif (gp_altitude < altitude_200ft):
            gp_200ft[i][j] = [gp[i][j][0], gp[i][j][1], gp[i][j][2], len(vd) + counter_200ft]
            gp_225ft[i][j] = [gp[i][j][0], gp[i][j][1], gp[i][j][2], len(vd) + counter_225ft]
            gp_250ft[i][j] = [gp[i][j][0], gp[i][j][1], gp[i][j][2], len(vd) + counter_250ft]
            counter_200ft += 1
            counter_225ft += 1
            counter_250ft += 1
        elif (gp_altitude < altitude_225ft):
            gp_225ft[i][j] = [gp[i][j][0], gp[i][j][1], gp[i][j][2], len(vd) + counter_225ft]
            gp_250ft[i][j] = [gp[i][j][0], gp[i][j][1], gp[i][j][2], len(vd) + counter_250ft]
            counter_225ft += 1
            counter_250ft += 1
        elif (gp_altitude < altitude_250ft):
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

        # Kuzey yönü
        if (i - 1 >= 0):
            if (len(gp_150ft[i - 1][j]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274): # Son tile kontrol ediliyor mu?
                    row, col = dataset.index(gp_150ft[i][j][0], gp_150ft[i][j][1] + step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_150ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_150ft.append([gp_150ft[i][j][3], gp_150ft[i - 1][j][3]])

        # Kuzey Doğu yönü
        if (i - 1 >= 0 and j + 1 < col_count):
            if (len(gp_150ft[i - 1][j + 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_150ft[i][j][0] + step_size, gp_150ft[i][j][1] + step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_150ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_150ft.append([gp_150ft[i][j][3], gp_150ft[i - 1][j + 1][3]])            

        # Doğu yönü - değişti
        if (j + 1 < col_count):
            if (len(gp_150ft[i][j + 1]) != 0):
                isFailed = "false"

                row, col = dataset.index(gp_150ft[i][j][0], gp_150ft[i][j][1])
                drow, dcol = dataset.index(gp_150ft[i][j + 1][0], gp_150ft[i][j + 1][1])

                while(col != dcol):
                    altitude = band1[row][col]

                    if (altitude > altitude_150ft):
                        isFailed = "true"
                        break

                    col += 1
            
                if (isFailed == "false"):
                    edges_150ft.append([gp_150ft[i][j][3], gp_150ft[i][j + 1][3]])


        # Güney Doğu yönü - değişiyor
        if (i + 1 < row_count and j + 1 < col_count):
            if (len(gp_150ft[i + 1][j + 1]) != 0):
                isFailed = "false"

                row, col = dataset.index(gp_150ft[i][j][0], gp_150ft[i][j][1])
                drow, dcol = dataset.index(gp_150ft[i + 1][j + 1][0], gp_150ft[i + 1][j + 1][1])
                print("Source row and col: ", row, "  ", col)
                print("Destination row and col: ", drow, "  ", dcol)

                while(not(row == drow and col == dcol)):
                    altitude = band1[row][col]

                    # if (altitude > altitude_150ft):
                    #     isFailed = "true"
                    #     break

                    row += 1
                    col += 1
                    print(row,"   ", col)
            
                if (isFailed == "false"):
                    edges_150ft.append([gp_150ft[i][j][3], gp_150ft[i][j + 1][3]])
                
                exit

        # Güney yönü
        if (i + 1 < row_count):
            if (len(gp_150ft[i + 1][j]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_150ft[i][j][0], gp_150ft[i][j][1] - step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_150ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_150ft.append([gp_150ft[i][j][3], gp_150ft[i + 1][j][3]])

        # Güney Batı yönü
        if (i + 1 < row_count and j - 1 >= 0):
            if (len(gp_150ft[i + 1][j - 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_150ft[i][j][0] - step_size, gp_150ft[i][j][1] - step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_150ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_150ft.append([gp_150ft[i][j][3], gp_150ft[i + 1][j - 1][3]])
        
        # Batı yönü
        if (j - 1 >= 0):
            if (len(gp_150ft[i][j - 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_150ft[i][j][0] - step_size, gp_150ft[i][j][1])
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_150ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_150ft.append([gp_150ft[i][j][3], gp_150ft[i][j - 1][3]])

        # Kuzey Batı yönü
        if (i - 1 >= 0 and j - 1 >= 0):
            if (len(gp_150ft[i - 1][j - 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_150ft[i][j][0] - step_size, gp_150ft[i][j][1] + step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_150ft):
                        isFailed = "true"
                        break
                
                if (isFailed == "false"):
                    edges_150ft.append([gp_150ft[i][j][3], gp_150ft[i - 1][j - 1][3]])
        

# Find the edges for 175ft
edges_175ft = []

for i in range(row_count):
    for j in range(col_count):
        if (len(gp_175ft[i][j]) == 0): 
            continue

        # Kuzey yönü
        if (i - 1 >= 0):
            if (len(gp_175ft[i - 1][j]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_175ft[i][j][0], gp_175ft[i][j][1] + step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_175ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_175ft.append([gp_175ft[i][j][3], gp_175ft[i - 1][j][3]])

        # Kuzey Doğu yönü
        if (i - 1 >= 0 and j + 1 < col_count):
            if (len(gp_175ft[i - 1][j + 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_175ft[i][j][0] + step_size, gp_175ft[i][j][1] + step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_175ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_175ft.append([gp_175ft[i][j][3], gp_175ft[i - 1][j + 1][3]])

        #Doğu yönü
        if (j + 1 < col_count):
            if (len(gp_175ft[i][j + 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_175ft[i][j][0] + step_size, gp_175ft[i][j][1])
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_175ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_175ft.append([gp_175ft[i][j][3], gp_175ft[i][j + 1][3]])

        # Güney Doğu yönü
        if (i + 1 < row_count and j + 1 < col_count):
            if (len(gp_175ft[i + 1][j + 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_175ft[i][j][0] + step_size, gp_175ft[i][j][1] - step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_175ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_175ft.append([gp_175ft[i][j][3], gp_175ft[i + 1][j + 1][3]])

        # Güney yönü
        if (i + 1 < row_count):
            if (len(gp_175ft[i + 1][j]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_175ft[i][j][0], gp_175ft[i][j][1] - step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_175ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_175ft.append([gp_175ft[i][j][3], gp_175ft[i + 1][j][3]])
        
        # Güney Batı yönü
        if (i + 1 < row_count and j - 1 >= 0):
            if (len(gp_175ft[i + 1][j - 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_175ft[i][j][0] - step_size, gp_175ft[i][j][1] - step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_175ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_175ft.append([gp_175ft[i][j][3], gp_175ft[i + 1][j - 1][3]])
        
        # Batı yönü
        if (j - 1 >= 0):
            if (len(gp_175ft[i][j - 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_175ft[i][j][0] - step_size, gp_175ft[i][j][1])
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_175ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_175ft.append([gp_175ft[i][j][3], gp_175ft[i][j - 1][3]])
        
        # Kuzey Batı yönü
        if (i - 1 >= 0 and j - 1 >= 0):
            if (len(gp_175ft[i - 1][j - 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_175ft[i][j][0] - step_size, gp_175ft[i][j][1] + step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_175ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_175ft.append([gp_175ft[i][j][3], gp_175ft[i - 1][j - 1][3]])


# Find the edges for 200ft
edges_200ft = []

for i in range(row_count):
    for j in range(col_count):
        if (len(gp_200ft[i][j]) == 0): 
            continue

        # Kuzey yönü
        if (i - 1 >= 0):
            if (len(gp_200ft[i - 1][j]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_200ft[i][j][0], gp_200ft[i][j][1] + step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_200ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_200ft.append([gp_200ft[i][j][3], gp_200ft[i - 1][j][3]])

        # Kuzey Doğu yönü
        if (i - 1 >= 0 and j + 1 < col_count):
            if (len(gp_200ft[i - 1][j + 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_200ft[i][j][0] + step_size, gp_200ft[i][j][1] + step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_200ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_200ft.append([gp_200ft[i][j][3], gp_200ft[i - 1][j + 1][3]])

        #Doğu yönü
        if (j + 1 < col_count):
            if (len(gp_200ft[i][j + 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_200ft[i][j][0] + step_size, gp_200ft[i][j][1])
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_200ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_200ft.append([gp_200ft[i][j][3], gp_200ft[i][j + 1][3]])
                
        # Güney Doğu yönü
        if (i + 1 < row_count and j + 1 < col_count):
            if (len(gp_200ft[i + 1][j + 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_200ft[i][j][0] + step_size, gp_200ft[i][j][1] - step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_200ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_200ft.append([gp_200ft[i][j][3], gp_200ft[i + 1][j + 1][3]])

        
        # Güney yönü
        if (i + 1 < row_count):
            if (len(gp_200ft[i + 1][j]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_200ft[i][j][0], gp_200ft[i][j][1] - step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_200ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_200ft.append([gp_200ft[i][j][3], gp_200ft[i + 1][j][3]])
        
        # Güney Batı yönü
        if (i + 1 < row_count and j - 1 >= 0):
            if (len(gp_200ft[i + 1][j - 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_200ft[i][j][0] - step_size, gp_200ft[i][j][1] - step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_200ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_200ft.append([gp_200ft[i][j][3], gp_200ft[i + 1][j - 1][3]])

        

        # Batı yönü
        if (j - 1 >= 0):
            if (len(gp_200ft[i][j - 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_200ft[i][j][0] - step_size, gp_200ft[i][j][1])
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_200ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_200ft.append([gp_200ft[i][j][3], gp_200ft[i][j - 1][3]])
        
        
        # Kuzey Batı yönü
        if (i - 1 >= 0 and j - 1 >= 0):
            if (len(gp_200ft[i - 1][j - 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_200ft[i][j][0] - step_size, gp_200ft[i][j][1] + step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_200ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_200ft.append([gp_200ft[i][j][3], gp_200ft[i - 1][j - 1][3]])



# Find the edges for 225ft
edges_225ft = []

for i in range(row_count):
    for j in range(col_count):
        if (len(gp_225ft[i][j]) == 0): 
            continue

        # Kuzey yönü
        if (i - 1 >= 0):
            if (len(gp_225ft[i - 1][j]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_225ft[i][j][0], gp_225ft[i][j][1] + step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_225ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_225ft.append([gp_225ft[i][j][3], gp_225ft[i - 1][j][3]])

        # Kuzey Doğu yönü
        if (i - 1 >= 0 and j + 1 < col_count):
            if (len(gp_225ft[i - 1][j + 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_225ft[i][j][0] + step_size, gp_225ft[i][j][1] + step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_225ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_225ft.append([gp_225ft[i][j][3], gp_225ft[i - 1][j + 1][3]])

        #Doğu yönü
        if (j + 1 < col_count):
            if (len(gp_225ft[i][j + 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_225ft[i][j][0] + step_size, gp_225ft[i][j][1])
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_225ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_225ft.append([gp_225ft[i][j][3], gp_225ft[i][j + 1][3]])

        
        # Güney Doğu yönü
        if (i + 1 < row_count and j + 1 < col_count):
            if (len(gp_225ft[i + 1][j + 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_225ft[i][j][0] + step_size, gp_225ft[i][j][1] - step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_225ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_225ft.append([gp_225ft[i][j][3], gp_225ft[i + 1][j + 1][3]])
        
        # Güney yönü
        if (i + 1 < row_count):
            if (len(gp_225ft[i + 1][j]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_225ft[i][j][0], gp_225ft[i][j][1] - step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_225ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_225ft.append([gp_225ft[i][j][3], gp_225ft[i + 1][j][3]])
        
        # Güney Batı yönü
        if (i + 1 < row_count and j - 1 >= 0):
            if (len(gp_225ft[i + 1][j - 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_225ft[i][j][0] - step_size, gp_225ft[i][j][1] - step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_225ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_225ft.append([gp_225ft[i][j][3], gp_225ft[i + 1][j - 1][3]])
        
        # Batı yönü
        if (j - 1 >= 0):
            if (len(gp_225ft[i][j - 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_225ft[i][j][0] - step_size, gp_225ft[i][j][1])
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_225ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_225ft.append([gp_225ft[i][j][3], gp_225ft[i][j - 1][3]])
        
        # Kuzey Batı yönü
        if (i - 1 >= 0 and j - 1 >= 0):
            if (len(gp_225ft[i - 1][j - 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_225ft[i][j][0] - step_size, gp_225ft[i][j][1] + step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_225ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_225ft.append([gp_225ft[i][j][3], gp_225ft[i - 1][j - 1][3]])
        


# Find the edges for 250ft
edges_250ft = []

for i in range(row_count):
    for j in range(col_count):
        if (len(gp_250ft[i][j]) == 0): 
            continue

        # Kuzey yönü
        if (i - 1 >= 0):
            if (len(gp_250ft[i - 1][j]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_250ft[i][j][0], gp_250ft[i][j][1] + step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_250ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_250ft.append([gp_250ft[i][j][3], gp_250ft[i - 1][j][3]])

        # Kuzey Doğu yönü
        if (i - 1 >= 0 and j + 1 < col_count):
            if (len(gp_250ft[i - 1][j + 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_250ft[i][j][0] + step_size, gp_250ft[i][j][1] + step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_250ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_250ft.append([gp_250ft[i][j][3], gp_250ft[i - 1][j + 1][3]])

        #Doğu yönü
        if (j + 1 < col_count):
            if (len(gp_250ft[i][j + 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_250ft[i][j][0] + step_size, gp_250ft[i][j][1])
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_250ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_250ft.append([gp_250ft[i][j][3], gp_250ft[i][j + 1][3]])
        
        # Güney Doğu yönü
        if (i + 1 < row_count and j + 1 < col_count):
            if (len(gp_250ft[i + 1][j + 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_250ft[i][j][0] + step_size, gp_250ft[i][j][1] - step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_250ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_250ft.append([gp_250ft[i][j][3], gp_250ft[i + 1][j + 1][3]])
        
        # Güney yönü
        if (i + 1 < row_count):
            if (len(gp_250ft[i + 1][j]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_250ft[i][j][0], gp_250ft[i][j][1] - step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_250ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_250ft.append([gp_250ft[i][j][3], gp_250ft[i + 1][j][3]])
        
        # Güney Batı yönü
        if (i + 1 < row_count and j - 1 >= 0):
            if (len(gp_250ft[i + 1][j - 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_250ft[i][j][0] - step_size, gp_250ft[i][j][1] - step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_250ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_250ft.append([gp_250ft[i][j][3], gp_250ft[i + 1][j - 1][3]])
        
        # Batı yönü
        if (j - 1 >= 0):
            if (len(gp_250ft[i][j - 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_250ft[i][j][0] - step_size, gp_250ft[i][j][1])
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_250ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_250ft.append([gp_250ft[i][j][3], gp_250ft[i][j - 1][3]])
        
        # Kuzey Batı yönü
        if (i - 1 >= 0 and j - 1 >= 0):
            if (len(gp_250ft[i - 1][j - 1]) != 0):
                isFailed = "false"

                for step_size in numpy.arange(0, 2000, 30.81430343411595274):
                    row, col = dataset.index(gp_250ft[i][j][0] - step_size, gp_250ft[i][j][1] + step_size)
                    altitude_temp = band1[row][col]

                    if (altitude_temp > altitude_250ft):
                        isFailed = "true"
                        break
            
                if (isFailed == "false"):
                    edges_250ft.append([gp_250ft[i][j][3], gp_250ft[i - 1][j - 1][3]])
        


# Create igraph graph
# g = Graph(n = len(gp_150ft), edges = edges_150ft, directed = False)
#print(g)
#plt.plot(g)
# print(g.get_adjacency())

# for element in edges_150ft:
#    print(element)
# print("\n\n")
# for element in edges_175ft:
#    print(element)
# print("\n\n")
# for element in edges_200ft:
#    print(element)
# print("\n\n")
# for element in edges_225ft:
#    print(element)
# print("\n\n")
# for element in edges_250ft:
#    print(element)

# print(len(edges_150ft) / 2.0)
# print(len(edges_175ft) / 2.0)
# print(len(edges_200ft) / 2.0)
# print(len(edges_225ft) / 2.0)
# print(len(edges_250ft) / 2.0)
# for element in gp_150ft:
#     for element2 in element:
#         print(element2)

# [33322.15040275766, 40115.908884109434, 'false', 53]
# [31322.15040275766, 42115.908884109434, 'false', 42]
# 1972.115419783421
# for step_size in numpy.arange(0, 2000, 30.81430343411595274):
#     print(step_size)

# print(31322.15040275766 + 1972.115419783421)
# print(42115.908884109434 - 1972.115419783421)

# #33294.26582254108
# #40143.793464326016

# row,col = dataset.index(33294.26582254108, 40143.793464326016)
# print(band1[row][col])
                    
# for element in gp_150ft:
#     for element2 in element:
#         if (len(element2) != 0 and element2[3] == 44):
#             row,col = dataset.index(element2[0], element2[1])
#             print(row, "   ", col)

# 2164     3182 -- id 43 olan row col 150ft
# 2164     3247