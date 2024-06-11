#include <float.h>
#include <limits.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define LAYER_COUNT 5    // How many layers
#define MAX_PATHS 10000  // Maximum candidate paths to hold, dinamik olabilir mi?
#define TABLE_SIZE 10067 // Prime number as hash table size
#define SIM_THRESHOLD 0.6
#define FLIGHT_COST_WEIGHT 0.5
#define NOISE_COST_WEIGHT 0.5
#define R_MAX 25000         // 25000 meters
#define T_MAX 3600          // 3600 seconds
#define HORIZONTAL_SPEED 15 // 15 m/s average speed of traffic flow horizontal
#define VERTICAL_SPEED 2    // 2 m/s average speed of traffic flow vertical

// Array to hold frequencies of edges
int edge_frequencies[2018];       // change with actual number of edges
int edge_frequencies_local[2018]; // Local frequencies for metric 2, change with actual number of edges

// Limited Edge struct
typedef struct
{
    int edge_id;
    int limit;
} LimitedEdge;

// Edge struct
typedef struct
{
    int start_node_id;
    int end_node_id;
    int start_layer;
    int end_layer;
} Edge;

typedef struct HashEntry
{
    Edge key;               // With given edge, we get the edge_id
    int value;              // edge_id
    struct HashEntry *next; // Pointer to next entry in case of collision
} HashEntry;

HashEntry *edgeTable[TABLE_SIZE] = {NULL};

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

// Initialize Horizontal Graph with a given number of nodes (only for horizontal
// edges on layers)
Horizontal_Graph *initializeHorizontalGraph(int nodes, int edges)
{
    Horizontal_Graph *horizontal_graph =
        (Horizontal_Graph *)malloc(sizeof(Horizontal_Graph));
    horizontal_graph->nodes = nodes;
    horizontal_graph->edges = edges;

    // Allocate memory for the adjacency matrix
    horizontal_graph->adjacency_matrix =
        (float ***)malloc(nodes * sizeof(float **));
    for (int i = 0; i < nodes; i++)
    {
        horizontal_graph->adjacency_matrix[i] =
            (float **)malloc(nodes * sizeof(float *));
        for (int j = 0; j < nodes; j++)
        {
            horizontal_graph->adjacency_matrix[i][j] =
                (float *)malloc(LAYER_COUNT * sizeof(float));
            for (int k = 0; k < LAYER_COUNT; k++)
            {
                horizontal_graph->adjacency_matrix[i][j][k] =
                    0; // matrix[from][to][which_layer] -> cost of traveling
                       // from source node to sink node at given layer
            }
        }
    }

    return horizontal_graph;
}

// Initialize  Vertical Graph with a given number of nodes (only for vertical
// edges between layers)
Vertical_Graph *initializeVerticalGraph(int nodes, int edges)
{
    Vertical_Graph *vertical_graph =
        (Vertical_Graph *)malloc(sizeof(Vertical_Graph));
    vertical_graph->nodes = nodes;
    vertical_graph->edges = edges;

    // Allocate memory for the adjacency matrix
    vertical_graph->adjacency_matrix =
        (float ***)malloc(nodes * sizeof(float **));
    for (int i = 0; i < nodes; i++)
    {
        vertical_graph->adjacency_matrix[i] =
            (float **)malloc(LAYER_COUNT * sizeof(float *));
        for (int j = 0; j < LAYER_COUNT; j++)
        {
            vertical_graph->adjacency_matrix[i][j] =
                (float *)malloc(LAYER_COUNT * sizeof(float));
            for (int k = 0; k < LAYER_COUNT; k++)
            {
                vertical_graph->adjacency_matrix[i][j][k] =
                    0; // matrix[node][from_which_layer][to_which_layer]
                       // (ascending or descending), cost is 1000 or 2000
            }
        }
    }

    return vertical_graph;
}

// Check if 2 nodes are same
int compareNodes(Node node_1, Node node_2)
{
    // Compare each field
    if (node_1.node_id != node_2.node_id || node_1.layer != node_2.layer)
    {
        return 0;
    }
    // If all fields are equal, return 1, they are same
    return 1;
}

float findCommonEdgeCost(Horizontal_Graph *horizontal_graph,
                         Vertical_Graph *vertical_graph, Path *A, Path *B)
{
    float common_edges_cost = 0;

    // Iterate through all edges of path A
    for (int i = 0; i < A->num_nodes - 1; i++)
    {
        // Check if the identical edge exists in path we want to add
        for (int j = 0; j < B->num_nodes - 1; j++)
        {
            if (compareNodes(A->nodes[i], B->nodes[j]) &&
                compareNodes(A->nodes[i + 1], B->nodes[j + 1]))
            {
                // Increase the length of common edges by the weight of the
                // common edge Check if edge is vertical, if yes use
                // vertical_graph
                if (A->nodes[i].layer != A->nodes[i + 1].layer)
                {
                    common_edges_cost +=
                        vertical_graph->adjacency_matrix[A->nodes[i].node_id]
                                                        [A->nodes[i].layer]
                                                        [A->nodes[i + 1].layer];
                }
                else
                {
                    common_edges_cost +=
                        horizontal_graph
                            ->adjacency_matrix[A->nodes[i].node_id]
                                              [A->nodes[i + 1].node_id]
                                              [A->nodes[i].layer];
                }
                break; // Move to the next edge in path A
            }
        }
    }

    return common_edges_cost;
}

