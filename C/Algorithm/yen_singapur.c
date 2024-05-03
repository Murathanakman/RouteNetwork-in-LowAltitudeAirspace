#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <float.h>
#include <math.h>
#include <string.h>

#define LAYER_COUNT 5   // How many layers
#define MAX_PATHS 10000 // Maximum candidate paths to hold
#define SIM_THRESHOLD 0.6

// Node struct
typedef struct
{
    int node_id;
    int layer; // On which layer nodes is located
} Node;

// Path struct
typedef struct
{
    Node *nodes;
    float cost;    // Distance from start node to end node
    int num_nodes; // Number of nodes in the path
} Path;

// Horizontal Graph struct
typedef struct
{
    int nodes;
    int edges;
    float ***adjacency_matrix;
} Horizontal_Graph;

// Vertical Graph struct
typedef struct
{
    int nodes;
    int edges;
    float ***adjacency_matrix;
} Vertical_Graph;

// Initialize Horizontal Graph with a given number of nodes (only for horizontal edges on layers)
Horizontal_Graph *initializeHorizontalGraph(int nodes, int edges)
{
    Horizontal_Graph *horizontal_graph = (Horizontal_Graph *)malloc(sizeof(Horizontal_Graph));
    horizontal_graph->nodes = nodes;
    horizontal_graph->edges = edges;

    // Allocate memory for the adjacency matrix
    horizontal_graph->adjacency_matrix = (float ***)malloc(nodes * sizeof(float **));
    for (int i = 0; i < nodes; i++)
    {
        horizontal_graph->adjacency_matrix[i] = (float **)malloc(nodes * sizeof(float *));
        for (int j = 0; j < nodes; j++)
        {
            horizontal_graph->adjacency_matrix[i][j] = (float *)malloc(LAYER_COUNT * sizeof(float));
            for (int k = 0; k < LAYER_COUNT; k++)
            {
                horizontal_graph->adjacency_matrix[i][j][k] = 0; // matrix[from][to][which_layer] -> cost of traveling from source node to sink node at given layer
            }
        }
    }

    return horizontal_graph;
}

// Initialize  Vertical Graph with a given number of nodes (only for vertical edges between layers)
Vertical_Graph *initializeVerticalGraph(int nodes, int edges)
{
    Vertical_Graph *vertical_graph = (Vertical_Graph *)malloc(sizeof(Vertical_Graph));
    vertical_graph->nodes = nodes;
    vertical_graph->edges = edges;

    // Allocate memory for the adjacency matrix
    vertical_graph->adjacency_matrix = (float ***)malloc(nodes * sizeof(float **));
    for (int i = 0; i < nodes; i++)
    {
        vertical_graph->adjacency_matrix[i] = (float **)malloc(LAYER_COUNT * sizeof(float *));
        for (int j = 0; j < LAYER_COUNT; j++)
        {
            vertical_graph->adjacency_matrix[i][j] = (float *)malloc(LAYER_COUNT * sizeof(float));
            for (int k = 0; k < LAYER_COUNT; k++)
            {
                vertical_graph->adjacency_matrix[i][j][k] = 0; // matrix[node][from_which_layer][to_which_layer] (ascending or descending), cost is 1000 or 2000
            }
        }
    }

    return vertical_graph;
}

