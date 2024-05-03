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
  double length; // Path uzunluğu
  double cost;   // Path maliyeti, modelinize göre hesaplanacak
} Path;

typedef struct Edge
{
  int id;
  int startNodeID;
  Layer startLayer;
  int endNodeID;
  Layer endLayer;
  EdgeType type;
  double length; // Kenar uzunluğu
  double cost;   // Kenar maliyeti, modelinize göre hesaplanacak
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

void addEdge(Graph *graph, int id, int startNodeID, int endNodeID, Layer startLayer, Layer endLayer, EdgeType type, double length, double cost)
{
  Edge newEdge = {id, startNodeID, endNodeID, startLayer, endLayer, type, length, cost};
  graph->edges = realloc(graph->edges, (graph->numEdges + 1) * sizeof(Edge));
  graph->edges[graph->numEdges] = newEdge;
  graph->numEdges++;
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
void loadVerticalEdgesFromFile(Graph *graph, const char *filename, EdgeType type, double length, double cost)
{
  FILE *file = fopen(filename, "r");
  if (!file)
  {
    fprintf(stderr, "Dosya açılamadı: %s\n", filename);
    return;
  }

  int id, startNodeID, endNodeID;
  Layer startLayer, endLayer;

  // fscanf ile okuma, sabit type, length ve cost değerlerini fonksiyon parametreleri olarak kullanır
  while (fscanf(file, "%d %d %d %d %d", &id, &startNodeID, &endNodeID, &startLayer, &endLayer) == 5)
  {
    addEdge(graph, id, startNodeID, endNodeID, startLayer, endLayer, type, length, cost);
  }

  fclose(file);
}

// Yatay kenarları dosyadan okuyup grafa ekleyen fonksiyon
void loadHorizontalEdgesFromFile(Graph *graph, const char *filename, Layer startLayer, Layer endLayer, EdgeType type, double cost)
{
  FILE *file = fopen(filename, "r");
  if (!file)
  {
    fprintf(stderr, "Dosya açılamadı: %s\n", filename);
    return;
  }

  int id, startNodeID, endNodeID;
  double length;

  // fscanf ile okuma, sabit type, length ve cost değerlerini fonksiyon parametreleri olarak kullanır
  while (fscanf(file, "%d %d %d %lf", &id, &startNodeID, &endNodeID, &length) == 4)
  {
    addEdge(graph, id, startNodeID, endNodeID, startLayer, endLayer, type, length, cost);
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

typedef struct EdgeNode
{
  int vertex;            // Bitiş düğümü
  double cost;           // Bu kenarın maliyeti
  struct EdgeNode *next; // Sonraki kenar
} EdgeNode;

typedef struct
{
  int numVertices;
  EdgeNode **adjList; // Komşuluk listesi
} AdjListGraph;

void addEdgeToAdjList(AdjListGraph *graph, int src, int dest, double cost)
{
  EdgeNode *newNode = (EdgeNode *)malloc(sizeof(EdgeNode));
  newNode->vertex = dest;
  newNode->cost = cost;
  newNode->next = graph->adjList[src];
  graph->adjList[src] = newNode;
}

void buildAdjListGraph(AdjListGraph *adjGraph, Graph *origGraph)
{
  adjGraph->numVertices = origGraph->numNodes;
  adjGraph->adjList = (EdgeNode **)malloc(adjGraph->numVertices * sizeof(EdgeNode *));
  for (int i = 0; i < adjGraph->numVertices; i++)
  {
    adjGraph->adjList[i] = NULL;
  }

  for (int i = 0; i < origGraph->numEdges; i++)
  {
    Edge edge = origGraph->edges[i];
    int srcIndex = edge.startNodeID; // Assumption: node IDs are 0-indexed and continuous
    int destIndex = edge.endNodeID;
    addEdgeToAdjList(adjGraph, srcIndex, destIndex, edge.cost);
  }
}

void freeAdjListGraph(AdjListGraph *graph)
{
  for (int i = 0; i < graph->numVertices; i++)
  {
    EdgeNode *node = graph->adjList[i];
    while (node != NULL)
    {
      EdgeNode *temp = node;
      node = node->next;
      free(temp);
    }
  }
  free(graph->adjList);
}

int minDistance(double dist[], int sptSet[], int numVertices)
{
  double min = INFINITY;
  int min_index;
  for (int v = 0; v < numVertices; v++)
  {
    if (!sptSet[v] && dist[v] <= min)
    {
      min = dist[v];
      min_index = v;
    }
  }
  return min_index;
}

void dijkstra(AdjListGraph *graph, int src, int dest)
{
  int numVertices = graph->numVertices;
  double dist[numVertices];
  int sptSet[numVertices];
  int previous[numVertices];

  for (int i = 0; i < numVertices; i++)
  {
    dist[i] = INFINITY;
    sptSet[i] = 0;
    previous[i] = -1;
  }

  dist[src] = 0;

  for (int count = 0; count < numVertices - 1; count++)
  {
    int u = minDistance(dist, sptSet, numVertices);
    sptSet[u] = 1;

    for (EdgeNode *node = graph->adjList[u]; node != NULL; node = node->next)
    {
      int v = node->vertex;
      double weight = node->cost;
      if (!sptSet[v] && dist[u] != INFINITY && dist[u] + weight < dist[v])
      {
        dist[v] = dist[u] + weight;
        previous[v] = u;
      }
    }
  }

  // Yolu çıkarma ve gösterme
  printf("Minimum cost path from %d to %d is %f\n", src, dest, dist[dest]);
  int step = dest;
  printf("Path: ");
  while (step != -1)
  {
    printf("%d ", step);
    step = previous[step];
  }
  printf("\n");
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

  loadVerticalEdgesFromFile(&graph, "../C/Datasets/Upward_edges.txt", UPWARD, 2000, 0);
  loadVerticalEdgesFromFile(&graph, "../C/Datasets/Downward_edges.txt", DOWNWARD, 2000, 0);
  loadHorizontalEdgesFromFile(&graph, "../C/Datasets/layer_0_edges.txt", layer0, layer0, HORIZONTAL, 0);
  loadHorizontalEdgesFromFile(&graph, "../C/Datasets/layer_1_edges.txt", layer1, layer1, HORIZONTAL, 0);
  loadHorizontalEdgesFromFile(&graph, "../C/Datasets/layer_2_edges.txt", layer2, layer2, HORIZONTAL, 0);
  loadHorizontalEdgesFromFile(&graph, "../C/Datasets/layer_3_edges.txt", layer3, layer3, HORIZONTAL, 0);
  loadHorizontalEdgesFromFile(&graph, "../C/Datasets/layer_4_edges.txt", layer4, layer4, HORIZONTAL, 0);

  // Update edge costs
  updateEdgeCosts(&graph);

  // Print all edges in output3.txt in the graph
  FILE *output3 = fopen("../Python/Outputs/output3.txt", "w");
  for (int i = 0; i < graph.numEdges; i++)
  {
    Edge edge = graph.edges[i];
    fprintf(output3, "%d %d %d %d %d %d %f %.2f\n", edge.id, edge.startNodeID, edge.endNodeID, edge.startLayer, edge.endLayer, edge.type, edge.length, edge.cost);
  }

  AdjListGraph adjGraph;
  buildAdjListGraph(&adjGraph, &graph);

  dijkstra(&adjGraph, 0, 10);

  freeAdjListGraph(&adjGraph);
  freeGraph(&graph);

  return 0;
}