int calculatePathSimilarity(Horizontal_Graph *horizontal_graph,
                            Vertical_Graph *vertical_graph, Path *A, Path *B,
                            int num_paths_in_A, float *avg_sim)
{
    float common_edges_cost, total_cost;
    float total_sim = 0;
    int is_similar = 0;
    // Iterate through all paths in A
    for (int i = 0; i < num_paths_in_A; i++)
    {
        // Calculate length of common edges
        common_edges_cost =
            findCommonEdgeCost(horizontal_graph, vertical_graph, &A[i], B);
        // Calculate total cost of 2 paths
        total_cost = A[i].cost + B->cost;

        // Calculate the similarity
        float similarity = common_edges_cost / total_cost;
        total_sim += similarity;
        /*
        printf("Cost A: %f, Cost B: %f, Common edges cost: %f,    SIM: %f,    "
               "Num_Paths_In_A: %d\n",
               A[i].cost, B->cost, common_edges_cost, similarity,
               num_paths_in_A);
        */
        if (similarity > SIM_THRESHOLD)
        {
            is_similar = 1; // Indicates that A has at least 1 path that is
                            // similar to path we want to add
        }
    }

    *avg_sim = total_sim / num_paths_in_A;
    // printf("Average Similarity: %f\n\n", *avg_sim);

    return is_similar; // Path we want to add is not similar enough to paths in
                       // current k shortest paths list
}

// Similarity function from Singapore paper
int calculatePathSimilarity2(Horizontal_Graph *horizontal_graph,
                             Vertical_Graph *vertical_graph, Path *A, Path *B,
                             int num_paths_in_A, float *avg_sim)
{
    float common_edges_cost;
    float total_sim = 0;
    int is_similar = 0;
    // Iterate through all paths in A
    for (int i = 0; i < num_paths_in_A; i++)
    {
        // Calculate length of common edges
        common_edges_cost =
            findCommonEdgeCost(horizontal_graph, vertical_graph, &A[i], B);

        float path_cost_1 = A[i].cost * 2; // 2 times of cost for each path in A
        float path_cost_2 = B->cost * 2;   // 2 times of path cost of B

        // Calculate similarity
        float similarity = (common_edges_cost / path_cost_1) +
                           (common_edges_cost / path_cost_2);
        total_sim += similarity;

        /*
        printf("Cost A: %f, Cost B: %f, Common edges cost: %f,    SIM: %f,    "
               "Num_Paths_In_A: %d\n",
               A[i].cost, B->cost, common_edges_cost, similarity,
               num_paths_in_A);
        */

        if (similarity > SIM_THRESHOLD)
        {
            is_similar = 1;
            // printf("\n\n");
            // return 1; // // Indicates that A has at least 1 path that is
            // similar
            //  to path we want to add
        }
    }
    *avg_sim = total_sim / num_paths_in_A;
    // printf("Average Similarity: %f\n\n", *avg_sim);

    return is_similar; // Path we want to add is not similar enough to paths in
                       // current k shortest paths list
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
    Horizontal_Graph *copy =
        (Horizontal_Graph *)malloc(sizeof(Horizontal_Graph));
    copy->nodes = nodes;
    copy->edges = edges;

    // Allocate memory for the adjacency matrix
    copy->adjacency_matrix = (float ***)malloc(nodes * sizeof(float **));
    for (int i = 0; i < nodes; i++)
    {
        copy->adjacency_matrix[i] = (float **)malloc(nodes * sizeof(float *));
        for (int j = 0; j < nodes; j++)
        {
            copy->adjacency_matrix[i][j] =
                (float *)malloc(LAYER_COUNT * sizeof(float));
            // Copy the values from the original graph
            for (int k = 0; k < LAYER_COUNT; k++)
            {
                copy->adjacency_matrix[i][j][k] =
                    original->adjacency_matrix[i][j][k];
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
        copy->adjacency_matrix[i] =
            (float **)malloc(LAYER_COUNT * sizeof(float *));
        for (int j = 0; j < LAYER_COUNT; j++)
        {
            copy->adjacency_matrix[i][j] =
                (float *)malloc(LAYER_COUNT * sizeof(float));
            // Copy the values from the original graph
            for (int k = 0; k < LAYER_COUNT; k++)
            {
                copy->adjacency_matrix[i][j][k] =
                    original->adjacency_matrix[i][j][k];
            }
        }
    }

    return copy;
}

void restoreHorizontalGraph(Horizontal_Graph *original,
                            Horizontal_Graph *copy)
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
            memcpy(original->adjacency_matrix[i][j],
                   copy->adjacency_matrix[i][j], LAYER_COUNT * sizeof(float));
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
            memcpy(original->adjacency_matrix[i][j],
                   copy->adjacency_matrix[i][j], LAYER_COUNT * sizeof(float));
        }
    }
}

// Add horizontal edge with weight to the graph
void addHorizontalEdge(Horizontal_Graph *horizontal_graph, int from, int to,
                       int layer, float weight)
{
    horizontal_graph->adjacency_matrix[from][to][layer] = weight;
    // horizontal_graph->adjacency_matrix[to][from][layer] = weight;
}

// Add vertical edge with weight to the graph
void addVerticalEdge(Vertical_Graph *vertical_graph, int node, int start_layer,
                     int end_layer, float weight)
{
    vertical_graph->adjacency_matrix[node][start_layer][end_layer] = weight;
}

void removeEdge(Horizontal_Graph *horizontal_graph,
                Vertical_Graph *vertical_graph, Node from, Node to)
{
    // Check if edge is vertical, if yes remove edge from vertical_graph
    if (from.layer != to.layer)
    {
        vertical_graph->adjacency_matrix[from.node_id][from.layer][to.layer] =
            0;
        vertical_graph->adjacency_matrix[from.node_id][to.layer][from.layer] =
            0;
    }
    else
    {
        horizontal_graph
            ->adjacency_matrix[from.node_id][to.node_id][from.layer] = 0;
        horizontal_graph
            ->adjacency_matrix[to.node_id][from.node_id][from.layer] = 0;
    }
}