int calculatePathSimilarity(Horizontal_Graph *horizontal_graph, Vertical_Graph *vertical_graph, Path *A, Path *B, int num_paths_in_A)
{
    float common_edges_length;
    // Iterate through all paths in A
    for (int i = 0; i < num_paths_in_A; i++)
    {
        common_edges_length = 0;
        // Iterate through all edges of current path
        for (int j = 0; j < A[i].num_nodes - 1; j++)
        {
            // Check if the edge exists in path we want to add
            for (int k = 0; k < B->num_nodes - 1; k++)
            {
                if (A[i].nodes[j].node_id == B->nodes[k].node_id &&
                    A[i].nodes[j + 1].node_id == B->nodes[k + 1].node_id &&
                    A[i].nodes[j].layer == B->nodes[k].layer &&
                    A[i].nodes[j + 1].layer == B->nodes[k + 1].layer)
                {
                    // Increase the length of common edges by the weight of the common edge
                    // Check if edge is vertical, if yes use vertical_graph
                    if (A[i].nodes[j].layer != A[i].nodes[j + 1].layer)
                    {
                        common_edges_length += vertical_graph->adjacency_matrix[A[i].nodes[j].node_id][A[i].nodes[j].layer][A[i].nodes[j + 1].layer];
                    }
                    else
                    {
                        common_edges_length += horizontal_graph->adjacency_matrix[A[i].nodes[j].node_id][A[i].nodes[j + 1].node_id][A[i].nodes[j].layer];
                    }
                    break; // Move to the next edge in current path
                }
            }
        }
        // Calculate the total length of both paths ()
        float total_length = A[i].cost + B->cost;

        // Calculate the similarity
        float similarity = common_edges_length / total_length;
        printf("Cost A: %f, Cost B: %f, Common edges cost: %f,    SIM: %f\n", A[i].cost, B->cost, common_edges_length, similarity);
        if (similarity > SIM_THRESHOLD)
        {
            return 1; // Indicates that A has at least 1 path that is similar to path we want to add
        }
    }

    return 0; // Path we want to add is not similar enough to paths in current k shortest paths list
}

// Compare function for sorting
int comparePaths(const void *a, const void *b)
{
    const Path *pathA = (const Path *)a;
    const Path *pathB = (const Path *)b;

    // Use a tolerance value to compare floating-point numbers
    float tolerance = 0.0001;
    if (fabs(pathA->cost - pathB->cost) < tolerance)
    {
        return 0; // Consider them equal within the tolerance
    }
    else if (pathA->cost < pathB->cost)
    {
        return -1; // pathA comes before pathB
    }
    else
    {
        return 1; // pathB comes before pathA
    }
}

// Function to create a copy of the original graph
Horizontal_Graph *copyHorizontalGraph(Horizontal_Graph *original)
{
    if (original == NULL)
    {
        return NULL;
    }

    int nodes = original->nodes;
    int edges = original->edges;

    // Create a new graph
    Horizontal_Graph *copy = (Horizontal_Graph *)malloc(sizeof(Horizontal_Graph));
    copy->nodes = nodes;
    copy->edges = edges;

    // Allocate memory for the adjacency matrix
    copy->adjacency_matrix = (float ***)malloc(nodes * sizeof(float **));
    for (int i = 0; i < nodes; i++)
    {
        copy->adjacency_matrix[i] = (float **)malloc(nodes * sizeof(float *));
        for (int j = 0; j < nodes; j++)
        {
            copy->adjacency_matrix[i][j] = (float *)malloc(LAYER_COUNT * sizeof(float));
            // Copy the values from the original graph
            for (int k = 0; k < LAYER_COUNT; k++)
            {
                copy->adjacency_matrix[i][j][k] = original->adjacency_matrix[i][j][k];
            }
        }
    }

    return copy;
}

Vertical_Graph *copyVerticalGraph(Vertical_Graph *original)
{
    if (original == NULL)
    {
        return NULL;
    }

    int nodes = original->nodes;
    int edges = original->edges;

    // Create a new graph
    Vertical_Graph *copy = (Vertical_Graph *)malloc(sizeof(Vertical_Graph));
    copy->nodes = nodes;
    copy->edges = edges;

    // Allocate memory for the adjacency matrix
    copy->adjacency_matrix = (float ***)malloc(nodes * sizeof(float **));
    for (int i = 0; i < nodes; i++)
    {
        copy->adjacency_matrix[i] = (float **)malloc(LAYER_COUNT * sizeof(float *));
        for (int j = 0; j < LAYER_COUNT; j++)
        {
            copy->adjacency_matrix[i][j] = (float *)malloc(LAYER_COUNT * sizeof(float));
            // Copy the values from the original graph
            for (int k = 0; k < LAYER_COUNT; k++)
            {
                copy->adjacency_matrix[i][j][k] = original->adjacency_matrix[i][j][k];
            }
        }
    }

    return copy;
}

