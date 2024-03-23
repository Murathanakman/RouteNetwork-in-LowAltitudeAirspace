import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D
import numpy as np

# İlk katmanın düğümleri ve kenarları
layer1_nodes = [
    0, 1, 3, 4, 6, 7, 11, 14, 15, 17, 18, 21, 23, 24, 25, 26, 27, 30, 31, 32, 33, 35,
    36, 37, 38, 39, 40, 43, 46, 47, 49, 50, 51, 53, 56, 57, 58, 59, 60, 61, 63, 66, 67,
    68, 70, 71, 72, 78, 79, 80, 82, 83, 87, 90, 91, 93, 94, 95, 96, 97, 98, 99, 100, 101,
    102, 103, 104, 106, 107, 109, 110, 111, 112, 113
]

layer1_edges = [
    (0, 27), (1, 96), (1, 97), (1, 102), (1, 103), (3, 47), (3, 58), (3, 59), (3, 60),
    # ... Diğer kenarları da buraya ekleyin
]

# Düğümlerin 3D koordinatlarını hesaplama
node_positions = {node: (node % 10, (node // 10) % 10, 0) for node in layer1_nodes}

# Görselleştirme
fig = plt.figure()
ax = fig.add_subplot(111, projection='3d')

# Düğümleri çizme
for node, position in node_positions.items():
    ax.scatter(*position, s=20, color='blue')

# Kenarları çizme
for edge in layer1_edges:
    start_pos, end_pos = node_positions[edge[0]], node_positions[edge[1]]
    ax.plot([start_pos[0], end_pos[0]], [start_pos[1], end_pos[1]], [start_pos[2], end_pos[2]], color='red')

ax.set_xlabel('X')
ax.set_ylabel('Y')
ax.set_zlabel('Layer')
plt.show()