void removeNode(Horizontal_Graph *horizontal_graph,
                Vertical_Graph *vertical_graph, Node node)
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
        vertical_graph
            ->adjacency_matrix[node.node_id][node.layer][node.layer - 1] =
            0; // Remove edge with below node
        vertical_graph
            ->adjacency_matrix[node.node_id][node.layer - 1][node.layer] = 0;
    }

    if (node.layer != LAYER_COUNT - 1)
    {
        vertical_graph
            ->adjacency_matrix[node.node_id][node.layer][node.layer + 1] =
            0; // Remove edge with above node
        vertical_graph
            ->adjacency_matrix[node.node_id][node.layer + 1][node.layer] = 0;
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

float calculatePathCost(Horizontal_Graph *horizontal_graph,
                        Vertical_Graph *vertical_graph, Path path)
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
            distance +=
                vertical_graph->adjacency_matrix[from][start_layer][end_layer];
        }
        else
        { // use horizontal graph
            distance +=
                horizontal_graph
                    ->adjacency_matrix[from][to]
                                      [start_layer]; // start_layer and
                                                     // end_layer is same
        }
    }

    return distance;
}

void printPath(Path *path, FILE *fp)
{
    // Iterate through all nodes of path
    for (int i = 0; i < path->num_nodes; i++)
    {
        fprintf(fp, "%d %d ", path->nodes[i].node_id, path->nodes[i].layer);
    }
    fprintf(fp, "\n");
}

float calculateMean(float od_pairs_cost[], int num_od_pairs,
                    int num_paths_not_found)
{
    float sum = 0;
    for (int i = 0; i < num_od_pairs; i++)
    {
        if (od_pairs_cost[i] == 0)
        {
            continue;
        }
        sum += od_pairs_cost[i];
    }

    return sum / (float)(num_od_pairs - num_paths_not_found);
}

float calculateSD(float od_pairs_cost[], float mean, int num_od_pairs,
                  int num_paths_not_found)
{
    float values = 0;
    for (int i = 0; i < num_od_pairs; i++)
    {
        if (od_pairs_cost[i] == 0)
        {
            continue;
        }
        values += pow(od_pairs_cost[i] - mean, 2);
    }

    float variance = values / (float)(num_od_pairs - num_paths_not_found);

    // Calculate standard deviation
    float standard_deviation = sqrt(variance);

    return standard_deviation;
}

// Total cost of paths
float totalKSPCost(Path *paths, int K)
{
    float sum = 0;
    // Calculate sum of all path costs
    for (int i = 0; i < K; i++)
    {
        sum += paths[i].cost;
    }

    return sum;
}

// Total edge count of a path list
int calculateTotalEdges(Path *paths, int K)
{
    int num_total_edges = 0;
    for (int i = 0; i < K; i++)
    {
        num_total_edges +=
            paths[i].num_nodes -
            1; // Edge count is 1 less than number of nodes of a path
    }

    return num_total_edges;
}

// Common edges count of a path list
int calculateCommonEdges(Path *paths, int num_edges)
{
    int num_common_edges = 0;
    for (int i = 0; i < num_edges; i++)
    {
        if (edge_frequencies_local[i] > 1)
        {
            num_common_edges += edge_frequencies_local[i];
        }
    }

    return num_common_edges;
}

// Metric 2 cost function
float calculateMetric2Cost(Path *paths, int K, int num_edges)
{
    int num_total_edges = calculateTotalEdges(paths, K);
    int num_common_edges = calculateCommonEdges(paths, num_edges);

    return (float)num_common_edges / (float)num_total_edges;
}

void pathsToFile(Path *paths, int K)
{
    FILE *output_file = fopen("./shortest_paths.txt", "w");
    if (output_file == NULL)
    {
        perror("Error opening file");
        return;
    }

    // Iterate through all paths in k-shortest paths list
    for (int i = 0; i < K; i++)
    {
        // Iterate through all nodes of current path
        for (int j = 0; j < paths[i].num_nodes; j++)
        {
            fprintf(output_file, "%d %d ", paths[i].nodes[j].node_id,
                    paths[i].nodes[j].layer);
        }
        fprintf(output_file, "\n");
    }

    fclose(output_file);
}

// Hash function for the edge
unsigned int hashEdge(Edge edge)
{
    unsigned int hash = 17;
    hash = hash * 31 + edge.start_node_id;
    hash = hash * 37 + edge.start_layer;
    hash = hash * 41 + edge.end_node_id;
    hash = hash * 43 + edge.end_layer;

    return hash;
}

// Function to insert into the edge table
void insertEdge(int start_node_id, int end_node_id, int start_layer,
                int end_layer, int edge_id)
{
    Edge edge = {start_node_id, end_node_id, start_layer, end_layer};
    unsigned int index = hashEdge(edge) % TABLE_SIZE;

    // Check if entry exists at index
    if (edgeTable[index] == NULL)
    {
        // If entry does not exist, create new entry
        edgeTable[index] = (HashEntry *)malloc(sizeof(HashEntry));
        edgeTable[index]->key = edge;
        edgeTable[index]->value = edge_id;
        edgeTable[index]->next = NULL;
    }
    else
    {
        // If entry exists, handle collision by separate chaining
        HashEntry *current = edgeTable[index];
        while (current->next != NULL)
        {
            current = current->next;
        }
        current->next = (HashEntry *)malloc(sizeof(HashEntry));

        current->next->key = edge;
        current->next->value = edge_id;
        current->next->next = NULL;
    }
}

// Function to retrieve edge_id from the edge table given two nodes
int getEdgeId(int node_id1, int node_id2, int layer_1, int layer_2)
{
    Edge edge = {node_id1, node_id2, layer_1, layer_2};
    unsigned int index = hashEdge(edge) % TABLE_SIZE;

    // Check if entry exists at index
    HashEntry *current = edgeTable[index];
    while (current != NULL)
    {
        if (current->key.start_node_id == node_id1 &&
            current->key.start_layer == layer_1 &&
            current->key.end_node_id == node_id2 &&
            current->key.end_layer == layer_2)
        {
            // If the edge is found, return the edge_id
            return current->value;
        }
        current = current->next;
    }

    // If the edge is not found, return -1
    return -1;
}