void restoreHorizontalGraph(Horizontal_Graph *original, Horizontal_Graph *copy)
{
    if (original == NULL || copy == NULL)
    {
        return;
    }

    // Copy the data from the copy to the original
    original->nodes = copy->nodes;
    original->edges = copy->edges;

    // Copy the adjacency matrix data
    for (int i = 0; i < original->nodes; i++)
    {
        for (int j = 0; j < original->nodes; j++)
        {
            memcpy(original->adjacency_matrix[i][j], copy->adjacency_matrix[i][j], LAYER_COUNT * sizeof(float));
        }
    }
}

void restoreVerticalGraph(Vertical_Graph *original, Vertical_Graph *copy)
{
    if (original == NULL || copy == NULL)
    {
        return;
    }

    // Copy the data from the copy to the original
    original->nodes = copy->nodes;
    original->edges = copy->edges;

    // Copy the adjacency matrix data
    for (int i = 0; i < original->nodes; i++)
    {
        for (int j = 0; j < LAYER_COUNT; j++)
        {
            memcpy(original->adjacency_matrix[i][j], copy->adjacency_matrix[i][j], LAYER_COUNT * sizeof(float));
        }
    }
}

// Add horizontal edge with weight to the graph
void addHorizontalEdge(Horizontal_Graph *horizontal_graph, int from, int to, int layer, float weight)
{
    horizontal_graph->adjacency_matrix[from][to][layer] = weight;
    horizontal_graph->adjacency_matrix[to][from][layer] = weight;
}

// Add vertical edge with weight to the graph
void addVerticalEdge(Vertical_Graph *vertical_graph, int node, int start_layer, int end_layer, float weight)
{
    vertical_graph->adjacency_matrix[node][start_layer][end_layer] = weight;
    vertical_graph->adjacency_matrix[node][start_layer][end_layer] = weight;
}

void removeEdge(Horizontal_Graph *horizontal_graph, Vertical_Graph *vertical_graph, Node from, Node to)
{
    // Check if edge is vertical, if yes remove edge from vertical_graph
    if (from.layer != to.layer)
    {
        vertical_graph->adjacency_matrix[from.node_id][from.layer][to.layer] = 0;
        vertical_graph->adjacency_matrix[from.node_id][to.layer][from.layer] = 0;
    }
    else
    {
        horizontal_graph->adjacency_matrix[from.node_id][to.node_id][from.layer] = 0;
        horizontal_graph->adjacency_matrix[to.node_id][from.node_id][from.layer] = 0;
    }
}

void removeNode(Horizontal_Graph *horizontal_graph, Vertical_Graph *vertical_graph, Node node)
{
    // Remove edges from horizontal_graph
    for (int j = 0; j < horizontal_graph->nodes; j++)
    {
        horizontal_graph->adjacency_matrix[node.node_id][j][node.layer] = 0;
        horizontal_graph->adjacency_matrix[j][node.node_id][node.layer] = 0;
    }

    // Remove edges from vertical graph
    if (node.layer != 0)
    {
        vertical_graph->adjacency_matrix[node.node_id][node.layer][node.layer - 1] = 0; // Remove edge with below node
        vertical_graph->adjacency_matrix[node.node_id][node.layer - 1][node.layer] = 0;
    }

    if (node.layer != LAYER_COUNT - 1)
    {
        vertical_graph->adjacency_matrix[node.node_id][node.layer][node.layer + 1] = 0; // Remove edge with above node
        vertical_graph->adjacency_matrix[node.node_id][node.layer + 1][node.layer] = 0;
    }
}

