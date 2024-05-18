import geopandas
import csv

population_file = open("Datasets/Subzone Populations/SubzonePopulations.csv", "r")
population_reader = csv.reader(population_file, delimiter=',')
populations = []

abc = []
for row in population_reader:
    abc.append([row[0], row[1]])

amabbs = geopandas.read_file("Datasets/Subzone AMABBs/SubzoneAMABBs3414.geojson")

for i in range(len(amabbs)):
    desc = amabbs.Description[i]
    desc = desc.split("<th>SUBZONE_N</th>")[1]
    desc = desc.split("</td>")[0]
    desc = desc.split("<td>")[1]
    desc = desc.lower()

    for row in abc:
        if (desc in row[0].lower()):
            populations.append(row[1])
            break

print(len(populations))

amabbs["population"] = populations

print(amabbs.Description[0])
print(amabbs.population[0])