void updateEdgeFrequencies(Path *paths, int K)
{
    // Edge frequency, pathler burada bir dosyaya edge_id ile de yazdırılabilir
    for (int i = 0; i < K; i++)
    {
        for (int j = 0; j < paths[i].num_nodes - 1; j++)
        {
            Node node_1 = paths[i].nodes[j];
            Node node_2 = paths[i].nodes[j + 1];

            int edge_id = getEdgeId(node_1.node_id, node_2.node_id,
                                    node_1.layer, node_2.layer);

            if (edge_id == -1)
            {
                printf("Edge not found in hash table!\n");
                exit(EXIT_FAILURE);
            }
            edge_frequencies[edge_id - 1]++;
            edge_frequencies_local[edge_id - 1]++;
            // printf("Edge (%d %d) -> (%d %d) with Edge ID: %d ++\n",
            // node_1.node_id, node_1.layer, node_2.node_id, node_2.layer,
            // edge_id);
        }
    }
}

void edgeFrequenciesToFile(int num_edges)
{
    FILE *output_file = fopen("./edge_frequencies.txt", "w");
    if (output_file == NULL)
    {
        perror("Error opening file");
        return;
    }

    for (int i = 0; i < num_edges; i++)
    {
        if (edge_frequencies[i] == 0)
        {
            continue;
        }
        int freq = edge_frequencies[i];
        int edge_id = i + 1;
        fprintf(output_file, "%d %d\n", edge_id, freq);
    }

    fclose(output_file);
}

int checkEdgeFrequencies(Path *path, LimitedEdge *limited_edges,
                         Horizontal_Graph *copy_horizontal_graph,
                         Vertical_Graph *copy_vertical_graph,
                         Horizontal_Graph *horizontal_graph,
                         Vertical_Graph *vertical_graph,
                         int num_limited_edges)
{
    int num_removed_edges = 0;
    // Check the path
    for (int j = 0; j < path->num_nodes - 1; j++)
    {
        Node node_1 = path->nodes[j];
        Node node_2 = path->nodes[j + 1];

        int edge_id = getEdgeId(node_1.node_id, node_2.node_id, node_1.layer,
                                node_2.layer);
        // Iterate through limited edges
        for (int i = 0; i < num_limited_edges; i++)
        {
            if (limited_edges[i].edge_id == edge_id &&
                edge_frequencies[edge_id - 1] >= limited_edges[i].limit)
            {
                // Remove edge from graph permanently
                removeEdge(copy_horizontal_graph, copy_vertical_graph, node_1,
                           node_2);
                removeEdge(horizontal_graph, vertical_graph, node_1, node_2);
                num_removed_edges++;
                break;
            }
        }
    }
    return num_removed_edges;
}

int checkEdgeLimit(Path *path, LimitedEdge *limited_edges,
                   int num_limited_edges)
{
    int is_edge_limit = 0;
    // Check the path
    for (int j = 0; j < path->num_nodes - 1; j++)
    {
        Node node_1 = path->nodes[j];
        Node node_2 = path->nodes[j + 1];

        int edge_id = getEdgeId(node_1.node_id, node_2.node_id, node_1.layer,
                                node_2.layer);
        // Iterate through limited edges
        for (int i = 0; i < num_limited_edges; i++)
        {
            if (limited_edges[i].edge_id == edge_id &&
                edge_frequencies[edge_id - 1] >= limited_edges[i].limit)
            {
                is_edge_limit++;
                return is_edge_limit;
            }
        }
    }
    return is_edge_limit;
}

// Check if path exceeds RMAX
int checkRangeExceed(Horizontal_Graph *horizontal_graph,
                     Vertical_Graph *vertical_graph, Path *path)
{
    int is_exceed_range;
    float distance = calculatePathCost(horizontal_graph, vertical_graph, *path);

    if (R_MAX < distance)
    {
        is_exceed_range = 1;
    }
    else
    {
        is_exceed_range = 0;
    }

    return is_exceed_range;
}

// Check if fligt time exceeds TMAX
int checkEnduranceExceed(Horizontal_Graph *horizontal_graph,
                         Vertical_Graph *vertical_graph, Path *path)
{
    int is_exceed_endurance = 0;

    float edge_distance;
    float edge_endurance = 0;
    for (int i = 0; i < path->num_nodes - 1; i++)
    {
        edge_distance = 0;

        int from = path->nodes[i].node_id;
        int to = path->nodes[i + 1].node_id;

        int start_layer = path->nodes[i].layer;
        int end_layer = path->nodes[i + 1].layer;

        // Check if it is vertical edge, if yes use vertical_graph
        if (start_layer != end_layer)
        {
            edge_distance =
                vertical_graph->adjacency_matrix[from][start_layer][end_layer];
            edge_endurance += edge_distance / VERTICAL_SPEED;
        }
        else
        { // use horizontal graph
            edge_distance =
                horizontal_graph
                    ->adjacency_matrix[from][to]
                                      [start_layer]; // start_layer and
                                                     // end_layer is same
            edge_endurance += edge_distance / HORIZONTAL_SPEED;
        }
    }
    if (T_MAX < edge_endurance)
    {
        // Flight time exceeds endurance
        is_exceed_endurance = 1;
    }

    return is_exceed_endurance;
}

void freePaths(Path *paths, int K)
{
    // Free paths and nodes in them
    for (int i = 0; i < K; i++)
    {
        free(paths[i].nodes);
    }
    free(paths);
}