// Free memory allocated for the graph
void freeHorizontalGraph(Horizontal_Graph *horizontal_graph)
{
    if (horizontal_graph == NULL)
    {
        return; // No memory allocated, nothing to free
    }

    for (int i = 0; i < horizontal_graph->nodes; i++)
    {
        for (int j = 0; j < horizontal_graph->nodes; j++)
        {
            free(horizontal_graph->adjacency_matrix[i][j]);
        }
        free(horizontal_graph->adjacency_matrix[i]);
    }
    free(horizontal_graph->adjacency_matrix);

    // Free the memory for the Horizontal_Graph structure itself
    free(horizontal_graph);
}

void freeVerticalGraph(Vertical_Graph *vertical_graph)
{
    if (vertical_graph == NULL)
    {
        return; // No memory allocated, nothing to free
    }

    // Free the memory for the adjacency matrix
    for (int i = 0; i < vertical_graph->nodes; i++)
    {
        for (int j = 0; j < LAYER_COUNT; j++)
        {
            free(vertical_graph->adjacency_matrix[i][j]);
        }
        free(vertical_graph->adjacency_matrix[i]);
    }
    free(vertical_graph->adjacency_matrix);

    // Free the memory for the Vertical_Graph structure itself
    free(vertical_graph);
}

float calculatePathCost(Horizontal_Graph *horizontal_graph, Vertical_Graph *vertical_graph, Path path)
{
    float distance = 0;

    for (int i = 0; i < path.num_nodes - 1; i++)
    {
        int from = path.nodes[i].node_id;
        int to = path.nodes[i + 1].node_id;

        int start_layer = path.nodes[i].layer;
        int end_layer = path.nodes[i + 1].layer;

        // Check if it is vertical edge, if yes use vertical_graph
        if (start_layer != end_layer)
        {
            distance += vertical_graph->adjacency_matrix[from][start_layer][end_layer];
        }
        else
        {                                                                          // use horizontal graph
            distance += horizontal_graph->adjacency_matrix[from][to][start_layer]; // start_layer and end_layer is same
        }
    }

    return distance;
}

