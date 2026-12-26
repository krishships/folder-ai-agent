Graph neural network. Source: https://en.wikipedia.org/wiki/Graph_neural_network
Graph neural networks (GNNs) are artificial neural networks designed for tasks whose inputs are graphs. A convolutional neural network layer, in the context of computer vision, can be considered a GNN applied to graphs whose nodes are pixels, and only adjacent pixels are connected by edges in the graph. Given a node-feature matrix 𝐗 and an adjacency matrix 𝐀, DiffPool uses two graph neural networks.

Topics of Graph neural network: graph, node, nodes, matrix, layer, pooling, attention, gnns.

Graph neural networks (GNNs) are artificial neural networks designed for tasks whose inputs are graphs. For graph-level prediction tasks, GNNs typically use a permutation-invariant readout function, whose output is unchanged by the ordering of the nodes. A convolutional neural network layer, in the context of computer vision, can be considered a GNN applied to graphs whose nodes are pixels, and only adjacent pixels are connected by edges in the graph.

In the literature, permutation equivariant layers are implemented via pairwise message passing between graph nodes. The global pooling layer must be permutation invariant, such that permutations in the ordering of graph nodes and edges do not alter the final output. The outputs of one or more MPNN layers are node representations 𝐡u for each node u∈V in the graph.

A graph attention network is a combination of a GNN and an attention layer. In contrast to global pooling, which aggregates all node representations into a single graph-level representation, local pooling produces an intermediate graph with its own node-feature matrix and adjacency matrix. In each case, the input is a graph represented by a node-feature matrix 𝐗 and an adjacency matrix 𝐀.

These clusters become the nodes of the coarsened graph used by the next GNN layer. Given a node-feature matrix 𝐗 and an adjacency matrix 𝐀, DiffPool uses two graph neural networks. The homophily principle, i.e., nodes with the same labels or similar attributes are more likely to be connected, has been commonly believed to be the main reason for the superiority of GNNs over traditional Neural Networks (NNs) on graph-structured data, especially on node-level tasks.
