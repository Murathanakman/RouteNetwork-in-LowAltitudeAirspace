import geopandas
from math import exp

vports_file = geopandas.read_file("Datasets/Vertiports/Vertiports.geojson")

print(len(vports_file))