// Dijkstra algorithm to find the shortest path from source to destination
Path dijkstra(Horizontal_Graph *horizontal_graph, Vertical_Graph *vertical_graph, Node source, Node destination)
{
    int num_nodes = horizontal_graph->nodes;
    int num_layers = LAYER_COUNT;

    float **distance = (float **)malloc(num_nodes * sizeof(float *));
    Node **prev = (Node **)malloc(num_nodes * sizeof(Node *));
    int **visited = (int **)malloc(num_nodes * sizeof(int *));

    // Initialize distance, previous, and visited arrays
    for (int i = 0; i < num_nodes; i++)
    {
        distance[i] = (float *)malloc(num_layers * sizeof(float));
        prev[i] = (Node *)malloc(num_layers * sizeof(Node));
        visited[i] = (int *)calloc(num_layers, sizeof(int)); // Initialize to 0
        for (int j = 0; j < num_layers; j++)
        {
            distance[i][j] = FLT_MAX;
            prev[i][j].node_id = -1;
            prev[i][j].layer = -1;
        }
    }

    // Set distance to source node to 0
    distance[source.node_id][source.layer] = 0;

    // Dijkstra's algorithm
    for (int count = 0; count < num_nodes * num_layers - 1; count++)
    {
        // Find the vertex with the minimum distance
        float min_distance = FLT_MAX;
        int min_node = -1;
        int min_layer = -1;
        for (int i = 0; i < num_nodes; i++)
        {
            for (int j = 0; j < num_layers; j++)
            {
                if (!visited[i][j] && distance[i][j] <= min_distance)
                {
                    min_distance = distance[i][j];
                    min_node = i;
                    min_layer = j;
                }
            }
        }

        // Mark the vertex as visited
        visited[min_node][min_layer] = 1;

        // Update distance values of adjacent vertices of selected vertex (horizontal)
        for (int i = 0; i < num_nodes; i++)
        {
            if (!visited[i][min_layer] && horizontal_graph->adjacency_matrix[min_node][i][min_layer] > 0 &&
                !(fabs(FLT_MAX - distance[min_node][min_layer]) < 0.001) &&
                distance[min_node][min_layer] + horizontal_graph->adjacency_matrix[min_node][i][min_layer] < distance[i][min_layer])
            {
                distance[i][min_layer] = distance[min_node][min_layer] + horizontal_graph->adjacency_matrix[min_node][i][min_layer];
                prev[i][min_layer].node_id = min_node;
                prev[i][min_layer].layer = min_layer;
            }
        }

        // Update distance values of adjacent vertices of selected vertex (vertical)
        if (min_layer == 0)
        { // Check same node just in upper layer if layer is 0 (check layer 1)
            if (!visited[min_node][1] && vertical_graph->adjacency_matrix[min_node][0][1] > 0 &&
                !(fabs(FLT_MAX - distance[min_node][min_layer]) < 0.001) &&
                distance[min_node][min_layer] + vertical_graph->adjacency_matrix[min_node][0][1] < distance[min_node][1])
            {
                distance[min_node][1] = distance[min_node][min_layer] + vertical_graph->adjacency_matrix[min_node][0][1];
                prev[min_node][1].node_id = min_node;
                prev[min_node][1].layer = min_layer;
            }
        }
        else if (min_layer == LAYER_COUNT - 1)
        { // Check same node just in lower layer ([LAYER_COUNT - 2] since [LAYER_COUNT - 1] is top)
            if (!visited[min_node][LAYER_COUNT - 2] && vertical_graph->adjacency_matrix[min_node][LAYER_COUNT - 1][LAYER_COUNT - 2] > 0 &&
                !(fabs(FLT_MAX - distance[min_node][min_layer]) < 0.001) &&
                distance[min_node][min_layer] + vertical_graph->adjacency_matrix[min_node][LAYER_COUNT - 1][LAYER_COUNT - 2] < distance[min_node][LAYER_COUNT - 2])
            {
                distance[min_node][LAYER_COUNT - 2] = distance[min_node][min_layer] + vertical_graph->adjacency_matrix[min_node][LAYER_COUNT - 1][LAYER_COUNT - 2];
                prev[min_node][LAYER_COUNT - 2].node_id = min_node;
                prev[min_node][LAYER_COUNT - 2].layer = min_layer;
            }
        }
        else
        { // Check same node in upper and lower layers
            // upper
            if (!visited[min_node][min_layer + 1] && vertical_graph->adjacency_matrix[min_node][min_layer][min_layer + 1] > 0 &&
                !(fabs(FLT_MAX - distance[min_node][min_layer]) < 0.001) &&
                distance[min_node][min_layer] + vertical_graph->adjacency_matrix[min_node][min_layer][min_layer + 1] < distance[min_node][min_layer + 1])
            {
                distance[min_node][min_layer + 1] = distance[min_node][min_layer] + vertical_graph->adjacency_matrix[min_node][min_layer][min_layer + 1];
                prev[min_node][min_layer + 1].node_id = min_node;
                prev[min_node][min_layer + 1].layer = min_layer;
            }
            // lower
            if (!visited[min_node][min_layer - 1] && vertical_graph->adjacency_matrix[min_node][min_layer][min_layer - 1] > 0 &&
                !(fabs(FLT_MAX - distance[min_node][min_layer]) < 0.001) &&
                distance[min_node][min_layer] + vertical_graph->adjacency_matrix[min_node][min_layer][min_layer - 1] < distance[min_node][min_layer - 1])
            {
                distance[min_node][min_layer - 1] = distance[min_node][min_layer] + vertical_graph->adjacency_matrix[min_node][min_layer][min_layer - 1];
                prev[min_node][min_layer - 1].node_id = min_node;
                prev[min_node][min_layer - 1].layer = min_layer;
            }
        }
    }

    // Construct the path
    int prev_node, prev_layer;
    int current_node = destination.node_id;
    int current_layer = destination.layer;
    float path_cost = distance[destination.node_id][destination.layer];

    int num_vertices = 0;
    while (prev[current_node][current_layer].node_id != -1 && prev[current_node][current_layer].layer != -1)
    {
        num_vertices++;
        prev_node = current_node;
        prev_layer = current_layer;
        current_node = prev[prev_node][prev_layer].node_id;
        current_layer = prev[prev_node][prev_layer].layer;
    }
    // Count also the source node
    num_vertices++;

    Node *path_nodes = (Node *)malloc(num_vertices * sizeof(Node));
    current_node = destination.node_id;
    current_layer = destination.layer;

    for (int i = num_vertices - 1; i >= 0; i--)
    {
        path_nodes[i].node_id = current_node;
        path_nodes[i].layer = current_layer;
        prev_node = current_node;
        prev_layer = current_layer;
        current_node = prev[prev_node][prev_layer].node_id;
        current_layer = prev[prev_node][prev_layer].layer;
    }

    Path shortest_path;
    shortest_path.nodes = path_nodes;
    shortest_path.num_nodes = num_vertices;
    shortest_path.cost = path_cost;

    // Free allocated memory
    for (int i = 0; i < num_nodes; i++)
    {
        free(distance[i]);
        free(prev[i]);
        free(visited[i]);
    }

    free(distance);
    free(prev);
    free(visited);

    return shortest_path;
}

