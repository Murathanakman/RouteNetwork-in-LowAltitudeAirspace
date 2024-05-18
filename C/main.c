#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

typedef enum
{
  HORIZONTAL,
  UPWARD,
  DOWNWARD
} EdgeType;

typedef enum
{
  layer0,
  layer1,
  layer2,
  layer3,
  layer4,
} Layer;

typedef struct Node
{
  int id;
  Layer layer;
} Node;

typedef struct Path
{
  int id;
  int *nodeIDs;
  int *edgeIDs;
  int numNodes;
  int numEdges;
  double length;    // Path uzunluğu
  double cost;      // Path maliyeti,
  double noiseCost; // Path gürültü maliyeti
} Path;

typedef struct Edge
{
  int id;
  int startNodeID;
  int endNodeID;
  Layer startLayer;
  Layer endLayer;
  EdgeType type;
  double length;    // Kenar uzunluğu
  double cost;      // Kenar maliyeti,
  double noiseCost; // Kenar gürültü maliyeti
} Edge;

typedef struct UAV
{
  double Rmax; // UAV'nin maksimum menzili
  double Tmax; // UAV'nin maksimum uçuş süresi
} UAV;

typedef struct Graph
{
  int numNodes;
  Node *nodes;
  int numEdges;
  Edge *edges;
} Graph;

void addNode(Graph *graph, Node newNode)
{
  graph->nodes = realloc(graph->nodes, (graph->numNodes + 1) * sizeof(Node));
  graph->nodes[graph->numNodes] = newNode;
  graph->numNodes++;
}

void addEdge(Graph *graph, int id, int startNodeID, int endNodeID, Layer startLayer, Layer endLayer, EdgeType type, double length, double cost, double noiseCost)
{
  Edge *newEdges = realloc(graph->edges, (graph->numEdges + 1) * sizeof(Edge));
  if (!newEdges)
  {
    fprintf(stderr, "Memory allocation failed.\n");
    return; // Or handle the error as needed
  }
  graph->edges = newEdges;
  graph->edges[graph->numEdges++] = (Edge){id, startNodeID, endNodeID, startLayer, endLayer, type, length, cost, noiseCost};
}

void initializeGraph(Graph *graph)
{
  graph->numNodes = 0;
  graph->nodes = NULL;
  graph->numEdges = 0;
  graph->edges = NULL;
}

void freeGraph(Graph *graph)
{
  free(graph->nodes);
  free(graph->edges);
  graph->numNodes = 0;
  graph->numEdges = 0;
}

// Dikey kenarları dosyadan okuyup grafa ekleyen fonksiyon
void loadVerticalEdgesFromFile(Graph *graph, const char *filename, EdgeType type, double length)
{
  FILE *file = fopen(filename, "r");
  if (!file)
  {
    fprintf(stderr, "Dosya açılamadı: %s\n", filename);
    return;
  }

  int id, startNodeID, endNodeID;
  Layer startLayer, endLayer;
  int cost, noiseCost;

  // fscanf ile okuma, sabit type, length ve cost değerlerini fonksiyon parametreleri olarak kullanır
  while (fscanf(file, "%d %d %d %d %d %d %d", &id, &startNodeID, &endNodeID, &startLayer, &endLayer, &cost, &noiseCost) == 7)
  {
    addEdge(graph, id, startNodeID, endNodeID, startLayer, endLayer, type, length, cost, noiseCost);
  }

  fclose(file);
}

// Yatay kenarları dosyadan okuyup grafa ekleyen fonksiyon
void loadHorizontalEdgesFromFile(Graph *graph, const char *filename, Layer startLayer, Layer endLayer, EdgeType type)
{
  FILE *file = fopen(filename, "r");
  if (!file)
  {
    fprintf(stderr, "Dosya açılamadı: %s\n", filename);
    return;
  }

  int id, startNodeID, endNodeID;
  int cost, noiseCost;
  double length;

  // fscanf ile okuma, sabit type, length ve cost değerlerini fonksiyon parametreleri olarak kullanır
  while (fscanf(file, "%d %d %d %d %d %lf", &id, &startNodeID, &endNodeID, &cost, &noiseCost, &length) == 6)
  {
    addEdge(graph, id, startNodeID, endNodeID, startLayer, endLayer, type, length, cost, noiseCost);
  }

  fclose(file);
}

