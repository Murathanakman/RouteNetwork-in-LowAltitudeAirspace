#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef enum
{
    HORIZONTAL,
    VERTICAL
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
    double x, y;
    Layer layer;
} Node;

typedef struct Edge
{
    int startNodeID;
    int endNodeID;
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

//  To support high-density and complexity UAM traffic flow in route network G, the candidate paths P = {Pw|w ∈ W} should be determined for a given set of OD pair W.
//  The length of path dp should not exceed the range of UAV, denoted as Rmax : dp < Rmax, p ∈ P.
// The flight time should be limited to the endurance of UAV: ∑de/se < Tmax,  p ∈ P, where se is the average speed of UAM traffic flow on link e.
// The cost of flight efficiency is calculated based on link length de and the type of link: Cf,e = (ϕhδe,h + ϕuδe,u + ϕdδe,d)de. where de is the length of link e, δe,h = 1 if link e is horizontal, otherwise 0. δe,u and δe,d similarly. ϕh, ϕu, ϕd are efficiency coefficients for horizontal, upward and downward links, respectively. Considering the distance gap between horizontal and vertical links, to make their costs of flight efficiency comparable, we set ϕh = 0.005, ϕu = 1 and ϕd = 0.5.
// Based on the inverse proportional law, the SPL Lr at the distance r from the point directly under UAV of density Ne can be simplified as: Lr = Lh + 10 log10 ((Ne*h^2)/(h^2 + r^2)).
// The noise impact of the UAV traffic flow on a link e to a nearby subzone S can be represented as the integral of the SPL from a point distributed on the link to a point distributed in the subzone: L'e = ∫fe(b) ∫∫fS(a)*Ldist(a,b)dadb. where dist(a, b) is the euclidean distance between point a and b, fS(a) is the Probability Density Function (PDF) of a point a in polygon S, fe(b) is the PDF of a point b in line segment e.
// We search for subzones with polygonal shapes in the vicinity of each link modeled as a line segment. The total noise impact from a link e to all nearby subzones is defined as: Cn, e = ∑Ps *L'e. where PS is the population in subzone S, dt is the distance threshold. To avoid significant effects by other impact factors such as wind, dt is set as a short distance 2000m. dist(S, e) is the distance from subzone S to link e and is defined as: dist(S, e) = ∫fe(b) ∫∫fS(a)dist(a,b)dadb. The calculation of above equation. The total cost for a link e is given as: Ce = wfC˜fe + wnC˜ne, e ∈ E

// Calculate dp - The length of path (We store in sparse matrix, so we can calculate it by summing the number of "1" in that row)
// Calculate ∑de/se - The flight time should be limited to the endurance of UAV
// Calculate Cf,e - The cost of flight efficiency
// Calculate Lr - SPL Lr at the distance r from the point directly under UAV of density Ne
// Calculate L'e - The noise impact of the UAV traffic flow on a link e to a nearby subzone S
// Calculate Cn, e - The total noise impact from a link e to all nearby subzones
// Calculate Ce - The total cost for a link e

// Model:
// Önce graphı yaratalım. Graphı yaratırken node ve edge'leri oluşturacağız. Node'lar x, y koordinatları ve layer bilgisi içerecek. Edge'ler ise başlangıç ve bitiş node'larını, tipini, uzunluğunu ve maliyetini içerecek. Ancak maliyet daha sonra hesaplanacak.
// Graphı oluşturduktan sonra, her bir OD pair için tüm path'leri bulmamız gerekiyor. Bu path'lerin uzunluğu Rmax'ten küçük olmalı ve uçuş süresi Tmax'ten küçük olmalı. Ayrıca maliyeti de hesaplanmalı.
// Path'lerin uzunluğunu bulmak için, path'lerin oluşturduğu sparse matrix'i kullanabiliriz. Bu matrix'te 1 olan elemanların sayısını toplarsak, path'in uzunluğunu bulmuş oluruz.
// Uçuş süresini bulmak için, path'in oluşturduğu sparse matrix'te 1 olan elemanların sayısını toplarız ve bu sayıyı se ile çarparız.
// Uçuş verimlilik Maliyeti bulmak için, her bir edge için maliyeti hesaplamamız gerekiyor. Maliyeti hesaplamak için, her bir edge'in uzunluğunu ve tipini kullanacağız. Ancak maliyet hesaplaması yaparken, ϕh = 0.005, ϕu = 1 ve ϕd = 0.5 değerlerini kullanacağız. Daha sonra her bir pathin maliyetini, o path için var olan edgelerin maliyetlerini toplayarak hesaplarız.
// SPL Lr at the distance r from the point directly under UAV of density Ne hesaplamak için, Lr = Lh + 10 log10 ((Ne*h^2)/(h^2 + r^2)) formülünü kullanacağız.
// L'e - The noise impact of the UAV traffic flow on a link e to a nearby subzone S hesaplamak için, L'e = ∫fe(b) ∫∫fS(a)*Ldist(a,b)dadb formülünü kullanacağız.
// Cn, e - The total noise impact from a link e to all nearby subzones hesaplamak için, Cn, e = ∑Ps *L'e formülünü kullanacağız.
// Populasyon bilgileri elimizde mevcut. Bu yüzden Ps değerlerini kullanarak Cn, e değerlerini hesaplayabiliriz.
// Ce - The total cost for a link e hesaplamak için, Ce = wfC˜fe + wnC˜ne formülünü kullanacağız. wf ve wn değerleri elimizde mevcut. Bu yüzden Ce değerlerini hesaplayabiliriz. wf + wn = 1 olacak şekilde ayarlanmalıdır. Bu ağırlıklar duruma göre değişebilir. Örneğin, gürültü kirliliğini azaltmak için wn değeri arttırılabilir.