Path *yenKShortestPaths(Horizontal_Graph *horizontal_graph, Vertical_Graph *vertical_graph, Node source, Node destination, int K, int *num_paths_in_A)
{
    // Original matrices (will be used to restore the graph later)
    Horizontal_Graph *copy_horizontal_graph = copyHorizontalGraph(horizontal_graph);
    Vertical_Graph *copy_vertical_graph = copyVerticalGraph(vertical_graph);

    // Array to store K shortest paths
    Path *A = (Path *)malloc(K * sizeof(Path));

    // Determine the shortest path from the source to the sink
    A[0] = dijkstra(horizontal_graph, vertical_graph, source, destination);

    if (A[0].num_nodes <= 1)
    {
        printf("Shortest path has 1 or less nodes.\n");
        exit(EXIT_FAILURE);
    }

    // Initialize the set to store the potential kth shortest path
    Path *B = (Path *)malloc(MAX_PATHS * sizeof(Path));
    int num_paths_in_B = 0;

    int k;
    for (k = 1; k < K;)
    {
        // The spur node ranges from the first node to the next to last node in
        // the previous k-shortest path
        for (int i = 0; i < A[k - 1].num_nodes - 2; i++)
        {
            // Spur node is retrieved from the previous k-shortest path, k − 1
            Node spurNode = A[k - 1].nodes[i];

            // The sequence of nodes from the source to the spur node of the
            // previous k-shortest path
            Path rootPath;
            rootPath.num_nodes = i + 1;
            rootPath.nodes = (Node *)malloc(rootPath.num_nodes * sizeof(Node));
            for (int j = 0; j < rootPath.num_nodes; j++)
            {
                rootPath.nodes[j] = A[k - 1].nodes[j];
            }

            // Calculate root path cost
            rootPath.cost = calculatePathCost(horizontal_graph, vertical_graph, rootPath);

            // Remove the links that are part of the previous shortest paths
            // which share the same root path
            for (int j = 0; j < k; j++)
            {
                if (A[j].num_nodes >= rootPath.num_nodes &&
                    (memcmp(A[j].nodes, rootPath.nodes, rootPath.num_nodes * sizeof(Node)) == 0))
                {
                    removeEdge(horizontal_graph, vertical_graph, A[j].nodes[i], A[j].nodes[i + 1]);
                }
            }

            // Remove nodes in the root path except the spur node
            for (int i = 0; i < rootPath.num_nodes; i++)
            {
                if (rootPath.nodes[i].node_id != spurNode.node_id)
                {
                    removeNode(horizontal_graph, vertical_graph, rootPath.nodes[i]);
                }
            }

            // Calculate the spur path from the spur node to the sink
            Path spurPath = dijkstra(horizontal_graph, vertical_graph, spurNode, destination);
            if (spurPath.num_nodes <= 1)
            {
                // restore and continue
                restoreHorizontalGraph(horizontal_graph, copy_horizontal_graph);
                restoreVerticalGraph(vertical_graph, copy_vertical_graph);
                free(rootPath.nodes);
                continue;
            }

            Path totalPath;
            totalPath.num_nodes = rootPath.num_nodes + spurPath.num_nodes - 1;
            totalPath.nodes = (Node *)malloc(totalPath.num_nodes * sizeof(Node));
            totalPath.cost = rootPath.cost + spurPath.cost;

            // Entire path is made up of the root path and spur path
            for (int j = 0; j < rootPath.num_nodes; j++)
            {
                totalPath.nodes[j] = rootPath.nodes[j];
            }
            for (int j = 1; j < spurPath.num_nodes; j++)
            { // j=1 because spur node in both paths(root path and spur path).
                totalPath.nodes[j + rootPath.num_nodes - 1] = spurPath.nodes[j];
            }

            // Add the potential k-shortest path to the heap if not in B.
            int path_exists = 0;
            for (int i = 0; i < num_paths_in_B; i++)
            {
                if (B[i].num_nodes == totalPath.num_nodes)
                {
                    if (memcmp(B[i].nodes, totalPath.nodes, totalPath.num_nodes * sizeof(Node)) == 0)
                    {
                        path_exists = 1;
                        break;
                    }
                }
            }
            if (!path_exists)
            {
                B[num_paths_in_B].nodes = totalPath.nodes;
                B[num_paths_in_B].cost = totalPath.cost;
                B[num_paths_in_B].num_nodes = totalPath.num_nodes;
                num_paths_in_B++;
            }

            // Add back the edges and nodes that were removed from the graph.
            restoreHorizontalGraph(horizontal_graph, copy_horizontal_graph);
            restoreVerticalGraph(vertical_graph, copy_vertical_graph);

            free(rootPath.nodes);
        }
        // if B is empty
        if (num_paths_in_B == 0)
        {
            // This handles the case of there being no spur paths, or no spur
            // paths left. This could happen if the spur paths have already been
            // exhausted (added to A), or there are no spur paths at all - such
            // as when both the source and sink vertices lie along a "dead end".
            break;
        }

        // Sort the potential k-shortest paths by cost.
        qsort(B, num_paths_in_B, sizeof(Path), comparePaths);

        // Check lowest cost path similarity with all paths in A
        int is_similar = calculatePathSimilarity(copy_horizontal_graph, copy_vertical_graph, A, &B[0], k - 1); // there are k - 1 paths in A currently(A => k shortest path list)
        while (is_similar)
        {
            // Remove the lowest cost path from B, (shift)
            free(B[0].nodes);
            for (int i = 1; i < num_paths_in_B; i++)
            {
                B[i - 1] = B[i];
            }
            num_paths_in_B--;

            if (num_paths_in_B == 0)
            {
                break;
            }

            is_similar = calculatePathSimilarity(horizontal_graph, vertical_graph, A, &B[0], k - 1);
        }

        if (num_paths_in_B == 0)
        {
            break;
        }

        // Add the lowest cost path becomes the k-shortest path.
        A[k].cost = B[0].cost;
        A[k].num_nodes = B[0].num_nodes;
        A[k].nodes = (Node *)malloc(B[0].num_nodes * sizeof(Node));
        memcpy(A[k].nodes, B[0].nodes, B[0].num_nodes * sizeof(Node));
        k++;

        // Remove the lowest cost path from B, (shift)
        free(B[0].nodes);
        for (int i = 1; i < num_paths_in_B; i++)
        {
            B[i - 1] = B[i];
        }
        num_paths_in_B--;
    }

    // Free memory
    for (int i = 0; i < num_paths_in_B; i++)
    {
        free(B[i].nodes);
    }
    free(B);
    freeHorizontalGraph(copy_horizontal_graph);
    freeVerticalGraph(copy_vertical_graph);

    *num_paths_in_A = k;

    // return k-shortest-paths
    return A;
}