void loadNodesFromFile(Graph *graph, const char *filename, Layer layer)
{
  FILE *file = fopen(filename, "r");
  if (!file)
  {
    fprintf(stderr, "Dosya açılamadı: %s\n", filename);
    return;
  }

  int id;
  while (fscanf(file, "%d", &id) == 1)
  {
    Node newNode = {id, layer};
    addNode(graph, newNode);
  }

  fclose(file);
}

// Graph yapısındaki tüm edge'lerin cost değerlerini güncelleyen fonksiyon
void updateEdgeCosts(Graph *graph)
{
  double u = 1;
  double h = 0.005;
  double d = 0.5;

  for (int i = 0; i < graph->numEdges; i++)
  {
    Edge *edge = &graph->edges[i];
    // edge->cost = ...; // Modelinize göre edge maliyetini hesaplayın
    if (edge->type == HORIZONTAL)
    {
      edge->cost = h * edge->length;
    }
    else
    {
      if (edge->type == UPWARD)
      {
        edge->cost = u * edge->length;
      }
      else
      {
        edge->cost = d * edge->length;
      }
    }
  }
}

int main()
{
  Graph graph;
  initializeGraph(&graph);

  loadNodesFromFile(&graph, "../Python/Outputs/layer_0_nodes.txt", layer0);
  loadNodesFromFile(&graph, "../Python/Outputs/layer_1_nodes.txt", layer1);
  loadNodesFromFile(&graph, "../Python/Outputs/layer_2_nodes.txt", layer2);
  loadNodesFromFile(&graph, "../Python/Outputs/layer_3_nodes.txt", layer3);
  loadNodesFromFile(&graph, "../Python/Outputs/layer_4_nodes.txt", layer4);

  printf("Graf %d düğüm içermekte.\n", graph.numNodes);

  loadVerticalEdgesFromFile(&graph, "../C/Datasetv1/Upward_edges.txt", UPWARD, 7.62);
  // loadVerticalEdgesFromFile(&graph, "../C/Datasetv1/Downward_edges.txt", DOWNWARD, 7.62);
  //  loadHorizontalEdgesFromFile(&graph, "../C/Datasetv2/layer_0_edges.txt", layer0, layer0, HORIZONTAL);
  //  loadHorizontalEdgesFromFile(&graph, "../C/Datasetv2/layer_1_edges.txt", layer1, layer1, HORIZONTAL);
  //  loadHorizontalEdgesFromFile(&graph, "../C/Datasetv2/layer_2_edges.txt", layer2, layer2, HORIZONTAL);
  //  loadHorizontalEdgesFromFile(&graph, "../C/Datasetv2/layer_3_edges.txt", layer3, layer3, HORIZONTAL);
  //  loadHorizontalEdgesFromFile(&graph, "../C/Datasetv2/layer_4_edges.txt", layer4, layer4, HORIZONTAL);

  printf("Graf %d edge içermekte.\n", graph.numEdges);

  // Update edge costs
  updateEdgeCosts(&graph);

  // Print all edges in output3.txt in the graph
  FILE *output3 = fopen("Datasetsv2/output3.txt", "w");
  for (int i = 0; i < graph.numEdges; i++)
  {
    Edge edge = graph.edges[i];
    fprintf(output3, "%d %d %d %d %d %d %.2f %.2f %.2f\n", edge.id, edge.startNodeID, edge.endNodeID, edge.startLayer, edge.endLayer, edge.type, edge.length, edge.cost, edge.noiseCost);
  }
  fclose(output3);
  freeGraph(&graph);

  return 0;
}