// Dijkstra algorithm to find the shortest path from source to destination
Path dijkstra(Horizontal_Graph *horizontal_graph,
              Vertical_Graph *vertical_graph, Node source, Node destination)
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

        // Update distance values of adjacent vertices of selected vertex
        // (horizontal)
        for (int i = 0; i < num_nodes; i++)
        {
            if (!visited[i][min_layer] &&
                horizontal_graph->adjacency_matrix[min_node][i][min_layer] >
                    0 &&
                !(fabs(FLT_MAX - distance[min_node][min_layer]) < 0.0001) &&
                distance[min_node][min_layer] +
                        horizontal_graph
                            ->adjacency_matrix[min_node][i][min_layer] <
                    distance[i][min_layer])
            {
                distance[i][min_layer] =
                    distance[min_node][min_layer] +
                    horizontal_graph->adjacency_matrix[min_node][i][min_layer];
                prev[i][min_layer].node_id = min_node;
                prev[i][min_layer].layer = min_layer;
            }
        }

        // Update distance values of adjacent vertices of selected vertex
        // (vertical)
        if (min_layer == 0)
        { // Check same node just in upper layer if layer is
          // 0 (check layer 1)
            if (!visited[min_node][1] &&
                vertical_graph->adjacency_matrix[min_node][0][1] > 0 &&
                !(fabs(FLT_MAX - distance[min_node][min_layer]) < 0.0001) &&
                distance[min_node][min_layer] +
                        vertical_graph->adjacency_matrix[min_node][0][1] <
                    distance[min_node][1])
            {
                distance[min_node][1] =
                    distance[min_node][min_layer] +
                    vertical_graph->adjacency_matrix[min_node][0][1];
                prev[min_node][1].node_id = min_node;
                prev[min_node][1].layer = min_layer;
            }
        }
        else if (min_layer ==
                 LAYER_COUNT -
                     1)
        { // Check same node just in lower layer ([LAYER_COUNT
          // - 2] since [LAYER_COUNT - 1] is top)
            if (!visited[min_node][LAYER_COUNT - 2] &&
                vertical_graph->adjacency_matrix[min_node][LAYER_COUNT - 1]
                                                [LAYER_COUNT - 2] > 0 &&
                !(fabs(FLT_MAX - distance[min_node][min_layer]) < 0.001) &&
                distance[min_node][min_layer] +
                        vertical_graph
                            ->adjacency_matrix[min_node][LAYER_COUNT - 1]
                                              [LAYER_COUNT - 2] <
                    distance[min_node][LAYER_COUNT - 2])
            {
                distance[min_node][LAYER_COUNT - 2] =
                    distance[min_node][min_layer] +
                    vertical_graph->adjacency_matrix[min_node][LAYER_COUNT - 1]
                                                    [LAYER_COUNT - 2];
                prev[min_node][LAYER_COUNT - 2].node_id = min_node;
                prev[min_node][LAYER_COUNT - 2].layer = min_layer;
            }
        }
        else
        { // Check same node in upper and lower layers
            // upper
            if (!visited[min_node][min_layer + 1] &&
                vertical_graph->adjacency_matrix[min_node][min_layer]
                                                [min_layer + 1] > 0 &&
                !(fabs(FLT_MAX - distance[min_node][min_layer]) < 0.0001) &&
                distance[min_node][min_layer] +
                        vertical_graph->adjacency_matrix[min_node][min_layer]
                                                        [min_layer + 1] <
                    distance[min_node][min_layer + 1])
            {
                distance[min_node][min_layer + 1] =
                    distance[min_node][min_layer] +
                    vertical_graph
                        ->adjacency_matrix[min_node][min_layer][min_layer + 1];
                prev[min_node][min_layer + 1].node_id = min_node;
                prev[min_node][min_layer + 1].layer = min_layer;
            }
            // lower
            if (!visited[min_node][min_layer - 1] &&
                vertical_graph->adjacency_matrix[min_node][min_layer]
                                                [min_layer - 1] > 0 &&
                !(fabs(FLT_MAX - distance[min_node][min_layer]) < 0.0001) &&
                distance[min_node][min_layer] +
                        vertical_graph->adjacency_matrix[min_node][min_layer]
                                                        [min_layer - 1] <
                    distance[min_node][min_layer - 1])
            {
                distance[min_node][min_layer - 1] =
                    distance[min_node][min_layer] +
                    vertical_graph
                        ->adjacency_matrix[min_node][min_layer][min_layer - 1];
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
    while (prev[current_node][current_layer].node_id != -1 &&
           prev[current_node][current_layer].layer != -1)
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

void saveEdgeFrequenciesToFile(int *edge_frequencies_local, int num_edges, int source_id, int destination_id)
{
    char filename[50];
    snprintf(filename, sizeof(filename), "./edge_frequencies_%d_to_%d.txt", source_id, destination_id);

    FILE *output_file = fopen(filename, "w");
    if (output_file == NULL)
    {
        perror("Error opening file");
        return;
    }

    for (int i = 0; i < num_edges; i++)
    {
        if (edge_frequencies_local[i] == 0)
        {
            continue;
        }
        int freq = edge_frequencies_local[i];
        int edge_id = i + 1;
        fprintf(output_file, "%d %d\n", edge_id, freq);
    }

    fclose(output_file);
}

void resetEdgeFrequencies(int *edge_frequencies_local, int num_edges)
{
    memset(edge_frequencies_local, 0, num_edges * sizeof(int));
}

void updateEdgeUsageCount(Path *paths, int K, int *edge_usage_count, int num_edges)
{
    // Temporary array to mark if an edge is used in the current path
    int *edge_used_in_path = (int *)malloc(num_edges * sizeof(int));

    for (int i = 0; i < K; i++)
    {
        // Reset the temporary array for each path
        memset(edge_used_in_path, 0, num_edges * sizeof(int));

        for (int j = 0; j < paths[i].num_nodes - 1; j++)
        {
            Node node_1 = paths[i].nodes[j];
            Node node_2 = paths[i].nodes[j + 1];

            int edge_id = getEdgeId(node_1.node_id, node_2.node_id, node_1.layer, node_2.layer);
            if (edge_id != -1 && !edge_used_in_path[edge_id - 1])
            {
                edge_usage_count[edge_id - 1]++;
                edge_used_in_path[edge_id - 1] = 1;
            }
        }
    }
    free(edge_used_in_path);
}

void saveEdgeUsageCountToFile(int *edge_usage_count, int num_edges, int source_id, int destination_id, int total_paths)
{
    char filename[50];
    snprintf(filename, sizeof(filename), "./edge_usage_count_%d_to_%d.txt", source_id, destination_id);

    FILE *output_file = fopen(filename, "w");
    if (output_file == NULL)
    {
        perror("Error opening file");
        return;
    }

    for (int i = 0; i < num_edges; i++)
    {
        if (edge_usage_count[i] == 0)
        {
            continue;
        }
        int count = edge_usage_count[i];
        int edge_id = i + 1;
        float usage_ratio = ((float)count / total_paths) * 100; // Calculate usage ratio
        fprintf(output_file, "%d %d %.2f%%\n", edge_id, count, usage_ratio);
    }

    fclose(output_file);
}

Path *yenKShortestPaths(int (*calculatePathSimilarity)(Horizontal_Graph *,
                                                       Vertical_Graph *, Path *,
                                                       Path *, int, float *),
                        Horizontal_Graph *horizontal_graph,
                        Vertical_Graph *vertical_graph,
                        Horizontal_Graph *horizontal_graph_length,
                        Vertical_Graph *vertical_graph_length, Node source,
                        Node destination, int K, int *num_paths_in_A, int num_edges)
{
    // Original matrices (will be used to restore the graph later)
    Horizontal_Graph *copy_horizontal_graph =
        copyHorizontalGraph(horizontal_graph);
    Vertical_Graph *copy_vertical_graph = copyVerticalGraph(vertical_graph);

    // Reset edge frequencies for the current OD pair
    resetEdgeFrequencies(edge_frequencies_local, num_edges);

    // Array to store K shortest paths
    Path *A = (Path *)malloc(K * sizeof(Path));

    // FILE to help visualize yen algorithm
    FILE *output_file = fopen("./yen_steps.txt", "w");

    // Determine the shortest path from the source to the sink
    A[0] = dijkstra(horizontal_graph, vertical_graph, source, destination);

    // Print shortest path to a file
    printPath(&A[0], output_file);

    if (A[0].num_nodes <= 1)
    {
        printf("Shortest path (A[0]) has 1 or less nodes.\n");
        return NULL;
    }

    // Update edge frequencies for the first time using shortest path
    updateEdgeFrequencies(&A[0], 1);
    // Initialize the set to store the potential kth shortest path
    Path *B = (Path *)malloc(MAX_PATHS * sizeof(Path));

    int num_paths_in_B = 0;

    int k;
    for (k = 1; k < K;)
    {
        // The spur node ranges from the first node to the next to last node in
        // the previous k-shortest path
        for (int i = 0; i < A[k - 1].num_nodes - 1; i++)
        {
            // Spur node is retrieved from the previous k-shortest path, k − 1
            Node spurNode = A[k - 1].nodes[i];

            // Print the spurNode
            fprintf(output_file, "%d %d,", spurNode.node_id, spurNode.layer);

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
            rootPath.cost =
                calculatePathCost(horizontal_graph, vertical_graph, rootPath);

            // Remove the links that are part of the previous shortest paths
            // which share the same root path
            for (int j = 0; j < k; j++)
            {
                if (A[j].num_nodes >= rootPath.num_nodes &&
                    (memcmp(A[j].nodes, rootPath.nodes,
                            rootPath.num_nodes * sizeof(Node)) == 0))
                {
                    removeEdge(horizontal_graph, vertical_graph, A[j].nodes[i],
                               A[j].nodes[i + 1]);
                    // Print removed edge(just node)
                    if (j == k - 1)
                    {
                        fprintf(output_file, "%d %d,",
                                A[j].nodes[i + 1].node_id,
                                A[j].nodes[i + 1].layer);
                    }
                    else
                    {
                        fprintf(output_file, "%d %d ",
                                A[j].nodes[i + 1].node_id,
                                A[j].nodes[i + 1].layer);
                    }
                }
            }

            // Remove nodes in the root path except the spur node
            for (int i = 0; i < rootPath.num_nodes - 1; i++)
            {
                removeNode(horizontal_graph, vertical_graph, rootPath.nodes[i]);
            }

            // Calculate the spur path from the spur node to the sink
            Path spurPath = dijkstra(horizontal_graph, vertical_graph, spurNode,
                                     destination);

            // Checking if any spur path is found
            if (spurPath.num_nodes <= 1)
            {
                // Print '-' to indicate no new potential path is found
                fprintf(output_file, "-\n");
                // restore and continue
                restoreHorizontalGraph(horizontal_graph, copy_horizontal_graph);
                restoreVerticalGraph(vertical_graph, copy_vertical_graph);
                free(rootPath.nodes);
                free(spurPath.nodes);
                continue;
            }

            Path totalPath;
            totalPath.num_nodes = rootPath.num_nodes + spurPath.num_nodes - 1;
            totalPath.nodes =
                (Node *)malloc(totalPath.num_nodes * sizeof(Node));
            totalPath.cost = rootPath.cost + spurPath.cost;

            // Entire path is made up of the root path and spur path
            for (int j = 0; j < rootPath.num_nodes; j++)
            {
                totalPath.nodes[j] = rootPath.nodes[j];
            }
            for (int j = 1; j < spurPath.num_nodes;
                 j++)
            { // j=1 because spur node in both paths(root path and
              // spur path).
                totalPath.nodes[j + rootPath.num_nodes - 1] = spurPath.nodes[j];
            }

            // Print the potential path
            printPath(&totalPath, output_file);

            // Add the potential k-shortest path to the heap if not in B.
            int path_exists = 0;
            for (int i = 0; i < num_paths_in_B; i++)
            {
                if (B[i].num_nodes == totalPath.num_nodes)
                {
                    if (memcmp(B[i].nodes, totalPath.nodes,
                               totalPath.num_nodes * sizeof(Node)) == 0)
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
            free(spurPath.nodes);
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

        int deleted_paths = 0;
        int is_exceed_endurance = checkEnduranceExceed(
            horizontal_graph_length, vertical_graph_length, &B[0]);

        // Check lowest cost path if it exceeds TMAX
        while (is_exceed_endurance)
        {
            deleted_paths++;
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

            is_exceed_endurance = checkEnduranceExceed(
                horizontal_graph_length, vertical_graph_length, &B[0]);
        }

        if (num_paths_in_B == 0)
        {
            // printf("No more paths in B! %d paths deleted.(Endurance
            // Limit)\n\n",deleted_paths);
            break;
        }

        deleted_paths = 0;
        int is_exceed_range = checkRangeExceed(horizontal_graph_length,
                                               vertical_graph_length, &B[0]);
        // Check lowest cost path if it exceeds RMAX
        while (is_exceed_range)
        {
            deleted_paths++;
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

            is_exceed_range = checkRangeExceed(horizontal_graph_length,
                                               vertical_graph_length, &B[0]);
        }

        if (num_paths_in_B == 0)
        {
            printf("No more paths in B! %d paths deleted.(RangeLimit)\n\n",
                   deleted_paths);
            break;
        }

        float min_sim = FLT_MAX;
        float avg_sim;

        Path temp_path;
        temp_path.nodes = NULL;

        // Check lowest cost path similarity with all paths in A
        int is_similar = calculatePathSimilarity(
            horizontal_graph, vertical_graph, A, &B[0], k,
            &avg_sim); // there are k paths in A currently(A => K - shortest
                       // path list)

        while (is_similar)
        {
            if (avg_sim < min_sim)
            {
                min_sim = avg_sim;
                if (temp_path.nodes != NULL)
                {
                    free(temp_path.nodes);
                }
                temp_path.num_nodes = B[0].num_nodes;
                temp_path.cost = B[0].cost;
                temp_path.nodes = (Node *)malloc(B[0].num_nodes * sizeof(Node));
                memcpy(temp_path.nodes, B[0].nodes,
                       B[0].num_nodes * sizeof(Node));
            }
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

            is_similar = calculatePathSimilarity(
                horizontal_graph, vertical_graph, A, &B[0], k, &avg_sim);
        }

        if (num_paths_in_B == 0)
        {
            A[k].cost = temp_path.cost;
            A[k].num_nodes = temp_path.num_nodes;
            A[k].nodes = (Node *)malloc(temp_path.num_nodes * sizeof(Node));
            memcpy(A[k].nodes, temp_path.nodes,
                   temp_path.num_nodes * sizeof(Node));
            // printf("No more paths in B!(Similarity)\n\n");
        }
        else
        {
            // Add the lowest cost path becomes the k-shortest path.
            A[k].cost = B[0].cost;
            A[k].num_nodes = B[0].num_nodes;
            A[k].nodes = (Node *)malloc(B[0].num_nodes * sizeof(Node));
            memcpy(A[k].nodes, B[0].nodes, B[0].num_nodes * sizeof(Node));

            // Remove the lowest cost path from B, (shift)
            free(B[0].nodes);
            for (int i = 1; i < num_paths_in_B; i++)
            {
                B[i - 1] = B[i];
            }
            num_paths_in_B--;
        }

        // Update edge frequencies
        updateEdgeFrequencies(&A[k], 1);

        if (temp_path.nodes != NULL)
        {
            free(temp_path.nodes);
        }

        // Print the next shortest path
        printPath(&A[k], output_file);

        k++; // New path in A
    }

    // Save edge frequencies for the current OD pair
    saveEdgeFrequenciesToFile(edge_frequencies_local, num_edges, source.node_id, destination.node_id);

    // Create and reset edge usage count array
    int *edge_usage_count = (int *)malloc(num_edges * sizeof(int));
    memset(edge_usage_count, 0, num_edges * sizeof(int));

    // Update edge usage count
    updateEdgeUsageCount(A, *num_paths_in_A, edge_usage_count, num_edges);

    // Save edge usage count to file
    saveEdgeUsageCountToFile(edge_usage_count, num_edges, source.node_id, destination.node_id, *num_paths_in_A);

    // Free edge usage count array
    free(edge_usage_count);

    // Free memory
    for (int i = 0; i < num_paths_in_B; i++)
    {
        free(B[i].nodes);
    }
    free(B);
    freeHorizontalGraph(copy_horizontal_graph);
    freeVerticalGraph(copy_vertical_graph);

    *num_paths_in_A = k;

    // Close output file
    fclose(output_file);

    // printf("Number of similar paths added: %d\n", num_similar_paths_added);

    // return k-shortest-paths (at most k)
    printf("Num paths: %d\n\n", *num_paths_in_A);
    return A;
}

int main()
{
    // Input file
    FILE *input_file;
    char input_filename[] = "../Graph2/2018_114.txt";

    // Open input file
    input_file = fopen(input_filename, "r");
    if (input_file == NULL)
    {
        perror("Error opening input file.");
        return 1;
    }

    int num_nodes = 114;  // hardcoded, change with actual number of nodes
    int num_edges = 2018; // hardcoded, change with actual number of edges

    // For cost version
    Horizontal_Graph *horizontal_graph = initializeHorizontalGraph(num_nodes, num_edges);
    Vertical_Graph *vertical_graph = initializeVerticalGraph(num_nodes, num_edges);

    // For length version
    Horizontal_Graph *horizontal_graph_length = initializeHorizontalGraph(num_nodes, num_edges);
    Vertical_Graph *vertical_graph_length = initializeVerticalGraph(num_nodes, num_edges);

    int edge_id, start_node, end_node, start_layer, end_layer, edge_type;
    float length, total_cost, flight_cost, noise_cost;

    // Read edges from input file
    while (fscanf(input_file, "%d %d %d %d %d %d %f %f %f %f", &edge_id, &start_node, &end_node, &start_layer, &end_layer, &edge_type, &length, &flight_cost, &noise_cost, &total_cost) == 10)
    {
        if (edge_type != 0)
        { // Add Vertical edge
            addVerticalEdge(vertical_graph, start_node, start_layer, end_layer, total_cost);
            // Add Vertical edge for length version
            addVerticalEdge(vertical_graph_length, start_node, start_layer, end_layer, length);
        }
        else
        { // Add Horizontal edge
            addHorizontalEdge(horizontal_graph, start_node, end_node, start_layer, total_cost);
            // Add Horizontal edge for length version
            addHorizontalEdge(horizontal_graph_length, start_node, end_node, start_layer, length);
        }
        // Insert edge with edge_id to hash table, we will use it while calculating edge frequencies
        insertEdge(start_node, end_node, start_layer, end_layer, edge_id);
    }

    fclose(input_file); // Close the file

    // Create an array of sources
    Node sources[] = {{0, 0}, {1, 0}, {3, 0}, {4, 0}, {6, 0}, {2, 1}, {5, 1}};
    // Create an array of destinations
    Node destinations[] = {{7, 0}, {11, 0}, {14, 0}, {15, 0}, {17, 0}, {18, 0}, {8, 1}, {9, 1}, {10, 2}, {12, 3}, {16, 3}, {13, 4}};
    int num_sources = sizeof(sources) / sizeof(sources[0]);
    int num_destinations = sizeof(destinations) / sizeof(destinations[0]);

    // Source and Destination nodes {node ID, layer}
    Node source = {0, 0};
    Node destination = {13, 4};

    int num_paths_in_A; // How many paths are stored in A, could be less than expected k value
    int num_k_shortest_paths = 15;

    int num_od_pairs = num_sources * num_destinations; // Total number of OD pairs

    float metric1_od_pairs_cost[num_od_pairs]; // Total cost of k paths of each OD pair, Metric 1
    float metric2_od_pairs_cost[num_od_pairs]; // Cost according to metric 2

    float sum = 0; // Metric 1
    int num_paths_not_found = 0;
    // Iterate through each source-destination pair and run the Yen algorithm
    int k = 0;
    for (int i = 0; i < num_sources; i++)
    {
        for (int j = 0; j < num_destinations; j++)
        {
            // Reset edge frequencies for the current OD pair
            resetEdgeFrequencies(edge_frequencies_local, num_edges);

            // Yen's algorithm
            Path *k_shortest_paths = yenKShortestPaths(
                calculatePathSimilarity, horizontal_graph, vertical_graph,
                horizontal_graph_length, vertical_graph_length, sources[i],
                destinations[j], num_k_shortest_paths, &num_paths_in_A, num_edges);
            if (k_shortest_paths == NULL)
            {
                metric1_od_pairs_cost[k] = 0;
                metric2_od_pairs_cost[k] = 0;
                k++;
                num_paths_not_found++;
                continue;
            }

            sum = totalKSPCost(k_shortest_paths, num_paths_in_A);

            metric1_od_pairs_cost[k] = sum;
            metric2_od_pairs_cost[k] = calculateMetric2Cost(k_shortest_paths, num_paths_in_A, num_edges);
            k++;
            // Save edge frequencies for the current OD pair
            saveEdgeFrequenciesToFile(edge_frequencies_local, num_edges, sources[i].node_id, destinations[j].node_id);

            // Free paths
            freePaths(k_shortest_paths, num_paths_in_A);
        }
    }

    printf("Paths not found: %d\n\n", num_paths_not_found);

    // Metric 1
    float metric1_mean = calculateMean(metric1_od_pairs_cost, num_od_pairs, num_paths_not_found);
    float metric1_standard_deviation = calculateSD(metric1_od_pairs_cost, metric1_mean, num_od_pairs, num_paths_not_found);

    printf("Metric 1 Mean: %f\n", metric1_mean);
    printf("Metric 1 Standard Deviation: %f\n", metric1_standard_deviation);

    printf("\n\n");

    // Metric 2
    float metric2_mean = calculateMean(metric2_od_pairs_cost, num_od_pairs, num_paths_not_found);
    float metric2_standard_deviation = calculateSD(metric2_od_pairs_cost, metric2_mean, num_od_pairs, num_paths_not_found);

    printf("Metric 2 Mean: %f\n", metric2_mean);
    printf("Metric 2 Standard Deviation: %f\n", metric2_standard_deviation);

    // edgeFrequenciesToFile(num_edges);

    /*
    // Yen's algorithm
    Path *k_shortest_paths = yenKShortestPaths(
        calculatePathSimilarity2, horizontal_graph, vertical_graph, source,
        destination, num_k_shortest_paths, &num_paths_in_A, limited_edges,
        num_limited_edges);

    // Calculate mean and standard deviation of path costs from k-shortest paths list
    float mean = calculateMean(k_shortest_paths, num_paths_in_A);
    float standard_deviation = calculateSD(k_shortest_paths, mean, num_paths_in_A);

    // Print k-shortest paths
    printf("\nShortest paths from Node %d(Layer %d) to Node %d(Layer %d), Min: "
           "%f, Max: %f, "
           "Mean: %f, Standard Deviation: %f\n",
           source.node_id, source.layer, destination.node_id, destination.layer,
           k_shortest_paths[0].cost, k_shortest_paths[num_paths_in_A - 1].cost,
           mean, standard_deviation);

    for (int k = 0; k < num_paths_in_A; k++) {
        printf("-----Path %d(Cost: %f, Vertices: %d):-----\n", k +
    */

    edgeFrequenciesToFile(num_edges);
    return 0;
}