int main()
{
    // Input file
    FILE *input_file;
    char input_filename[] = "output3.txt";

    // Open input file
    input_file = fopen(input_filename, "r");
    if (input_file == NULL)
    {
        printf("Error opening input file.\n");
        return 1;
    }

    int num_nodes = 114;  // hardcoded
    int num_edges = 1009; // hardcoded

    Horizontal_Graph *horizontal_graph = initializeHorizontalGraph(num_nodes, num_edges);
    Vertical_Graph *vertical_graph = initializeVerticalGraph(num_nodes, num_edges);

    int edge_id, start_node, end_node, start_layer, end_layer, edge_type;
    float length, cost;

    // Read edges from input file
    while (fscanf(input_file, "%d %d %d %d %d %d %f %f", &edge_id, &start_node,
                  &end_node, &start_layer, &end_layer, &edge_type, &length,
                  &cost) == 8)
    {
        if (edge_type != 0)
        { // Add Vertical edge
            addVerticalEdge(vertical_graph, start_node, start_layer, end_layer, cost);
        }
        else
        { // Add Horizontal edge
            addHorizontalEdge(horizontal_graph, start_node, end_node, start_layer, cost);
        }
    }

    fclose(input_file); // Close the file

    // {node_id, layer}
    Node source = {0, 0};
    Node destination = {0, 4};

    int num_paths_in_A;
    int num_k_shortest_paths = 4;

    // Yen's algorithm
    Path *k_shortest_paths = yenKShortestPaths(horizontal_graph, vertical_graph, source, destination, num_k_shortest_paths, &num_paths_in_A);

    // Print k shortest paths
    printf("\nShortest paths from Node %d(Layer %d) to Node %d(Layer %d):\n", source.node_id, source.layer, destination.node_id, destination.layer);
    for (int k = 0; k < num_paths_in_A; k++)
    {
        printf("-----Path %d(Cost: %f, Vertices: %d):-----\n", k + 1, k_shortest_paths[k].cost, k_shortest_paths[k].num_nodes);
        for (int i = 0; i < k_shortest_paths[k].num_nodes; i++)
        {
            printf("Node %d(Layer %d), ", k_shortest_paths[k].nodes[i].node_id, k_shortest_paths[k].nodes[i].layer);
        }
        printf("\n\n");
    }

    // Print k shortest paths in the file
    FILE *fp = fopen("shortest_paths.txt", "w");
    if (fp == NULL)
    {
        printf("Error opening file\n");
        return 1;
    }

    // fprintf(fp, "Shortest paths from Node %d(Layer %d) to Node %d(Layer %d):\n", source.node_id, source.layer, destination.node_id, destination.layer);
    for (int k = 0; k < num_paths_in_A; k++)
    {
        // fprintf(fp, "-----Path %d(Cost: %f, Vertices: %d):-----\n", k + 1, k_shortest_paths[k].cost, k_shortest_paths[k].num_nodes);
        for (int i = 0; i < k_shortest_paths[k].num_nodes; i++)
        {
            fprintf(fp, "%d %d ", k_shortest_paths[k].nodes[i].node_id, k_shortest_paths[k].nodes[i].layer);
        }
        fprintf(fp, "\n");
    }

    fclose(fp);

    return 0;
}