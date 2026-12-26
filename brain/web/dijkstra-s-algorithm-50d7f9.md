Dijkstra's algorithm. Source: https://en.wikipedia.org/wiki/Dijkstra's_algorithm
Dijkstra's algorithm is an algorithm for finding the shortest paths between nodes in a weighted graph, which may represent, for example, a road network. Dijkstra's algorithm finds the shortest path from a given source node to every other node. Then to actually find all these shortest paths between two given nodes, a path finding algorithm on the new graph, such as depth-first search would work.

Topics of Dijkstra's algorithm: algorithm, path, shortest, distance, node, graph, nodes, source.

This is asymptotically the fastest known single-source shortest-path algorithm for arbitrary directed graphs with unbounded non-negative weights.

It is the algorithm for the shortest path, which I designed in about twenty minutes. During execution, the distance of a node N is the length of the shortest path discovered so far between the starting node and N. Its key property is that if the algorithm was run with some starting node, then every path from that node to any other node in the new graph is the shortest path between those nodes graph, and all paths of that length from the original graph are present in the new graph.

Invariant hypothesis: For each visited node v, dist is the shortest distance from source to v, and for each unvisited node u, dist is the shortest distance from source to u when traveling via visited nodes only, or infinity if no such path exists. After processing u, it is still true that for each unvisited node w, dist is the shortest distance from source to w using visited nodes only.

After all nodes are visited, the shortest path from source to any node v consists only of visited nodes. Moreover, not inserting all nodes in a graph makes it possible to extend the algorithm to find the shortest path from a single source to the closest of a set of target nodes on infinite graphs or those too large to represent in memory. Bidirectional Dijkstra is a variant of Dijkstra's algorithm designed to efficiently compute the shortest path between a given source vertex s and target vertex t, rather than all vertices.
