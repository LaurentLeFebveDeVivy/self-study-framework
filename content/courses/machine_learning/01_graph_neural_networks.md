# Graph Neural Networks

**Contents**

- [1. Message Passing](#1-message-passing)
    - [1.1 Why Message Passing](#11-why-message-passing)
    - [1.2 The Message Passing Framework](#12-the-message-passing-framework)
    - [1.3 Layers and Hops](#13-layers-and-hops)
- [2. GNN Architecture](#2-gnn-architecture)
- [3. Graph Convolutional Networks (GCN)](#3-graph-convolutional-networks-gcn)
    - [3.1 The GCN Layer](#31-the-gcn-layer)
    - [3.2 Advantages](#32-advantages)
    - [3.3 Oversmoothing](#33-oversmoothing)
    - [3.4 Oversquashing](#34-oversquashing)
    - [3.5 Fixed Neighbor Weights](#35-fixed-neighbor-weights)
    - [3.6 Homophily](#36-homophily)
    - [3.7 Scalability](#37-scalability)
- [4. GraphSAGE](#4-graphsage)
    - [4.1 The GraphSAGE Layer](#41-the-graphsage-layer)
    - [4.2 Mini-Batch Training](#42-mini-batch-training)
    - [4.3 Per-Layer Node and Edge Sets](#43-per-layer-node-and-edge-sets)
    - [4.4 How the Embedding Matrices Shrink](#44-how-the-embedding-matrices-shrink)
    - [4.5 Limitations](#45-limitations)
    - [4.6 Distributed Data-Parallel Training](#46-distributed-data-parallel-training)
- [5. Graph Attention Networks (GAT)](#5-graph-attention-networks-gat)
    - [5.1 The GAT Layer](#51-the-gat-layer)
    - [5.2 Multi-Head Attention](#52-multi-head-attention)
- [6. Choosing Between GCN, GraphSAGE, and GAT](#6-choosing-between-gcn-graphsage-and-gat)
- [7. Link Prediction](#7-link-prediction)
    - [7.1 The Problem](#71-the-problem)
    - [7.2 Use Case: Entity Resolution](#72-use-case-entity-resolution)
    - [7.3 Encoder-Decoder Architecture](#73-encoder-decoder-architecture)
    - [7.4 Candidate Generation](#74-candidate-generation)
    - [7.5 Dot-Product Decoder](#75-dot-product-decoder)
    - [7.6 Bilinear Decoder](#76-bilinear-decoder)
    - [7.7 DistMult Decoder](#77-distmult-decoder)
    - [7.8 MLP Decoder](#78-mlp-decoder)
    - [7.9 Binary Cross-Entropy Loss](#79-binary-cross-entropy-loss)
    - [7.10 Weighted Binary Cross-Entropy Loss](#710-weighted-binary-cross-entropy-loss)
    - [7.11 Focal Loss](#711-focal-loss)
    - [7.12 Bayesian Personalized Ranking (BPR) Loss](#712-bayesian-personalized-ranking-bpr-loss)
- [8. Inductive vs. Transductive Learning](#8-inductive-vs-transductive-learning)
- [9. Heterogeneous Graphs](#9-heterogeneous-graphs)
    - [9.1 Metapaths](#91-metapaths)
    - [9.2 The Metapath Count Matrix](#92-the-metapath-count-matrix)
    - [9.3 Uses of Metapaths](#93-uses-of-metapaths)
    - [9.4 Relational Graph Convolutional Networks (R-GCN)](#94-relational-graph-convolutional-networks-r-gcn)
    - [9.5 Directed Relations in R-GCN](#95-directed-relations-in-r-gcn)
    - [9.6 Relational Graph Attention Networks (RGAT)](#96-relational-graph-attention-networks-rgat)
    - [9.7 Multiplicative Attention in RGAT](#97-multiplicative-attention-in-rgat)
    - [9.8 Heterogeneous Graph Transformers (HGT)](#98-heterogeneous-graph-transformers-hgt)
- [10. Temporal Graphs](#10-temporal-graphs)
    - [10.1 Motivation](#101-motivation)
    - [10.2 Continuous-Time Dynamic Graphs](#102-continuous-time-dynamic-graphs)
    - [10.3 TGN Architecture](#103-tgn-architecture)
    - [10.4 Persistent Node Memory](#104-persistent-node-memory)
    - [10.5 Message Function](#105-message-function)
    - [10.6 Message Aggregator](#106-message-aggregator)
    - [10.7 Memory Updater](#107-memory-updater)
    - [10.8 Embedding Module](#108-embedding-module)
- [11. Graph Anomaly Detection](#11-graph-anomaly-detection)
    - [11.1 Egonets and OddBall](#111-egonets-and-oddball)
    - [11.2 GNN Autoencoders](#112-gnn-autoencoders)
    - [11.3 DOMINANT](#113-dominant)

## 1. Message Passing

### 1.1 Why Message Passing
A node's meaning or behavior often cannot be understood from its own features alone. Its relationships with other nodes provide additional information.

Message passing allows a graph neural network (GNN) to learn representations that capture both **what a node is and the context in which it exists**: for each node, it incorporates information from the surrounding graph.

Very importantly, a GNN **does not require us to decide in advance which graph patterns matter**. Message passing lets the network learn which representations matter from labeled examples.

### 1.2 The Message Passing Framework
Let $h_v^{(l)}$ be the embedding of a node $v$ at layer $l$ of the network. Initially,
$$
h_v^{(0)} = \operatorname{ENCODE}(x_v)
$$
where $x_v$ is a vector of input features describing the node $v$.

Given $N$ nodes, we stack the node vectors into a single matrix that contains the node representations after $l$ message passing layers:
$$
H^{(l)} =
\begin{bmatrix}
- & h_1^{(l)} & -\\
- & h_2^{(l)} & -\\
&\vdots&\\
- & h_N^{(l)} & -
\end{bmatrix}
\in \mathbb R^{N\times d_l}
$$

Structurally, a complete GNN layer is a function of the current node representations and the graph:
$$
H^{(l+1)}=\operatorname{GNNLayer}_l(H^{(l)},A)
$$
where $A$ is the adjacency matrix (or some normalized form of it). The output of a layer is an update of all node vectors.

For each node $v$, message passing conceptually performs three operations per layer:

1. **Message**: For every pair of nodes $u$ and $v$ that share an edge, we compute a message that goes from $u$ to $v$. The intuition is that we want to use information from a direct neighbor $u$ to update the representation of the target node $v$. The message function (what $u$ wants to send to $v$) can be implemented in different ways, but it usually depends on both nodes' current representations and potentially on edge features $e_{uv}$:
    $$
    m_{u \rightarrow v}^{(l)} = \operatorname{MESSAGE}_l(h_v^{(l)}, h_u^{(l)}, e_{uv})
    $$
2. **Aggregation**: The node $v$ may have multiple neighbors. The aggregation step combines the messages from all neighbors through some function:
    $$
    m_{v}^{(l)} = \operatorname{AGGREGATE}_l \left( \{m_{u \rightarrow v}^{(l)} : u \in \mathcal N(v)\} \right)
    $$
3. **Update**: Finally, an update function combines the node's vector from the previous layer with the aggregated messages:
    $$
    h_v^{(l+1)} = \operatorname{UPDATE}_l(h_v^{(l)}, m_v^{(l)}), \qquad \forall v \in V
    $$

To be clear, every layer updates the representation of every node.

### 1.3 Layers and Hops
To incorporate information from nodes $l$ hops away, you need at least $l$ message passing layers. Consider the path graph below:

![Message passing on a path graph](../../../assets/machine_learning/01_graph_neural_networks/message_passing_example.png)

In the first layer:
- $A$ receives a message from $B$.
- $B$ receives messages from $A$ and $C$.
- $C$ receives messages from $B$ and $D$.
- $D$ receives a message from $C$.

In the second layer:
- $A$ receives a message from $B$, but $B$ has already been messaged by $C$, so $A$ indirectly receives information from $C$.
- $B$ receives messages from $A$ and $C$, and thus indirectly from $D$.

In the third layer, $A$ finally receives information from $D$. At each layer, we include information from nodes one hop further away.

## 2. GNN Architecture
To get a fully functional GNN, we extend message passing with an input layer, an (optional but often useful) feature encoder, and an output layer that maps to something concrete we can compute a loss on. For example, for node classification:
$$
\underbrace{x_v}_{\mathbb R^{12}}
\xrightarrow{\text{Encoder}}
\underbrace{h_v^{(0)}}_{\mathbb R^{64}}
\xrightarrow{\text{GNN Layer 1}}
\underbrace{h_v^{(1)}}_{\mathbb R^{128}}
\xrightarrow{\text{GNN Layer 2}}
\underbrace{h_v^{(2)}}_{\mathbb R^{64}}
\xrightarrow{\text{Classifier}}
\underbrace{\hat y_v}_{\mathbb R}
$$

![GNN architecture](../../../assets/machine_learning/01_graph_neural_networks/gnn_architecture.png)

- **Input layer**: A GNN always requires two primary inputs:
    1. The adjacency matrix $A \in \mathbb R^{N \times N}$ (or some altered form of it).
    2. A node feature matrix $X \in \mathbb R^{N \times d}$ with features that describe the node or the entity it represents. These do not have to come from the graph itself.
- **Encoder (optional)**: Transforms the feature matrix into the input of the first message passing layer, $H^{(0)}$. It can be a single fully connected layer followed by an activation function, an MLP with several layers, or even an entire neural network.
- **Message passing layers**: Compute $H^{(1)}, \dots, H^{(k)}$ as described above.
- **Output layer**: Computes the output from the representation $H^{(k)}$ of the last message passing layer, for example a classification head. Other tasks are possible.

Finally, we compute the loss on our labeled data and update all weights through backpropagation.

## 3. Graph Convolutional Networks (GCN)

### 3.1 The GCN Layer
The GCN propagates information between neighboring nodes using a degree-normalized adjacency matrix with self-loops:
$$
\hat{A} = D^{-1/2}(A+I)D^{-1/2} \in \mathbb R^{N \times N}
$$
Its entries are
$$
\hat{A}_{uv} =
\begin{cases}
\dfrac{1}{\sqrt{\deg(u) \cdot \deg(v)}} & \text{if } u \text{ and } v \text{ are connected}\\[2ex]
\dfrac{1}{\deg(u)} & \text{if } u = v \text{ (self-loop)}\\[2ex]
0 & \text{otherwise}
\end{cases}
$$
This assumes an unweighted, undirected graph with $A_{uv} \in \{0, 1\}$, but it also works for weighted graphs with $A_{uv} \in \mathbb R_{\ge 0}$.

The **message passing layer** is
$$
H^{(l+1)} = \sigma(\widehat{A}H^{(l)}W^{(l)})
$$
where $H^{(l)} \in \mathbb R^{N \times d_l}$ contains the node vectors entering layer $l$ and $W^{(l)} \in \mathbb R^{d_{l} \times d_{l+1}}$ are the learnable parameters.

The **multiplication $\widehat{A}H^{(l)}$** determines how information propagates between nodes; it is the aggregation step of the message passing framework. This is elegant, because it **performs neighbor aggregation for every node simultaneously**. For a node $v$ it computes
$$
m^{(l)}_v = \sum_{u \in \mathcal N(v) \cup \{v\}} \frac{1}{\sqrt{\deg(u)\cdot \deg(v)}} \cdot h_u^{(l)} \in \mathbb R^{d_l}
$$
so that
$$
M^{(l)}=\hat A H^{(l)}
=
\begin{bmatrix}
- & m_1^{(l)} & -\\
- & m_2^{(l)} & -\\
&\vdots&\\
- & m_N^{(l)} & -
\end{bmatrix}
\in \mathbb R^{N \times d_l}
$$

Then the aggregated matrix passes through the learnable weight matrix
$$
\underbrace{M^{(l)}}_{N\times d_l}
\cdot
\underbrace{W^{(l)}}_{d_l\times d_{l+1}}
=
\underbrace{Z^{(l)}}_{N\times d_{l+1}}
$$
and through an activation function such as ReLU:
$$
H^{(l+1)}=\sigma(Z^{(l)}) = \operatorname{ReLU}(Z^{(l)})
$$

Per node, the layer reads
$$
h^{(l+1)}_v = \sigma\left(\sum_{u \in \mathcal N(v) \cup \{v\}} \frac{1}{\sqrt{\deg(u) \deg(v)}} W^{(l)\top} h_u^{(l)} \right)
$$

### 3.2 Advantages
- Relatively simple and interpretable.
- Can be computationally efficient, because messages and aggregation are computed with a single matrix operation.

### 3.3 Oversmoothing
In the update $H^{(l+1)} = \sigma(\hat{A}H^{(l)}W^{(l)})$, the multiplication with $\hat{A}$ averages neighboring nodes. After enough layers, the embeddings of neighboring nodes become so similar that they are hard to distinguish. This is called **oversmoothing**.

For example, we may initially have

![Before propagation](../../../assets/machine_learning/01_graph_neural_networks/oversmoothing.png)

and after, say, 25 propagation steps (message passing layers)

![After 25 propagation steps](../../../assets/machine_learning/01_graph_neural_networks/oversmoothing_2.png)

Ways to address oversmoothing:
- Limit the number of message passing layers. GCNs commonly have only 2 or 3.
- Normalization strategies.

### 3.4 Oversquashing
Information from a potentially huge number of distant nodes gets compressed into a fixed-dimensional embedding, so not every piece of information can be preserved. This is called **oversquashing**. For example, a single important relationship may be diluted away by many other connections.

If a node $A$ has 10 neighbors, each of which has 10 neighbors, and so on, then after three layers $A$'s embedding receives information from 1000 nodes.

### 3.5 Fixed Neighbor Weights
In a GCN, the weight of a neighbor depends only on the node degrees: $\widehat{A}_{uv} = \frac{1}{\sqrt{d_u d_v}}$. This is a limitation:
- **Missing edge semantics**: The GCN does not learn an individual weight for each connection. Different kinds of connections count exactly the same if their incident nodes have the same degree, regardless of what the connection actually represents. For example, two accounts sharing a payment instrument and two accounts sharing a product image are completely different situations, but the GCN treats both the same if the degrees are the same.
- **Fixes**: GAT introduces attention-based weighting, while R-GCN introduces relation-specific transformations.

### 3.6 Homophily
**Homophily** means that connected nodes tend to have similar characteristics or labels. GCNs perform particularly well on homophilous graphs, because they smooth information over edges.

This is a limitation for graphs that are not homophilous. Many real-world graphs are heterogeneous, meaning that nodes represent different types of entities, and nodes with different labels can easily be connected, for example by sharing the same infrastructure.

### 3.7 Scalability
**Memory consumption**:
- The matrix $H^{(l)}$ holds a $d_l$-dimensional embedding for every node in the graph. With float32 embeddings (4 bytes), $d_l = 128$, and 100 million nodes, $H^{(l)}$ alone takes
    $$
    10^8 \times 128 \times 4 \text{ bytes} = 51.2 \text{ GB}
    $$
- **Inference**: At any point we must hold the current matrix $H^{(l)}$ and the next matrix $H^{(l+1)}$ in memory. Once the next matrix is computed, the previous one can be discarded. With the size above, this is over 100 GB.
- **Training**: Computing gradients requires information from the forward pass, so we must retain the full matrix $H^{(l)}$ for every layer $l$. This quickly grows to enormous sizes.
- Besides $H^{(l)}$, we must also store the gradients and the graph connectivity $\hat{A}$.

**Computational cost**: Every GCN layer computes $H^{(l+1)} = \sigma(\hat{A}H^{(l)}W^{(l)})$. Even with sparse matrix multiplication, this costs approximately $\mathcal O(|E| d_l)$. With billions of edges, this is expensive.

## 4. GraphSAGE

### 4.1 The GraphSAGE Layer
GraphSAGE (Graph Sample and Aggregate) follows the same general GNN architecture as the GCN, but its message passing mechanism is different.

**Sampling**: Instead of aggregating over the full neighborhood of a node $v$, GraphSAGE samples a subset $\mathcal S^{(l)}(v) \subseteq \mathcal N(v)$. A node with 5000 neighbors might receive messages from only 25 randomly sampled ones.

![GraphSAGE neighbor sampling](../../../assets/machine_learning/01_graph_neural_networks/graph_sage.png)

**Aggregation**: Unlike the fixed degree-normalized aggregation of the GCN, the aggregation in GraphSAGE is flexible. The original paper proposed several aggregators:
- **Mean**:
    $$
    m_v^{(l)} = \frac{1}{|\mathcal S^{(l)}(v)|} \sum_{u \in \mathcal S^{(l)}(v)} h^{(l)}_u
    $$
- **Pooling**: Apply a shared neural network to each sampled neighbor, then take the element-wise max:
    $$
    m_v^{(l)}=
    \max_{u\in\mathcal S^{(l)}(v)}
    \left\{
    \sigma(W_{\text{pool}}^{(l)}h_u^{(l)}+b_{\text{pool}}^{(l)})
    \right\}
    $$
- **LSTM**: Process a randomly ordered sequence of neighbor embeddings with a Long Short-Term Memory model, a specialized type of RNN.

**Update**: Concatenate the node's own embedding with its aggregated neighborhood embedding and apply a learnable transformation:
$$
h^{(l+1)}_v = \sigma \left( W^{(l)} \left[ h^{(l)}_v \,\Vert\, m^{(l)}_v \right] + b^{(l)}\right)
$$
Splitting $W^{(l)}$ into the columns that multiply $h_v^{(l)}$ and those that multiply $m_v^{(l)}$, this is equivalent to
$$
h^{(l+1)}_v = \sigma \left( W^{(l)}_{\text{self}}h^{(l)}_v + W^{(l)}_{\text{nei}} m^{(l)}_v + b^{(l)}\right)
$$
This form shows that **GraphSAGE learns separate transformations for a node's own information and its neighbors' information**.

### 4.2 Mini-Batch Training
Suppose we have $N = |V|$ nodes. We split them into $\frac{N}{B}$ batches of size $B$, and instead of performing a forward pass and backpropagation on all nodes, we perform them on one batch at a time.

A GraphSAGE network with $L$ message passing layers encodes information from nodes up to $L$ hops away from the $B$ target nodes, so we need the representations of all nodes at most $L$ hops away from any target node. The process is:
1. Select $B$ target nodes.
2. Sample neighbors recursively up to $L$ hops away.
3. Retrieve the input features $X$ and graph connections $E$ of the sampled nodes.
4. Compute the embeddings $H^{(l)}$ layer by layer.
5. Compute the loss for the $B$ target nodes.
6. Backpropagate and update the model parameters.

### 4.3 Per-Layer Node and Edge Sets
Before reaching the message passing layers, mini-batch GraphSAGE computes a node set $V_l$ and an edge set $E_l$ for each layer $l = 0, \dots, L$. These sets make the message passing computations efficient: they tell us which nodes must receive a representation in the next layer, and which nodes each current representation is connected to.

At layer $l$ we only need the embeddings of nodes at most $L-l$ hops away from the target nodes. The computation
$$
h^{(l+1)}_v = \sigma \left( W^{(l)}_{\text{self}}h^{(l)}_v + W^{(l)}_{\text{nei}} m^{(l)}_v + b^{(l)}\right)
$$
does not have to be performed for any node further away. The node set $V_l$ tells us for which nodes we must perform the computation; the edge set $E_l$ tells us which nodes are connected, which makes the aggregation step fast.

**Construction by recursive sampling**: Let $K$ be the number of samples per node and $\mathcal S_l(v) \subseteq \mathcal N(v)$ a set of at most $K$ direct neighbors of $v$. Starting from $V_L = B$, which contains only the nodes of the mini-batch, we sample
$$
V_l=V_{l+1}\cup\bigcup_{v\in V_{l+1}}\mathcal S_l(v)
\qquad l=L-1,\ldots,0
$$
$V_l$ holds all sampled nodes at most $L-l$ hops away from the target nodes, so $V_0$ contains the sampled nodes up to $L$ hops away. The edge set per layer is
$$
E_l = \{ (u,v) : v \in V_{l+1}, u \in \mathcal S_l(v) \}
$$

**Storage of node sets**: Each layer has a local mapping from global node ID to local row index in $H^{(l)}$. For example, for
$$
V_l=\{12,18,25,30\}
$$
with the mapping

| Global node ID | Local row index |
|---|---|
| 12 | 0 |
| 18 | 1 |
| 25 | 2 |
| 30 | 3 |

the embedding matrix is
$$
H^{(l)}=
\begin{bmatrix}
h_{12}^{(l)}\\
h_{18}^{(l)}\\
h_{25}^{(l)}\\
h_{30}^{(l)}
\end{bmatrix}
$$

**Storage of edge sets**: Edges are stored as local index pairs, combined with the mappings from global node ID to row index. Suppose the next layer has the target nodes
$$
V_{l+1}=\{5,9\}
$$
and the sampled edges are
$$
E_l=\{(12,5),(18,5),(25,9),(30,9)\}
$$
We keep a local mapping for the source nodes (current layer) and one for the destination nodes (next layer):

| Source row | Node |
|---|---|
| 0 | 12 |
| 1 | 18 |
| 2 | 25 |
| 3 | 30 |

| Destination row | Node |
|---|---|
| 0 | 5 |
| 1 | 9 |

and the edges as index arrays that pair them:

```py
src = [0, 1, 2, 3]
dst = [0, 0, 1, 1]
```

### 4.4 How the Embedding Matrices Shrink
With $L$ layers in total, $H^{(i)}$ contains the embeddings of the sampled nodes that are at most $L-i$ hops away from any of the $B$ target nodes:
$$
\boxed{H^{(i)}=\{h_v^{(i)}:v\in\mathcal N_{\leq L-i}(B)\}}
$$
where $\mathcal N_{\leq k}(B)$ denotes the nodes within $k$ hops of the target batch $B$.

- $H^{(0)} = \operatorname{ENCODE}(X)$ contains the initial embeddings of all sampled nodes up to $L$ hops away, where $X$ is the feature matrix of the sampled nodes over all levels. It is the largest of all the matrices.
- $H^{(1)}$ only includes nodes up to $L-1$ hops away and has fewer rows than $H^{(0)}$. With each layer, the number of rows shrinks.
- After the last layer, $H^{(L)}$ holds only the embeddings of the original mini-batch $B$.

### 4.5 Limitations
- **Information loss through sampling**: Important neighbors may not be sampled.
- **Sampling variance**: Different sampled neighborhoods can produce different embeddings for the same node, potentially leading to inconsistent predictions.
- **Neighborhood explosion**: The neighborhood size grows approximately exponentially with the number of layers, $\mathcal O(k^L)$, where $k$ is the number of samples per node. With 25 samples per node and 3 layers, updating a single node may require up to $1 + 25 + 25^2 + 25^3 = 16{,}276$ nodes. This costs:
    - **Memory**: We must load the input features, graph connections, and intermediate representations of all required nodes.
    - **Computation**: Aggregation and embedding transformations must be performed throughout the sampled computational graph.

### 4.6 Distributed Data-Parallel Training
We use data-parallel mini-batch training when we have multiple processing units (GPUs) and the graph is large, e.g., $|V| = 100\text{M}$ and $|E| = 2\text{B}$. The setup has three parts:
- **Distributed graph storage**: The node features $X$ and the graph edges $E$ are stored on multiple machines.
- **Distributed graph samplers**: Feed the GPUs with the data they need.
- **Compute**: A set of GPUs that perform the forward passes, loss calculation, and backward passes.

![Distributed GraphSAGE training](../../../assets/machine_learning/01_graph_neural_networks/graph_sage_distributed.png)

Suppose we have 4 GPUs and a global batch size of 1024 nodes. Each GPU receives a mini-batch of 256 nodes.

**Distributed graph samplers** handle neighborhood discovery and data preparation. Commonly there are multiple CPU-based sampling workers. Each worker:
- receives a batch $B_i$ of nodes,
- samples neighbors recursively up to $L$ hops,
- constructs the layer-specific node sets $V_l$ and edge sets $E_l$,
- retrieves the node features $X$,
- transfers the resulting tensors and graph structure to its GPU training worker.

![Samplers feeding GPU workers](../../../assets/machine_learning/01_graph_neural_networks/graph_sage_distributed_2.png)

**GPUs** perform the neural network operations. Each GPU has its own replica of the model, with the same architecture, but works on a different batch $B_i$, sampled neighborhood $G_i^{\text{sampled}}$, and intermediate embeddings $H^{(l)}_i$. The replicas are isolated from each other until a synchronization occurs. For its batch, a GPU computes the forward and backward pass to obtain a gradient $g_i$:
$$
B_i \xrightarrow{\text{Forward}} \mathcal L_i
\xrightarrow{\text{Backward}} g_i
$$

**Synchronization (AllReduce)**: Instead of applying only its own gradient, the $K$ GPUs collectively compute the average gradient
$$
g = \frac{1}{K}\sum_{i=1}^{K} g_i
$$
Every GPU then independently applies the same optimizer update:
$$
\theta'=\operatorname{OptimizerStep}(\theta,g)
$$
Since every replica receives the same update of its parameters $\theta$, the distributed models stay consistent.

Suppose we have 1,024,000 nodes. With a global batch size of 1024, there are 1000 global batches, or 4000 mini-batches. In one **epoch**, each GPU processes 1000 mini-batches, which results in 1000 weight updates. We typically run multiple epochs, and the batches are reshuffled for each epoch.

## 5. Graph Attention Networks (GAT)

### 5.1 The GAT Layer
A GAT message passing layer consists of five steps:
1. Linearly transform the node embeddings.
2. Compute an attention score for each neighboring node.
3. Normalize the attention scores using softmax.
4. Compute a weighted aggregation of the neighboring embeddings.
5. Apply a nonlinear activation function.

**Step 1: Linear transformation.** For each node relevant to the current layer $l$ we compute
$$
z_v^{(l)} = W^{(l)}h_v^{(l)}
$$
where $h_v^{(l)} \in \mathbb R^{d_{in}}$ is the current node embedding, $W^{(l)} \in \mathbb R^{d_{out} \times d_{in}}$ is a learnable weight matrix shared by all nodes, and $z_v^{(l)} \in \mathbb R^{d_{out}}$ is the transformed embedding.

**Step 2: Attention scores.** For each node $v$ and each of its neighbors $u$ we compute an unnormalized attention score
$$
e_{vu} = \operatorname{LeakyReLU}\left( a^\top [z_v \,\Vert\, z_u] \right)
$$
where $a \in \mathbb R^{2d_{out}}$ is a learnable attention vector and
$$
\operatorname{LeakyReLU}(x)=
\begin{cases}
x & \text{if } x\geq 0\\
\alpha x & \text{if } x<0
\end{cases}
$$

![GAT attention score](../../../assets/machine_learning/01_graph_neural_networks/gat_attention_score.png)

**Step 3: Normalization.** For each node we normalize the attention scores with softmax:
$$
\boxed{
\alpha_{vu}=
\frac{\exp(e_{vu})}
{\displaystyle\sum_{k\in \mathcal N(v) \cup \{v\}}
\exp(e_{vk})}
}
$$
The attention coefficients now form a probability distribution over the neighborhood, which determines how strongly each node contributes to the update of the target node.

![Normalized attention coefficients](../../../assets/machine_learning/01_graph_neural_networks/gat_attention_normalization.png)

**Step 4: Weighted aggregation.** Using the attention coefficients, we aggregate:
$$
m_v^{(l)} = \sum_{u \in \mathcal N(v) \cup \{v\}} \alpha_{vu} z_u
$$

**Step 5: Activation.** A nonlinear activation function produces the updated embedding. Writing $\tilde{\mathcal N}(v) = \mathcal N(v) \cup \{v\}$:
$$
h^{(l+1)}_v = \sigma(m_v^{(l)}) = \sigma \left(\sum_{u\in\tilde{\mathcal N}(v)}
\alpha_{vu}^{(l)}W^{(l)}h_u^{(l)} \right)
$$

### 5.2 Multi-Head Attention
**The limitation of a single head**: Each neighbor $u$ receives a single scalar attention coefficient $\alpha_{vu}$ that applies to every dimension of its transformed embedding. For $z_u = [1, 1, 2, 3]$ and $\alpha_{vu} = 0.5$, the contribution is $[0.5, 0.5, 1, 1.5]$: we cannot weight the entries differently. Yet different dimensions may learn different things about the connections, and they may be of different importance.

**Multiple heads**: With $K$ heads, each head computes a slice of the final update, and the slices are concatenated:
$$
h_v^{(l+1)}=h_{v,1}'\Vert\cdots\Vert h_{v,K}'
$$
Each head $i$ has its own learnable projection matrix $W_i$ and attention vector $a_i$, and each takes the entire input embedding $h^{(l)}_v \in \mathbb R^{d_{\text{in}}}$ as input. For example, with $d_{\text{in}} = 128$, $K=8$, and $d_{\text{head}} = 32$, each head has a projection matrix $W_i \in \mathbb R^{32 \times 128}$ and independently computes:
1. The projection
    $$
    z^{(i)}_v = W_i h_v^{(l)} \in \mathbb R^{32}
    $$
2. The attention scores
    $$
    e_{vu}^{(i)} = \operatorname{LeakyReLU}\left(a^\top_i [z^{(i)}_v \,\Vert\, z^{(i)}_u]\right)
    $$
    normalized into $\alpha_{vu}^{(i)}$ with softmax.
3. The weighted aggregation
    $$
    m_v^{(i)} = \sum_{u \in \mathcal N(v) \cup \{v\}} \alpha_{vu}^{(i)} z_u^{(i)}
    $$
4. The head's slice
    $$
    h'_{v,i} = \sigma(m_v^{(i)})
    $$

**Benefits**: Each head learns its own projection matrix $W_i$ and attention vector $a_i$, which lets the layer apply different coefficients to separate slices of the output embedding. Each head can learn
- **which features are important**, through its projection matrix $W_i$, and
- **which neighbors are important**, through its attention vector $a_i$.

Hypothetically, in a graph of accounts:
- Head 1 captures financial relationships between accounts.
- Head 2 captures similarity of the content the accounts publish.
- Head 3 captures shared technical infrastructure.

![Multi-head attention](../../../assets/machine_learning/01_graph_neural_networks/gat_multihead.png)

## 6. Choosing Between GCN, GraphSAGE, and GAT
All three approaches contribute separate ideas, and nothing prevents us from combining them. For example, we could use GraphSAGE's sampling mechanism in a GAT.

| | Advantages | Disadvantages |
|---|---|---|
| **GCN** | Computationally efficient, especially when $A$ is sparse. Automatically downweights messages from high-degree nodes. Simple to implement and train. | Cannot learn which individual neighbors are more informative. Full-graph training becomes expensive on large graphs. |
| **GraphSAGE** | Excellent scalability through neighborhood sampling. Predictable compute and memory requirements. Naturally supports mini-batch and distributed training. Inductive: designed to generalize to unseen nodes. Transforms self-information and neighborhood information separately. Flexible choice of aggregation function. | Sampling can miss important neighbors. Sampling introduces variance into the embeddings. Neighborhood explosion. |
| **GAT** | Learns which neighbors are informative for the downstream task. Inductive: generalizes to unseen nodes. Very flexible: the aggregation weights are learned, which allows it to learn more complex patterns. | Additional computation for every edge and attention head. Higher memory requirements for the intermediate attention coefficients. |

Without considering scalability, the GAT is likely the best option, because learned attention is best at figuring out which connections matter for the downstream task.

**Rule of thumb**:
- **GCN** when simplicity and efficiency matter most: the neighborhood structure is informative enough without learned weighting.
- **GraphSAGE** when scalability matters most: the graph is large and dynamic, and requires efficient mini-batch training and inference on unseen nodes.
- **GAT** when neighbor importance matters most: different neighbors provide substantially different types and qualities of information.
- **Sampled GAT** when both scalability and neighbor importance matter: expressive aggregation without processing entire neighborhoods.

## 7. Link Prediction

### 7.1 The Problem
Link prediction predicts which edges are missing or will appear in the future. It estimates the likelihood that an edge exists or will emerge between two nodes $u$ and $v$:
$$
p_{uv} = P((u,v) \in E^* \mid G, X)
$$
where $G$ is the currently observed graph, $E^*$ is the true or future set of edges, and $X$ are the available node and edge features.

In heterogeneous graphs, the type of the predicted edge also matters. Are we predicting a "same owner" edge between two accounts, or a "uses" edge between an account and a payment instrument? So we may include the relationship type $r$ in the prediction: "What is the probability of an edge of type $r$ between nodes $u$ and $v$?"
$$
p^{(r)}_{uv} = P((u,r,v) \in E^* \mid G, X)
$$

### 7.2 Use Case: Entity Resolution
A concrete use case of link prediction is a **type of entity resolution**. Which kind depends on how we define an entity and what downstream task we want to solve.

**Example 1: Same business entity.** Two business records have very similar fields, and we want to know whether they represent the same real-world business:

| Record A | Record B |
|---|---|
| Swiss Electronics GmbH | Swiss Electronics LLC |
| Zürich, Bahnhofstrasse 12 | Bahnhofstr. 12, Zurich |
| contact@swiss-electronics.com | info@swiss-electronics.com |

![Two records of the same business](../../../assets/machine_learning/01_graph_neural_networks/link_prediction_er.png)

The downstream task might be to merge them into a single record.

**Example 2: Same operator.** Two accounts represent two separate real-world businesses, and we want to determine whether they are operated by the same real-world person or organization.

![Two businesses controlled by the same operator](../../../assets/machine_learning/01_graph_neural_networks/link_prediction_same_operator.png)

We want to predict
$$
p_{AB} = P(\operatorname{same\_operator}(A,B) \mid G, X)
$$
This can be used to check whether a new account likely belongs to an operator we already know, for example one whose previous account was suspended.

![Is a new account run by the same operator?](../../../assets/machine_learning/01_graph_neural_networks/link_prediction_same_operator_2.png)

Potential downstream applications:
- **Review or verification**: Accounts with high-confidence edges to accounts of interest are sent to review or receive additional verification.
- **Features for downstream models**: Use the score as a feature in another model, e.g., "maximum same-operator probability to a suspended account".
- **Graph augmentation**: Add the predicted edges to the graph, so other graph algorithms can use them as signal. They must be added as soft edges, with a confidence score and provenance:
    $$
    G_{\text{augmented}} = (V, E_{\text{observed}} \cup E_{\text{predicted}})
    $$

**Link prediction mostly produces signals for other components rather than making final decisions itself.**

![Link prediction feeding downstream components](../../../assets/machine_learning/01_graph_neural_networks/link_prediction_architecture.png)

### 7.3 Encoder-Decoder Architecture
A learned link predictor consists of an encoder and a decoder.

![Encoder-decoder link predictor](../../../assets/machine_learning/01_graph_neural_networks/link_prediction_architecture_2.png)

**Encoder**: Outputs an embedding for every node in the graph. The embeddings are produced by a typical GNN, such as a GCN, GraphSAGE, or GAT:
$$
H^{(L)} = \text{GNN}_\theta(G, X) \in \mathbb R^{N \times d}
$$

**Decoder**: Computes the link probability $\hat{p}_{uv}$ between two nodes $u$ and $v$. It usually does not process the entire embedding matrix $H^{(L)}$ at once. Instead, for each candidate pair it extracts the two corresponding embeddings
$$
h_u=H^{(L)}_{u,:},\qquad
h_v=H^{(L)}_{v,:}
$$
and processes them. The general form of the decoder is
$$
\boxed{\hat p_{uv}=\sigma(f_\phi(h_u,h_v))}
$$
where $f_\phi$ is a scoring function that produces a logit, and $\sigma(z) = \frac{1}{1+e^{-z}}$ is the sigmoid function, which turns it into a probability.

### 7.4 Candidate Generation
A decoder processes pairs of nodes, and processing all pairs is $\mathcal O(N^2)$, which is infeasible for large graphs. The solution is a **two-stage approach**: first candidate generation, then link prediction. Generating up to $K$ candidates per node reduces the number of decoder passes to $\mathcal O(K \cdot N)$.

Candidate generation can be based on:
- **Graph proximity**: All nodes up to 2 to 3 hops from $u$.
- **Approximate nearest neighbor (ANN) search**: Retrieve the top-$K$ nodes with the most similar embeddings from an ANN index. These can be GNN embeddings (assuming they were trained to predict similarity) or other embeddings representing the node or entity.

### 7.5 Dot-Product Decoder
The dot-product decoder computes the dot product $s_{uv} = h_u^\top h_v$ of a candidate pair $(u,v)$ and applies the sigmoid:
$$
\hat{p}_{uv} = \sigma(s_{uv}) = \sigma(h^\top_u h_v)
$$
The decoder itself has **no learnable parameters**: the GNN must learn embeddings whose dot product is predictive of the relationship.

Properties:
- Highly scalable, with a cost of $\mathcal O(d)$ per candidate edge.
- Limited expressiveness.
- Symmetric: $\hat{p}_{uv} = \hat{p}_{vu}$.

### 7.6 Bilinear Decoder
The bilinear decoder introduces a learnable matrix $W \in \mathbb R^{d \times d}$:
$$
\boxed{\hat p_{uv}= \sigma(s_{uv}) = \sigma(h_u^\top W h_v)}
$$

![Bilinear decoder](../../../assets/machine_learning/01_graph_neural_networks/link_prediction_bilinear_decoder.png)

The scoring function
$$
s_{uv} = \sum_{i=1}^d\sum_{j=1}^d h_{u,i} W_{ij} h_{v,j}
$$
lets the decoder **learn interactions between different embedding dimensions**.

Properties:
- More expressive than the dot-product decoder.
- Cost of $\mathcal O(d^2)$ per candidate pair.
- Not necessarily symmetric.

### 7.7 DistMult Decoder
DistMult is particularly relevant for heterogeneous graphs, because it takes relationship types into account. The decoder effectively has three inputs: two nodes $u$ and $v$ and a relationship type $r$. Each relationship type has its own learnable vector $w_r \in \mathbb R^d$, which can be written as a diagonal matrix:
$$
W_r= \operatorname{diag}(w_r) =
\begin{bmatrix}
w_{r,1}&\dots&0\\
\vdots&\ddots&\vdots\\
0&\dots&w_{r,d}
\end{bmatrix}
$$
For a candidate pair $(u,v)$ and relationship type $r$, the decoder computes
$$
\hat{p}_{uv}^{(r)} = \sigma \left( \sum_{i=1}^d h_{u,i} w_{r,i} h_{v,i} \right) = \sigma(h^\top_u W_r h_v)
$$

The key idea is that different relationships depend on different dimensions of the node embeddings. For dimensions $i$ that matter little for relationship type $r$, $w_{r,i}$ ends up close to 0 after training, while important dimensions get larger absolute values. For example, with $d=4$ and
$$
W_r=
\begin{bmatrix}
2.0&0&0&0\\
0&0.1&0&0\\
0&0&1.5&0\\
0&0&0&0.2
\end{bmatrix}
$$
the score of two nodes is
$$
s_{uv}^{(r)}=2.0\,h_{u,1}h_{v,1}+0.1\,h_{u,2}h_{v,2}+1.5\,h_{u,3}h_{v,3}+0.2\,h_{u,4}h_{v,4}
$$
so dimensions 1 and 3 dominate the score for this relationship.

Properties:
- Handles different relationship types.
- Cost of $\mathcal O(d)$ per candidate edge.
- Symmetric scoring function.

### 7.8 MLP Decoder
An MLP decoder is a **standard feedforward network of fully connected layers, nonlinear activation functions, and a scalar output**. The architecture can vary; here is an example.

![MLP decoder](../../../assets/machine_learning/01_graph_neural_networks/link_prediction_mlp_decoder.png)

1. **Concatenation**: Concatenate the embeddings of the two candidate nodes: $z_{uv} = h_u \,\Vert\, h_v \in \mathbb R^{2d}$.
2. **First hidden layer**:
    $$
    a^{(1)}=\operatorname{ReLU}(W_1z_{uv}+b_1) \in \mathbb R^{d_1}
    $$
    with learnable parameters $W_1 \in \mathbb R^{d_1 \times 2d}$ and $b_1 \in \mathbb R^{d_1}$.
3. **Second hidden layer**:
    $$
    a^{(2)}=\operatorname{ReLU}(W_2a^{(1)}+b_2) \in \mathbb R^{d_2}
    $$
    with learnable parameters $W_2 \in \mathbb R^{d_2 \times d_1}$ and $b_2 \in \mathbb R^{d_2}$.
4. **Output layer**: Compute the logit
    $$
    s_{uv}=W_3a^{(2)}+b_3 \in \mathbb R
    $$
    with $W_3 \in \mathbb R^{1 \times d_2}$ and $b_3 \in \mathbb R$.
5. **Sigmoid**: Predict the link probability $\hat{p}_{uv} = \sigma(s_{uv})$.

Properties:
- The most expressive of the decoders here: the MLP can learn complex, nonlinear interactions between embedding dimensions.
- Fairly expensive, with $\mathcal O(d^2)$ operations per candidate pair.
- Not symmetric.

### 7.9 Binary Cross-Entropy Loss
Binary cross-entropy (BCE) is attractive when the ground truth is binary. For example:
$$
y_{uv}=
\begin{cases}
1 & \text{same operator}\\
0 & \text{different operators}
\end{cases}
$$
For a batch $\mathcal B$, the BCE loss is
$$
\boxed{
\mathcal L=
-\frac{1}{|\mathcal B|}
\sum_{(u,v)\in\mathcal B}
\left[
y_{uv}\log\hat p_{uv}
+
(1-y_{uv})\log(1-\hat p_{uv})
\right]
}
$$
- **Positive case**: When $y_{uv} = 1$, the term $(1-y_{uv})\log(1-\hat p_{uv})$ is 0, so the pair contributes only $-\log \hat{p}_{uv}$. When $\hat{p}_{uv}$ is close to 1, the contribution goes to 0; when $\hat{p}_{uv}$ is close to 0, it is a large positive value.
- **Negative case**: Analogous, with $-\log(1 - \hat p_{uv})$.

BCE is a natural choice for link prediction because the labels are binary: either the edge should exist or it should not.

### 7.10 Weighted Binary Cross-Entropy Loss
Weighted BCE assigns different weights to positive and negative labels, which controls the relative penalty for misclassifying them:
$$
\mathcal L=
-\frac{1}{|\mathcal B|}\sum_{(u,v)\in\mathcal B}
\left[
w_+y_{uv}\log\hat p_{uv}
+
w_-(1-y_{uv})\log(1-\hat p_{uv})
\right]
$$
- To penalize errors on negative examples more heavily, increase $w_{-}$.
- To penalize errors on positive examples more heavily, increase $w_{+}$.

It is a natural choice for link prediction when either false positives or false negatives should be penalized more heavily.

### 7.11 Focal Loss
Define
$$
p_t=
\begin{cases}
\hat p_{uv} & y_{uv}=1\\
1-\hat p_{uv} & y_{uv}=0
\end{cases}
$$
When the predicted probability $\hat p_{uv}$ is close to the true label $y_{uv}$, $p_t$ is close to 1; when it is far from it, $p_t$ is close to 0.

Also define
$$
\alpha_t=
\begin{cases}
\alpha & y_{uv}=1\\
1-\alpha & y_{uv}=0
\end{cases}
$$
where $\alpha \in [0,1]$ is a hyperparameter that **addresses class imbalance**. If positive examples are rare, we choose a high $\alpha$, which weights the positive examples more heavily when they occur. If negative examples are rare, we choose a low $\alpha$.

The hyperparameter $\gamma$ controls how strongly we discount easy examples: positives whose predicted probability is close to 1 and negatives whose predicted probability is close to 0.

The focal loss is
$$
\boxed{
\mathcal L_{\text{focal}}=
-\underbrace{\alpha_t}_{\text{class weight}}
\underbrace{(1-p_t)^\gamma}_{\text{modulating factor}}
\underbrace{\log(p_t)}_{\text{BCE}}
}
$$
It is an extension of BCE that discounts easy predictions and addresses class imbalance, which makes it a natural choice when we want to learn hard decision boundaries and/or have class imbalance.

### 7.12 Bayesian Personalized Ranking (BPR) Loss
BPR is a pairwise ranking loss that trains a link prediction model to assign higher scores to positive relationships than to negative ones. It directly **optimizes the relative ordering of candidate edges**.

We train on triplets $(u, v^+, v^-)$ where
- $u$ is the anchor node,
- $v^+$ is a node with a known positive relationship to $u$,
- $v^-$ is a node with a known negative, or sampled presumed-negative, relationship to $u$.

![BPR triplet](../../../assets/machine_learning/01_graph_neural_networks/link_prediction_bpr.png)

In the figure, the objective is to learn a scoring function such that $s_{AB} > s_{AC}$.

BPR changes the model slightly: on a single triplet, we use the decoder $f_\phi$ twice, once for the anchor with the positive example and once for the anchor with the negative example. The decoder's output is no longer a predicted probability but a score:
$$
s^{+} = f_\phi(h_u, h_{v^+}), \qquad s^{-} = f_\phi(h_u, h_{v^-})
$$
What matters is how much larger the positive score is than the negative score, $\Delta = s^+ - s^-$. The loss should become small when the positive score is large relative to the negative score. A natural choice is
$$
\boxed{
\mathcal L_{\text{BPR}}
= - \log \sigma(s^+ - s^-)
=\log(1+e^{-(s^+-s^-)})
=\log(1+e^{-\Delta})
}
$$
and over a batch of triplets $\mathcal B$:
$$
\boxed{
\mathcal L_{\text{BPR}}=
-\frac{1}{|\mathcal B|}
\sum_{(u,v^+,v^-)\in\mathcal B}
\log\sigma
\left(
f_\phi(h_u,h_{v^+})
-
f_\phi(h_u,h_{v^-})
\right)
}
$$

**Note**: BPR-trained models **output a raw ranking score $s_{uv} \in \mathbb R$, not a calibrated probability**.

**Use cases** for a BPR-trained link predictor:
- **Review queue prioritization**: Given a known account $u$ of interest, retrieve candidates with a high BPR score, rank them by score, and fill a review queue accordingly.
- **Top-$K$ related-entity retrieval**: Given a node $u$, retrieve the $K$ candidates most likely to be related (e.g., to belong to the same operator):
    $$
    R_u = \operatorname{TopK}_{v \in C(u)} s_{uv}
    $$
    These relationships can then be passed to downstream classifiers or other systems.
- **Group expansion**: Given a set $S$ of known members of a group, retrieve and rank potentially related nodes for each member and aggregate their scores, for example:
    $$
    s(v, S) = \max_{u \in S} s_{uv}
    $$
    The highest-ranked candidates are investigated, and confirmed members are added to the group.

## 8. Inductive vs. Transductive Learning
- **Transductive**: Outputs are defined only for the examples present at training time. The method learns a value per example rather than a function that maps features to outputs, so it does not work for new, unseen examples.
- **Inductive**: The method learns a function that applies to any example, regardless of whether it was seen during training, so it can be applied to new, unseen examples.

| Inductive | Transductive |
|---|---|
| GAT, GraphSAGE, GBMs on graph features | Label spreading, PageRank, connected components, Louvain, DeepWalk, node2vec, struc2vec, GCN |

**Transductive methods can still be used online**, with a caveat: their outputs can be served as features to inductive models. We compute the outputs of the transductive methods on a schedule and write the freshest values into a feature store, from which inductive models read them in real time.

## 9. Heterogeneous Graphs

### 9.1 Metapaths
A **metapath** is a **sequence of node types and edge types that describes a particular semantic relationship between nodes in a heterogeneous graph**: a pattern of node and edge types that a path must follow.

In the following graph we can define two metapaths:
$$
\mathcal P_1: \text{Account} \rightarrow \text{Card} \rightarrow \text{Account}
$$
(two accounts sharing the same payment card) and
$$
\mathcal P_2: \text{Account} \rightarrow \text{Template} \rightarrow \text{Account}
$$
(two accounts sharing a website template).

![Heterogeneous graph with accounts, a card, and a template](../../../assets/machine_learning/01_graph_neural_networks/metapath_graph_example.png)

Metapaths can be arbitrarily long, not only of length 2. The following is valid:
$$
\mathcal P_3:\text{Account}\rightarrow\text{Card}
\rightarrow\text{Account}\rightarrow\text{Device}
\rightarrow\text{Account}
$$

The fundamental idea is that **it matters not only whether two nodes are connected, but how they are connected**. Metapaths provide a mathematical mechanism for capturing and quantifying exactly this.

### 9.2 The Metapath Count Matrix
Each relationship type $r$ has its own adjacency matrix $A_{r}$, where $(A_{r})_{uv} \neq 0$ means that $u$ and $v$ are connected by an edge of type $r$.

For a metapath $\mathcal P : A \xrightarrow{r_1} B \rightarrow \dots \xrightarrow{r_k} Z$, the metapath count matrix $M_{\mathcal P}$ counts how many instances of the metapath exist: $(M_{\mathcal P})_{uv} = x$ means that $x$ instances of the metapath connect $u$ and $v$. It is constructed by multiplying the relationship-specific adjacency matrices:
$$
M_{\mathcal P} = A_{r_1} A_{r_2} \dots A_{r_k}
$$
Note that $r_i$ and $r_j$ can be the same relationship type and thus use the same adjacency matrix.

### 9.3 Uses of Metapaths
**Feature engineering for supervised learning**: Extract and aggregate counts from the metapath count matrix into features. Suppose we train an LGBM model to predict a label for accounts, given a set $S$ of accounts already known to have that label. For every account $v$ we can compute
$$
f_{\mathcal P}(v) = \sum_{u \in S} (M_{\mathcal P})_{vu}
$$
which counts how many instances of metapath $\mathcal P$ connect $v$ to the labeled accounts.

**Similarity and related-entity retrieval**: PathSim normalizes metapath counts into a similarity score:
$$
\boxed{
s_{\mathcal P}(u,v)=
\frac{2M_{\mathcal P}(u,v)}
{M_{\mathcal P}(u,u)+M_{\mathcal P}(v,v)}
}
$$
The normalization is crucial: a densely connected node naturally has many metapaths connecting to it, and the denominator accounts for that.

![PathSim normalization](../../../assets/machine_learning/01_graph_neural_networks/metapath_pathsim.png)

This can be used to measure the similarity of an account $u$ to a set of known accounts of interest, or vice versa.

**Heterogeneous GNNs**: Metapaths can define which nodes exchange messages in a GNN. For example, in a Heterogeneous Graph Attention Network (HAN), we can perform message passing separately for each metapath to obtain different representations
$$
z_v^{\text{card}},\quad
z_v^{\text{device}},\quad
z_v^{\text{template}}
$$
which are then combined with learned semantic attention weights:
$$
z_v=\sum_{\mathcal P}\beta_{\mathcal P}z_v^{\mathcal P}
$$
The model learns which metapaths are most useful for the downstream task.

### 9.4 Relational Graph Convolutional Networks (R-GCN)
**Motivation**: The vanilla GCN layer
$$
h_v^{(l+1)} = \sigma \left( \sum_{u \in \mathcal N(v) \cup \{v\}} \frac{1}{\sqrt{d_v d_u}} W^{(l)} h^{(l)}_u \right)
$$
uses the same weight matrix $W^{(l)}$ regardless of how a neighbor $u$ is connected to the target node $v$. In heterogeneous graphs, different relationship types carry different semantics with different signal strength for the task. For example, two accounts connected through a `shares_payment_instrument` edge are potentially more telling about whether they belong to the same operator than two accounts connected through a `shares_website_template` edge.

R-GCN lets the model transform messages differently based on the relationship type $r$, by introducing **a separate learnable weight matrix for every relationship type in every layer**. Instead of a single $W^{(l)}$, we might have
$$
W^{(l)}_{\text{card}}, \quad W^{(l)}_{\text{device}}, \quad W^{(l)}_{\text{template}}, \quad W^{(l)}_{\text{address}}
$$

**The layer**:
$$
h_v^{(l+1)} = \sigma \left( W_0^{(l)}h_v^{(l)} + \sum_{r \in \mathcal R} \sum_{u \in \mathcal N_r(v)} \frac{1}{c_{v,r}} W^{(l)}_r h_u^{(l)} \right)
$$
where
- $\mathcal R$ is the set of all relationship types,
- $\mathcal N_r(v)$ is the set of neighbors connected to $v$ through relation $r$,
- $W_0^{(l)}$ is a learnable weight matrix used only for the node's own embedding,
- $W^{(l)}_r$ is the weight matrix for relation $r$,
- $c_{v,r}$ is a normalization factor; a common choice is $c_{v,r} = |\mathcal N_r(v)|$,
- $\sigma$ is an activation function, e.g., ReLU.

![R-GCN layer](../../../assets/machine_learning/01_graph_neural_networks/rgcn.png)

The layer **aggregates per relation type**. The term
$$
a^{(l)}_{v,r} = \sum_{u \in \mathcal N_r(v)} \frac{1}{c_{v,r}} W^{(l)}_r h_u^{(l)}
$$
is the aggregation for relation type $r$. With $c_{v,r} = |\mathcal N_r(v)|$ it is a mean aggregation:
$$
a_{v,r}^{(l)}=
W_r^{(l)}
\left(
\frac{1}{|\mathcal N_r(v)|}
\sum_{u\in\mathcal N_r(v)}h_u^{(l)}
\right)
$$
So there is one aggregated message vector per relation type. With $h^{(l)}_u \in \mathbb R^{d_l}$ and $W^{(l)}_r \in \mathbb R^{d_{l+1} \times d_l}$, we have $a^{(l)}_{v,r} \in \mathbb R^{d_{l+1}}$.

The outer sum adds the per-relation message vectors into a combined message vector:
$$
a_v^{(l)} = \sum_{r \in \mathcal R} a_{v,r}^{(l)} \in \mathbb R^{d_{l+1}}
$$
Consequently, all relation weight matrices must have the same shape: $W_r^{(l)} \in \mathbb R^{d_{l+1} \times d_l}$ for all $r \in \mathcal R$.

The self-connection $s_v^{(l)} = W_0^{(l)}h_v^{(l)}$ ensures that a node's own features are not discarded. Compactly:
$$
h^{(l+1)}_v = \sigma(s_v^{(l)} + a_v^{(l)})
$$

**Matrix formulation**: Let $A_r \in \mathbb R^{N \times N}$ be the adjacency matrix of relation $r$ and $D_r$ the relation-specific diagonal degree matrix with $(D_r)_{vv} = \sum_{u \in V} (A_r)_{vu}$, so that $(D_r^{-1})_{vv} = \frac{1}{(D_r)_{vv}}$. The product $D_r^{-1} A_r$ sums over all neighbors of a relation type and normalizes by the degree. It is the counterpart of $\sum_{u \in \mathcal N_r(v)} \frac{1}{c_{v,r}}$ in the per-node formula, for all nodes at once. The R-GCN layer is therefore
$$
\boxed{
H^{(l+1)}=
\sigma\left(
H^{(l)}W_0^{(l)\top}
+
\sum_{r\in\mathcal R}
D_r^{-1}A_rH^{(l)}W_r^{(l)\top}
\right)
}
$$

### 9.5 Directed Relations in R-GCN
R-GCNs support directed relationships. This matters because
- the semantics of a relationship are not the same in both directions, and
- the inverse relationship may still carry valuable information, so it should still be included in the updates.

Consider an account that makes payments to a beneficiary. The relationship is not symmetric, so we cannot simply add an edge of the same type from the beneficiary to the account. But excluding the reverse direction entirely would lose information. So we define a new relation type $\text{pays\_to}^{-1}$.

![Inverse relation](../../../assets/machine_learning/01_graph_neural_networks/rgcn_inverse_relation.png)

In general, for a relation $r$ we define a new relation type $r^{-1}$ with its own adjacency matrix $A_{r^{-1}} = A_r^\top$ and its own learnable weight matrix $W^{(l)}_{r^{-1}}$.

### 9.6 Relational Graph Attention Networks (RGAT)
**Motivation**: RGAT extends the GAT to heterogeneous, multi-relational graphs by combining two ideas:
- **R-GCN**: Learn different message transformations for different relation types.
- **GAT**: Learn different attention coefficients for individual neighbors.

RGAT thus learns both (1) **how to interpret information arriving through a specific relationship** and (2) **how much importance to assign to that information**.

In the R-GCN layer with mean aggregation, every neighbor within the same relation type receives the same weight:

![R-GCN: equal weights within a relation](../../../assets/machine_learning/01_graph_neural_networks/rgat_example_1.png)

RGAT addresses this limitation with attention:

![RGAT: learned weights within a relation](../../../assets/machine_learning/01_graph_neural_networks/rgat_example_2.png)

**The layer (additive attention)**: RGAT's layer is the R-GCN layer with the normalization coefficient $\frac{1}{c_{v,r}}$ replaced by a learned attention coefficient $\alpha_{vu}^{(l,r)}$, which decides how much importance to give the connection to node $u$:
$$
\boxed{
h_v^{(l+1)}=
\sigma\left(
W_0^{(l)}h_v^{(l)}
+
\sum_{r\in\mathcal R}
\sum_{u\in\mathcal N_r(v)}
\alpha_{vu}^{(l,r)}
W_r^{(l)}h_u^{(l)}
\right)
}
$$
There are two learnable parameters per layer and relation:
- $W_r^{(l)} \in \mathbb R^{d_{\text{out}} \times d_{\text{in}}}$, the weight matrix of relation $r$, and
- $a_r \in \mathbb R^{2d_{\text{out}}}$, the attention vector of relation $r$.

To obtain the attention coefficient of an edge $u\xrightarrow{r}v$:
1. Project both node embeddings:
    $$
    z_u^{(r)}=W_rh_u, \qquad z_v^{(r)}=W_rh_v
    $$
2. Compute the dot product with the attention vector $a_r$ and apply LeakyReLU to get the unnormalized attention score (logit):
    $$
    e_{vu}^{(r)}=
    \operatorname{LeakyReLU}
    \left(
    a_r^\top[z_v^{(r)}\Vert z_u^{(r)}]
    \right)
    $$
3. Normalize the scores with softmax, either only within the relation (WIRGAT)
    $$
    \alpha_{vu}^{(r)}=
    \frac{\exp(e_{vu}^{(r)})}
    {\displaystyle\sum_{w\in\mathcal N_r(v)}
    \exp(e_{vw}^{(r)})}
    $$
    or across relations (ARGAT)
    $$
    \alpha_{vu}^{(r)}=
    \frac{\exp(e_{vu}^{(r)})}
    {\displaystyle\sum_{s\in\mathcal R}
    \sum_{w\in\mathcal N_s(v)}
    \exp(e_{vw}^{(s)})}
    $$

The **weighted message** of an incoming edge is then
$$
m_{u\rightarrow v}^{(r)}=
\alpha_{vu}^{(r)}W_rh_u
$$
and the layer sums these messages together with the self-connection, as in the boxed equation above.

![A single RGAT layer](../../../assets/machine_learning/01_graph_neural_networks/rgat_single_layer.png)

**Multi-head attention**: Like the GAT, RGAT uses multiple attention heads. With $K$ heads, each relation $r$ has the weight matrices $W_{r,1}^{(l)}, \dots, W_{r,K}^{(l)}$ and the attention vectors $a_{r,1}^{(l)}, \dots, a_{r,K}^{(l)}$ per layer $l$. Each head independently computes
$$
h_{v,k}^{(l)}= \sigma \left(
\sum_{r\in\mathcal R}
\sum_{u\in\mathcal N_r(v)}
\alpha_{vu}^{(l,r,k)}
W_{r,k}^{(l)}h_u^{(l)}
\right)
$$
and the results are concatenated into the next layer's embedding:
$$
h^{(l+1)}_v = \Vert_{k=1}^K h_{v,k}^{(l)}
$$
As in the GAT, this lets a single layer focus on different parts of the embeddings.

![RGAT multi-head attention](../../../assets/machine_learning/01_graph_neural_networks/rgat_multihead.png)

### 9.7 Multiplicative Attention in RGAT
Multiplicative attention computes the unnormalized attention score $e_{vu}^{(r)}$ differently from the additive form above, in terms of:
- **Query**: What information is the receiving node looking for?
- **Key**: What information can the sending node offer?
- **Dot product**: How well does the offered information match the requested information?

Instead of an attention vector $a_r$ per relation, we learn a query matrix and a key matrix per relation, $Q_r, K_r \in \mathbb R^{d_a \times d_{\text{out}}}$, and compute
$$
q_v^{(r)}=Q_rz_v^{(r)}, \qquad k_u^{(r)}=K_rz_u^{(r)}, \qquad e_{vu}^{(r)}= (q_v^{(r)})^\top k_u^{(r)}
$$

![Multiplicative attention](../../../assets/machine_learning/01_graph_neural_networks/rgat_multiplicative_attention.png)

**Why multiplicative attention is more expressive**: In additive attention, the first half of $a_r$ always applies to the target node $v$ and the second half to the source node $u$:
$$
e_{vu}^{(r)}=
\operatorname{LeakyReLU}\left(
\underbrace{a_{\text{first}}^\top z_v^{(r)}}_{\text{target contribution}}
+
\underbrace{a_{\text{second}}^\top z_u^{(r)}}_{\text{source contribution}}
\right)
$$
Since $a_r$ is shared by all edges of relation $r$, the target contributes the same scalar to the score of every neighbor, so it cannot change the relative ranking of its neighbors. This limitation is known as **static attention**.

Multiplicative attention instead computes
$$
e_{vu}^{(r)}=
(Q_rz_v^{(r)})^\top(K_rz_u^{(r)})=
(z_v^{(r)})^\top
\underbrace{Q_r^\top K_r}_{\text{learned interaction matrix}}
z_u^{(r)}
=
\underbrace{
\left(K_r^\top Q_r z_v^{(r)}\right)^\top
}_{\text{target-dependent weighting vector}}
z_u^{(r)}
$$
Instead of a constant scalar, the target node contributes a vector that weights the individual dimensions of the source node $u$. Each target node therefore has its own criteria for ranking its neighbors.

### 9.8 Heterogeneous Graph Transformers (HGT)
**Motivation**: HGT is designed for heterogeneous graphs, i.e., graphs with different node and edge types. R-GCN and RGAT consider edge types but not node types. HGT considers both, through node-type-specific and edge-type-specific weights, which matters when the node types carry meaning as well. Moreover, HGT uses multiplicative attention, which makes it more expressive than R-GCN or additive RGAT.

A **meta-relation** is a triplet of two node types and an edge type, $(\tau(u), r, \tau(v))$. It describes a single typed edge, including the types of its source and target nodes.

An HGT layer has three components:
1. Heterogeneous mutual attention
2. Heterogeneous message passing
3. Target-specific aggregation

**Heterogeneous mutual attention**: Consider an edge $(u,r,v)$ with embeddings $h_u, h_v \in \mathbb R^d$. Each node type has three matrices, so with $M$ node types there are $3M$ of them (for a single attention head):
- The **query matrix** $Q_{\tau(v)}$ is applied to the target node $v$ and represents *what the target node is looking for*:
    $$
    q_v^{(l)} = Q_{\tau(v)}^{(l)} h_v^{(l)}
    $$
- The **key matrix** $K_{\tau(u)}$ is applied to the source node $u$ and represents *what characteristics make the source relevant to the target*:
    $$
    k_u^{(l)} = K_{\tau(u)}^{(l)} h_u^{(l)}
    $$
- The **value matrix** $V_{\tau(u)}$ is applied to the source node $u$ and represents *what information the source actually communicates*:
    $$
    b_u^{(l)} = V_{\tau(u)}^{(l)} h_u^{(l)}
    $$

Here $Q_{\tau(v)}, K_{\tau(u)}, V_{\tau(u)} \in \mathbb R^{d_h \times d}$ and $q_v^{(l)}, k_u^{(l)}, b_u^{(l)} \in \mathbb R^{d_h}$. Splitting the source node into a key and a value separates the information that determines relevance ($k_u^{(l)}$) from the information that is transmitted ($b_u^{(l)}$).

A standard transformer would compute the unnormalized attention as a scaled dot product:
$$
e_{vu} = \frac{( q_v^{(l)})^\top k_u^{(l)}}{\sqrt{d_h}}
$$
This ignores the relation type $r$. HGT therefore adds a relation-specific attention matrix $W_r^{\text{ATT}} \in \mathbb R^{d_h \times d_h}$:
$$
\boxed{
e_{vu}^{(r)}=
\frac{
q_v^\top W_r^{\text{ATT}}k_u
}{
\sqrt{d_h}
}
}
$$

![HGT attention logit](../../../assets/machine_learning/01_graph_neural_networks/hgt_attention_logit.png)

Expanding the equation shows that the score depends on the target node type, the edge type, and the source node type:
$$
e_{vu}^{(r)}=
\frac{
h_v^\top
\underbrace{Q_{\tau(v)}^\top}_{\text{target type}}
\underbrace{W_r^{\text{ATT}}}_{\text{edge type}}
\underbrace{K_{\tau(u)}}_{\text{source type}}
h_u
}{
\sqrt{d_h}
}
$$
The scores are normalized over all incoming edges of the target node:
$$
\alpha_{vu}^{(r)}=
\frac{\exp(e_{vu}^{(r)})}
{\displaystyle
\sum_{s\in\mathcal R}
\sum_{w\in\mathcal N_s(v)}
\exp(e_{vw}^{(s)})
}
$$

**Heterogeneous message passing**: Having determined how much attention each incoming edge gets, we determine what information it transmits. The message is the value vector multiplied by a relation-specific message matrix $W_r^{\text{MSG}} \in \mathbb R^{d_h \times d_h}$:
$$
\boxed{
m_{u\rightarrow v}^{(r)}
=W_r^{\text{MSG}}b_u \in \mathbb R^{d_h}
}
$$

**Target-specific aggregation**: First, sum all incoming messages weighted by their attention:
$$
\tilde{h}^{(l)}_v = \sum_{r \in \mathcal R} \sum_{u \in \mathcal N_r(v)} \alpha_{vu}^{(r)} m_{u\rightarrow v}^{(r)}
$$
Then apply a transformation matrix $A_{\tau(v)}^{(l)}$ that lets each type of receiving node interpret the aggregated information differently, and add a residual connection:
$$
\boxed{
h_v^{(l+1)}=
A_{\tau(v)}^{(l)}
\sigma(\tilde h_v^{(l)})
+h_v^{(l)}
}
$$
where $\sigma$ is an element-wise nonlinear activation function such as GELU or ReLU.

The entire layer:

![A full HGT layer](../../../assets/machine_learning/01_graph_neural_networks/hgt_full_layer.png)

HGT typically uses **multiple attention heads per layer** and concatenates their outputs:

![HGT multi-head attention](../../../assets/machine_learning/01_graph_neural_networks/hgt_multihead.png)

**Parameter count**: HGT has many learnable parameters. A single-head layer $l$ has
- $M$ query matrices $Q_{\tau}^{(l)}$, where $M$ is the number of node types,
- $M$ key matrices $K_{\tau}^{(l)}$,
- $M$ value matrices $V_{\tau}^{(l)}$,
- $|\mathcal R|$ attention matrices $W_r^{\text{ATT}}$,
- $|\mathcal R|$ message matrices $W_r^{\text{MSG}}$,
- $M$ target transformation matrices $A_{\tau}^{(l)}$.

## 10. Temporal Graphs

### 10.1 Motivation
Many graphs evolve over time. Temporal graph networks (TGNs) are useful when not only the current snapshot of a graph matters, but also its evolution.

Consider an example: an operator runs multiple accounts, all connected to the same payment card. Some of these accounts get banned. The operator notices and removes the card from the accounts that are still active. A snapshot of the graph without its history misses exactly the information that links the remaining accounts to the banned ones.

A related limitation of snapshot-based GNNs is that they do not capture *when* an event happened. Consider these two sequences:

![Two event sequences](../../../assets/machine_learning/01_graph_neural_networks/tgn_example_1.png)

Account A removed card 1 only after a related account was banned; account B removed it before. The sequences signal entirely different intent, but in a static snapshot they look the same:

![The same snapshot for both sequences](../../../assets/machine_learning/01_graph_neural_networks/tgn_example_2.png)

In a TGN, **every node maintains a persistent, learnable representation of its history, which is updated whenever the node participates in a new event**. The node representations "remember" previous events, even when those no longer appear as edges in the current graph.

The fundamental idea is that **each node has a persistent memory $s_v(t)$** that evolves as new events arrive:
$$
s_v(t_0)\rightarrow s_v(t_1)
\rightarrow s_v(t_2)\rightarrow\cdots
$$
The memory vector is overwritten; previous versions are not kept.

![Node memory over time](../../../assets/machine_learning/01_graph_neural_networks/tgn_mem_vector.png)

A TGN combines two fundamentally different neural network mechanisms:
- **A GRU, from recurrent neural networks**: captures how a node's own history evolves over time.
- **GNN message passing**: captures how a node is influenced by the histories of its neighbors.

### 10.2 Continuous-Time Dynamic Graphs
A continuous-time dynamic graph is represented as an ordered sequence of events:
$$
\mathcal E=(\epsilon_1,\epsilon_2,\ldots,\epsilon_N)
$$
Each event is a **timestamped edge event**
$$
\epsilon_k = (u_k, v_k, t_k, x_k)
$$
where $u_k$ is the source node, $v_k$ the target node, $t_k$ the timestamp, and $x_k$ the event or edge feature vector. For example:

| Timestamp | Source | Target | Event |
|---|---|---|---|
| 09:15:02 | Account A | Card 1 | Card attached |
| 09:18:43 | Account B | Card 1 | Card attached |
| 10:24:12 | Account A | Domain 1 | Domain verified |
| 14:31:09 | Account B | Card 1 | Card removed |
| 14:32:17 | Account B | Card 2 | Card attached |

![Continuous-time dynamic graph](../../../assets/machine_learning/01_graph_neural_networks/continuous_time_dynamic_graph_example.png)

The events are everything we need to construct the temporal graph. We can even construct the graph as of any time point $t$ by considering only the earlier events:
$$
\boxed{
\mathcal E_{<t}=\{(u_k,v_k,t_k,x_k)\mid t_k<t\}
}
$$

### 10.3 TGN Architecture
![TGN architecture](../../../assets/machine_learning/01_graph_neural_networks/tgn_architecture.png)

A TGN models the graph as a continuous-time dynamic graph; its inputs are the timestamped edge events $\epsilon_k = (u, v, t, x_{uv})$. Notation: $t$ is the time of the current, incoming event and $t^{-}$ the time just before it.

1. **Message function**: Computes messages $m_u(t)$ and $m_v(t)$ for both the source and the target node, based on the existing node memories $s_u(t^{-})$ and $s_v(t^{-})$, the time elapsed since each node's last event, and the edge features $x_{uv}$.
2. **Message aggregator**: Aggregates the pending messages per node:
    $$
    \tilde{m}_v = \operatorname{AGG}(m_v(t_1), \dots, m_v(t_k))
    $$
3. **Memory updater**: Has learned which parts of the old memory $s_v(t^{-})$ to keep and which parts of the new message $\tilde{m}_v$ to incorporate.
4. **Persistent node memory**: Holds one memory vector $s_v(t)$ per node $v$, overwritten each time the memory updater sends an update for that node. The memory is also an input to the message function of step 1.
5. **Graph embedding module**: The memory vectors only represent each node's own history and are not used directly for prediction tasks such as classification. A primary reason is staleness: a node's memory may not have changed in 30 days while its neighborhood has, so $s_v(t)$ is blind to recent changes in its local neighborhood.

    ![Stale memory](../../../assets/machine_learning/01_graph_neural_networks/tgn_staleness.png)

    The graph embedding module is an attention network that looks at the nodes the target node has interacted with historically, and computes an embedding $z_v(t)$ that is used for the actual prediction tasks.

### 10.4 Persistent Node Memory
- The node memory contains one vector $s_v(t) \in \mathbb R^{d_s}$ for every node $v$ in the graph. It is essentially a lookup table.
- Each vector is a **learned, potentially lossy compression** of the node's event history. The compression function itself is learned: what is retained or forgotten is learned indirectly through the downstream training objective.
- Memory updates are **event-driven**: when a node participates in an event, its memory is updated; between events, it remains unchanged.
- The node memory feeds both the message function (to compute updates) and the graph embedding module (to compute embeddings for prediction).

### 10.5 Message Function
**Time encoding**: A TGN encodes the time of an event as the time elapsed since the node's previous event:
$$
\Delta t_v = t - t_v^{\text{last}}
$$
This tells the model how much time has passed since the node's memory was last updated. The time between events can be a signal in itself; for example, rapid successive events can indicate automated or coordinated activity.

![Time between events](../../../assets/machine_learning/01_graph_neural_networks/tgn_time_encoding.png)

We could use the delta itself as the encoding, but a common formulation maps it to a vector
$$
\boxed{
\phi(\Delta t)=
\begin{pmatrix}
\cos(\omega_1\Delta t+b_1)\\
\cos(\omega_2\Delta t+b_2)\\
\vdots\\
\cos(\omega_{d_t}\Delta t+b_{d_t})
\end{pmatrix}
}
$$
where $\omega_i$ and $b_i$ are learnable parameters.

![Cosine time encoding at different frequencies](../../../assets/machine_learning/01_graph_neural_networks/tgn_time_encoding_2.png)

**Message computation**: Given an incoming event $(u, v, t, x_{uv})$, the message is typically computed by feeding the concatenation of the nodes' previous memories, the time encoding, and the event features into an MLP:
$$
\boxed{
m_u(t)=
\operatorname{MLP}_{\theta}
\left(
s_u(t^-)\Vert s_v(t^-)\Vert\phi(\Delta t_u)\Vert x_{uv}(t)
\right)
}
$$

![Message function](../../../assets/machine_learning/01_graph_neural_networks/tgn_message_function.png)

Step by step, we start with
$$
h_u(t)=s_u(t^-)\Vert s_v(t^-)
\Vert\phi(\Delta t_u)\Vert x_{uv}(t) \in \mathbb R^{d_{\text{concat}}}
$$
then compute
$$
a_u(t) = \operatorname{ReLU}(W_1 h_u(t) + b_1) \in \mathbb R^{d_1}
$$
with $W_1 \in \mathbb R^{d_1 \times d_{\text{concat}}}$ and $b_1 \in \mathbb R^{d_1}$, and finally
$$
m_u(t) = W_2 a_u(t) + b_2
$$
with $W_2 \in \mathbb R^{d_2 \times d_1}$ and $b_2 \in \mathbb R^{d_2}$.

Note that **a message is computed for both the source and the target node**: $m_u(t)$ and $m_v(t)$.

### 10.6 Message Aggregator
**Aggregation is performed per node**. A batch may contain multiple events per node, and thus multiple messages per node, which are aggregated:
$$
\boxed{
\tilde m_v=
\operatorname{AGG}
\left(
m_v(t_1),m_v(t_2),m_v(t_3)
\right)
}
$$
The aggregation function can vary: it can be a learned aggregator or a simple mean.

### 10.7 Memory Updater
The memory updater is a **Gated Recurrent Unit (GRU)** that computes a node's new memory from the aggregated messages and the previous memory:
$$
\boxed{
s_v(t)=\operatorname{GRU}_{\theta}
\left(\tilde m_v(t),s_v(t^-)\right)
}
$$
- The **update gate** determines how much of the previous memory to preserve:
    $$
    g_z = \operatorname{sigmoid}(W_z \tilde{m}_v(t) + U_z s_v(t^{-}) + b_z)
    $$
    with learnable $W_z \in \mathbb R^{d_s \times d_m}$, $U_z \in \mathbb R^{d_s \times d_s}$, and $b_z \in \mathbb R^{d_s}$.
- The **reset gate** determines how much the history should influence the candidate memory:
    $$
    g_r = \operatorname{sigmoid}(W_r \tilde{m}_v(t) + U_r s_v(t^{-}) + b_r)
    $$
    with learnable $W_r \in \mathbb R^{d_s \times d_m}$, $U_r \in \mathbb R^{d_s \times d_s}$, and $b_r \in \mathbb R^{d_s}$.
- Since the sigmoid is applied element-wise, $g_z, g_r \in (0,1)^{d_s}$.
- The **candidate memory** is a proposed new memory vector, not yet the final update:
    $$
    \tilde{s}_v(t) = \tanh(W_h \tilde{m}_v(t) + U_h(g_r \odot s_v(t^{-})) + b_h)
    $$
    where $\odot$ is element-wise multiplication. We use $\tanh$ because it is nonlinear, which lets the network learn nonlinear transformations, and because its values lie in $(-1,1)^{d_s}$; since they can be negative, the memory vector does not necessarily grow with each update.
- The **final memory update** is
    $$
    \boxed{
    s_v(t)=g_z\odot s_v(t^{-})+(1-g_z)\odot\tilde s_v(t)
    }
    $$
    The update gate $g_z$ controls, per dimension, how much of the old memory is kept and how much of the candidate memory is taken.

### 10.8 Embedding Module
The embedding module outputs a **vector $z_v(t) \in \mathbb R^{d_z}$ for a specific node $v$ at a specific time $t$**. Because the node memory $s_v(t)$ can be stale, the embedding module samples neighboring nodes and updates the target node's representation with their latest information.

The historical interaction neighborhood is
$$
\boxed{
\mathcal N_v(t)=
\{(u,t_{vu},x_{vu}):t_{vu}<t\}
}
$$
An interaction is essentially an event without the target node $v$ itself.

A node can have thousands or millions of past interactions, which we cannot process every time, so we sample a subset $\mathcal S_v(t) \subseteq \mathcal N_v(t)$. Typical sampling strategies:
- the $k$ most recent interactions,
- uniform sampling,
- recency-weighted sampling,
- time-window sampling (all interactions within a predefined time window).

The embedding module is a transformer:
1. Construct a representation of the target node itself, where $x_v(t)$ contains the available node features:
    $$
    c_v(t) = s_v(t^{-}) \,\Vert\, x_v(t)
    $$
2. For each sampled interaction, construct a representation of the neighbor:
    $$
    \boxed{
    c_{vu}(t)=
    s_u(t^-)
    \Vert x_u(t)
    \Vert x_{vu}(t_{vu})
    \Vert\phi(t-t_{vu})
    }
    $$
    It contains the neighbor's memory $s_u(t^{-})$, the neighbor's features at time $t$, the features of the historical interaction $x_{vu}(t_{vu})$, and an encoding $\phi(t - t_{vu})$ of the age of the interaction.
3. Apply multiplicative attention with query, key, and value matrices. The query $q_v(t) = Q c_v(t)$ represents the information $v$ is looking for, the key $k_{vu}(t) = K c_{vu}(t)$ the information the interaction presents about itself, and the value $b_{vu}(t) = V c_{vu}(t)$ the interaction's contribution. The normalized attention is computed in the standard way:
    $$
    e_{vu}(t) = \frac{q_v(t)^\top k_{vu}(t)}{\sqrt{d_h}} \quad \rightarrow \quad \alpha_{vu}(t) = \frac{\exp(e_{vu}(t))}{\sum_{w \in \mathcal S_v(t)} \exp(e_{vw}(t))}
    $$
4. Aggregate the values:
    $$
    a_v(t) = \sum_{u \in \mathcal S_v(t)} \alpha_{vu}(t) b_{vu}(t)
    $$
5. Feed the aggregated information, concatenated with the target's own representation, into an MLP:
    $$
    z_v(t) = \operatorname{MLP}(c_v(t) \,\Vert\, a_v(t))
    $$

This description is simplified to single-head attention; in practice, multi-head attention is used. It also only uses direct neighbors; multi-hop aggregation is possible as well.

## 11. Graph Anomaly Detection

### 11.1 Egonets and OddBall
An **egonet** is the local subgraph surrounding a node $v$: the connections from $v$ to its neighbors, and also the connections among the neighbors. It has the vertex set
$$
V_v = \{v\} \cup \mathcal N(v)
$$
and the edge set
$$
E_v = \{(i,j) \in E \mid i, j \in V_v \}
$$

![Egonet](../../../assets/machine_learning/01_graph_neural_networks/egonet_example.png)

With $N_v = |V_v|$ nodes and $|E_v|$ edges, the density of an undirected egonet is
$$
D_v = \frac{2|E_v|}{N_v(N_v -1)}
$$
the fraction of all possible edges that exist. A density close to 1 means that almost all nodes share an edge; a density close to 0 means that almost none do.

The OddBall paper distinguishes three types of egonets:
- **Star**: The ego node connects to many nodes that have no relationship with each other.
- **Intermediate**: The neighbors show some interconnectedness.
- **Clique**: Every node is connected to every other node.

![Egonet types](../../../assets/machine_learning/01_graph_neural_networks/egonet_types.png)

OddBall identifies which of these structures are unusual relative to the rest of the graph. For example, in a graph where most egonets are near-cliques, a near-star is an anomaly.

**Egonet density power law**: The paper observes that in many real-world graphs, egonets approximately follow a power law between their number of nodes and number of edges:
$$
E_v \approx C \cdot N_v^\alpha
$$
where $C$ and $\alpha$ are obtained by fitting. Taking the logarithm gives a line:
$$
\log E_v = \log C + \alpha \log N_v
$$

![Egonet power law](../../../assets/machine_learning/01_graph_neural_networks/egonet_power_law.png)

This gives the **expected number of edges** for an ego node $v$,
$$
\hat{E}_v = C N^\alpha_v
$$
and the anomaly score is the absolute logarithmic residual:
$$
\boxed{
a_v=\left|\log E_v-\log\hat E_v\right|
}
$$

**Egonet weight power law**: The same principle extends to weighted graphs. Instead of counting edges, we sum the edge weights,
$$
W_v = \sum_{e \in E_v} w_e
$$
fit the power law
$$
W_v \approx C_w E_v^\beta
$$
and again compute
$$
\boxed{
a_v=\left|\log W_v-\log\hat W_v\right|
}
$$

Given a graph, the **output** of OddBall is a vector with one anomaly score per node:
$$
\mathcal G\xrightarrow{\text{OddBall}}
\begin{pmatrix}
a_1\\a_2\\\vdots\\a_n
\end{pmatrix}
$$

### 11.2 GNN Autoencoders
A GNN autoencoder follows the same principle as a conventional autoencoder: **learn a compressed representation of the input, then try to reconstruct the original from it**.

A GNN has two fundamental inputs:
- **Node attributes $X$**: the properties of each node.
- **Graph structure $A$**: how the nodes are connected.

A GNN autoencoder can learn to reconstruct either or both.

A primary motivation is anomaly detection: the autoencoder fails to reconstruct nodes or structure that deviate strongly from the norm, so comparing the reconstruction to the original reveals the anomalies.

![Reconstruction error reveals anomalies](../../../assets/machine_learning/01_graph_neural_networks/anomaly_detection.png)

### 11.3 DOMINANT
DOMINANT is a graph autoencoder that **reconstructs both the node features and the graph connections**.

A standard GNN encoder (such as a GCN) produces one embedding $z_v \in \mathbb R^{d}$ per node:
$$
Z =
\begin{bmatrix}
z_1 \\
z_2 \\
\vdots \\
z_n
\end{bmatrix}
\in \mathbb R^{n \times d}
$$
The embeddings feed two separate decoders:
- **Attribute decoder**: reconstructs the node features $X$.
- **Structure decoder**: reconstructs the adjacency matrix $A$ (or similar).

![DOMINANT architecture](../../../assets/machine_learning/01_graph_neural_networks/gnn_autoencoder_dominant.png)

**Structure decoder**: Predicts whether an edge exists between two nodes, using the fact that $ZZ^\top \in \mathbb R^{n \times n}$ has the shape of $A$. A simple approach takes the element-wise sigmoid of $ZZ^\top$:
$$
\hat A = \sigma(ZZ^\top), \qquad \hat A_{uv} = \sigma(z_u^\top z_v)
$$
so that every entry of the reconstruction lies between 0 and 1. Optionally, the embeddings first pass through another layer (or set of layers),
$$
Z_S = \operatorname{ReLU}(\tilde AZW_S)
$$
before the reconstruction
$$
\hat A = \sigma(Z_S Z_S^\top)
$$

**Attribute decoder**: Reconstructs the original feature vector of every node:
$$
\boxed{\hat X=\operatorname{Decoder}_X(Z,A)}
$$
Two natural implementations:
- **MLP-based**: Feed $Z$ through a standard MLP,
    $$
    H = \operatorname{ReLU}(Z W_1 + b_1), \qquad \hat X = H W_2 + b_2
    $$
    with $W_1 \in \mathbb R^{d_Z \times d_H}$ and $W_2 \in \mathbb R^{d_H \times d_X}$. This is a conventional autoencoder decoder applied to graph-derived embeddings; it does not directly use the graph structure.
- **GCN-based** (what DOMINANT uses): Additionally uses the embeddings of neighboring nodes to reconstruct the attributes of a target node, e.g., with two layers:
    $$
    H = \operatorname{ReLU}(\tilde A ZW_1), \qquad \hat X = \tilde A H W_2
    $$

**Losses**: The **structural reconstruction loss** is the squared Frobenius norm
$$
\mathcal L_S = \|A - \hat A\|^2_F = \sum_{u=1}^N\sum_{v=1}^N (A_{uv} - \hat A_{uv})^2
$$
which penalizes both existing edges that were not reconstructed and non-existing edges that were. The **attribute reconstruction loss** is analogous:
$$
\mathcal L_X = \|X - \hat X\|^2_F = \sum_{u=1}^N\sum_{j=1}^{d_x} (X_{uj} - \hat X_{uj})^2
$$
The joint loss is
$$
\mathcal L = \alpha \mathcal L_S + (1 - \alpha)\mathcal L_X
$$
where $\alpha \in [0,1]$ controls the relative importance of structure and attributes. The joint loss updates all parameters, including those of the shared encoder.

![DOMINANT loss](../../../assets/machine_learning/01_graph_neural_networks/dominant_loss.png)

**Anomaly scores**: A trained model gives an attribute anomaly score
$$
a_v^X = \sum_{j=1}^{d_x} (X_{vj} - \hat X_{vj})^2
$$
a structural anomaly score
$$
a_v^S = \sum_{u=1}^{N} (A_{vu} - \hat A_{vu})^2
$$
or a combined score
$$
a_v = \alpha \cdot a_v^S + (1-\alpha)\cdot a_v^X
$$
The result is a vector of anomaly scores $a \in \mathbb R^N$, by which we rank the nodes.
