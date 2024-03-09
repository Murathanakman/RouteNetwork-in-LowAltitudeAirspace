import rasterio

dataset = rasterio.open("Datasets/abcde.tif")
band1 = dataset.read(1)

row, col = dataset.index(26571, 39939)
altitude_temp = band1[row][col]
print(altitude_temp)