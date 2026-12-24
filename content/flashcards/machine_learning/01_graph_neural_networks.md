---
course: machine_learning
chapter: 1
---
# Graph Neural Networks

## 1. Message Passing

### Q: A core part of GNNs is message passing. Explain how it works.
id: machine_learning-01-0001
source: 1
kind: explain
tags: graph-ml

- **Initial embeddings**: $h_v^{(0)} = \operatorname{ENCODE}(x_v)$, where $x_v$ are the input features of node $v$; $H^{(l)} \in \mathbb R^{N \times d_l}$ stacks all node vectors after $l$ layers.
- **A layer is a function of the node representations and the graph**: $H^{(l+1)} = \operatorname{GNNLayer}_l(H^{(l)}, A)$, with $A$ the (possibly normalized) adjacency matrix. Every layer updates the representation of every node.
- **Message**: for every pair $u, v$ sharing an edge, compute what $u$ sends to $v$, usually from both nodes' representations and optionally edge features: $m_{u \rightarrow v}^{(l)} = \operatorname{MESSAGE}_l(h_v^{(l)}, h_u^{(l)}, e_{uv})$.
- **Aggregation**: combine the messages from all neighbors: $m_v^{(l)} = \operatorname{AGGREGATE}_l(\{m_{u \rightarrow v}^{(l)} : u \in \mathcal N(v)\})$.
- **Update**: combine the node's previous vector with the aggregated message: $h_v^{(l+1)} = \operatorname{UPDATE}_l(h_v^{(l)}, m_v^{(l)})$.
- **Layers and hops**: each layer includes information from nodes one hop further away, so incorporating information from nodes $l$ hops away needs at least $l$ layers.

### Q: Explain the intuitive ideas behind message passing.
id: machine_learning-01-0002
source: 1.1
kind: explain
tags: graph-ml

- **Context matters**: a node's meaning or behavior often cannot be understood from its own features alone; its relationships to other nodes provide additional information.
- **What a node is and where it sits**: message passing learns representations that capture both what a node is and the context in which it exists, by incorporating information from the surrounding graph.
- **No hand-picked patterns**: a GNN does not require deciding in advance which graph patterns matter; it learns which representations matter from labeled examples.

## 2. GNN Architecture

### Q: Describe the general architecture of a GNN. What are its inputs? Which steps or layers exist? How is it trained?
id: machine_learning-01-0003
source: 2
kind: explain
tags: graph-ml

- **Inputs**: the adjacency matrix $A \in \mathbb R^{N \times N}$ (or an altered form) and a node feature matrix $X \in \mathbb R^{N \times d}$, whose features need not come from the graph itself.
- **Encoder (optional)**: transforms $X$ into $H^{(0)}$; a fully connected layer with activation, an MLP, or an entire neural network.
- **Message passing layers**: compute $H^{(1)}, \dots, H^{(k)}$.
- **Output layer**: computes the output from $H^{(k)}$, for example a classification head.
- **Training**: compute the loss on the labeled data and update all weights through backpropagation.

## 3. Graph Convolutional Networks (GCN)

### Q: Describe the message passing layer of the Graph Convolutional Network (GCN).
id: machine_learning-01-0004
source: 3.1
kind: explain
tags: graph-ml

- **Normalized adjacency with self-loops**: $\hat{A} = D^{-1/2}(A+I)D^{-1/2}$, with entries $\frac{1}{\sqrt{\deg(u)\deg(v)}}$ for connected $u, v$, $\frac{1}{\deg(u)}$ on the diagonal, 0 otherwise.
- **Layer**: $H^{(l+1)} = \sigma(\hat{A}H^{(l)}W^{(l)})$, with $W^{(l)} \in \mathbb R^{d_l \times d_{l+1}}$ learnable.
- **Aggregation as one matrix product**: $M^{(l)} = \hat{A}H^{(l)}$ performs neighbor aggregation for every node simultaneously; per node $m_v^{(l)} = \sum_{u \in \mathcal N(v) \cup \{v\}} \frac{1}{\sqrt{\deg(u)\deg(v)}} h_u^{(l)}$.
- **Transformation and activation**: $Z^{(l)} = M^{(l)}W^{(l)}$, then $H^{(l+1)} = \sigma(Z^{(l)})$, e.g. ReLU.

### Q: What are advantages of GCNs?
id: machine_learning-01-0005
source: 3.2
kind: recall
tags: graph-ml

- **Relatively simple and interpretable.**
- **Can be computationally efficient**, because messages and aggregation are computed with a single matrix operation.

### Q: A problem of GCNs is **oversmoothing**. What is oversmoothing, and how can it be addressed?
id: machine_learning-01-0006
source: 3.3
kind: recall
tags: graph-ml

The multiplication with $\hat{A}$ averages neighboring nodes, so after enough layers the embeddings of neighboring nodes become **so similar that they are hard to distinguish**. Addressed by **limiting the number of message passing layers** (GCNs commonly have only 2 or 3) and by **normalization strategies**.

### Q: A problem of GCNs is **oversquashing**. What is oversquashing?
id: machine_learning-01-0007
source: 3.4
kind: recall
tags: graph-ml

Information from a potentially huge number of distant nodes is **compressed into a fixed-dimensional embedding**, so not every piece of information can be preserved; a single important relationship may be diluted by many other connections. E.g. with 10 neighbors per node, after three layers a node's embedding receives information from 1000 nodes.

### Q: A limitation of GCN are the fixed neighbor weights that only depend on the node degrees: $\widehat{A}_{uv} = \frac{1}{\sqrt{d_u d_v}}$. Why is this a limitation?
id: machine_learning-01-0008
source: 3.5
kind: explain
tags: graph-ml

- **No learned per-edge weight**: the GCN does not learn an individual weight for each connection.
- **Missing edge semantics**: different kinds of connections count exactly the same if their incident nodes have the same degrees, regardless of what the connection represents; e.g. two accounts sharing a payment instrument vs. sharing a product image are treated the same.

### Q: A limitation of GCN is that it ideally wants homophily in the graph. Explain why that is a potential limitation.
id: machine_learning-01-0009
source: 3.6
kind: explain
tags: graph-ml

- **Homophily**: connected nodes tend to have similar characteristics or labels.
- **GCNs smooth information over edges**, so they perform particularly well on homophilous graphs.
- **Limitation for graphs that are not homophilous**: in many real-world graphs nodes with different labels can easily be connected, for example by sharing the same infrastructure.

### Q: What are some scalability issues of GCNs?
id: machine_learning-01-0010
source: 3.7
kind: explain
tags: graph-ml, performance

- **Embedding memory**: $H^{(l)}$ holds a $d_l$-dimensional embedding for every node; with float32, $d_l = 128$, and $10^8$ nodes that is 51.2 GB.
- **Inference**: must hold $H^{(l)}$ and $H^{(l+1)}$ at once, over 100 GB in that example.
- **Training**: gradients need the forward pass, so $H^{(l)}$ must be retained for every layer, which quickly grows to enormous sizes; gradients and $\hat{A}$ must also be stored.
- **Compute**: each layer costs approximately $\mathcal O(|E| d_l)$ even with sparse multiplication, expensive with billions of edges.

## 4. GraphSAGE

### Q: Describe the message passing layer of GraphSAGE (Graph Sample and Aggregate).
id: machine_learning-01-0011
source: 4.1
kind: explain
tags: graph-ml

- **Sampling**: aggregate over a sampled subset $\mathcal S^{(l)}(v) \subseteq \mathcal N(v)$ instead of the full neighborhood (e.g. 25 of 5000 neighbors).
- **Flexible aggregation**: mean $m_v^{(l)} = \frac{1}{|\mathcal S^{(l)}(v)|}\sum_{u \in \mathcal S^{(l)}(v)} h_u^{(l)}$; pooling (shared network per neighbor, then element-wise max) $m_v^{(l)} = \max_{u} \{\sigma(W_{\text{pool}}^{(l)}h_u^{(l)} + b_{\text{pool}}^{(l)})\}$; or LSTM over a randomly ordered sequence of neighbor embeddings.
- **Update**: concatenate own and aggregated embedding and transform: $h_v^{(l+1)} = \sigma(W^{(l)}[h_v^{(l)} \Vert m_v^{(l)}] + b^{(l)})$.
- **Separate self and neighbor transforms**: equivalently $h_v^{(l+1)} = \sigma(W_{\text{self}}^{(l)}h_v^{(l)} + W_{\text{nei}}^{(l)}m_v^{(l)} + b^{(l)})$.

### Q: Describe how mini-batch training works for GraphSAGE.
id: machine_learning-01-0012
source: 4.2
kind: explain
tags: graph-ml

- **Batches**: split the $N$ nodes into $\frac{N}{B}$ batches of size $B$ and do forward pass and backpropagation one batch at a time.
- **$L$-hop dependency**: $L$ layers encode information from nodes up to $L$ hops away, so representations of all nodes within $L$ hops of any target node are needed.
- **Steps**: select $B$ target nodes; sample neighbors recursively up to $L$ hops; retrieve input features $X$ and connections $E$ of the sampled nodes; compute $H^{(l)}$ layer by layer; compute the loss for the $B$ targets; backpropagate and update the parameters.

### Q: In (mini-batch) GraphSAGE, why do we usually compute the node set $V_l$ and edge set $E_l$ for each layer $l = 0, \dots, L$ before we even reach the message-passing layers?
id: machine_learning-01-0013
source: 4.3
kind: explain
tags: graph-ml

- **Efficiency**: the sets make the message passing computations efficient.
- **Only needed nodes**: at layer $l$ only nodes at most $L-l$ hops from the targets are needed; $V_l$ says for which nodes the update must be computed, and no node further away has to be computed.
- **Fast aggregation**: $E_l$ says which nodes each current representation is connected to, which makes the aggregation step fast.

### Q: In mini-batch GraphSAGE, how does the sampler construct node and edge sets per layer $l$? How are they then stored?
id: machine_learning-01-0014
source: 4.3
kind: explain
tags: graph-ml

- **Recursive sampling from the batch**: start with $V_L = B$; with $\mathcal S_l(v)$ at most $K$ sampled direct neighbors, $V_l = V_{l+1} \cup \bigcup_{v \in V_{l+1}} \mathcal S_l(v)$ for $l = L-1, \dots, 0$.
- **Edge sets**: $E_l = \{(u,v) : v \in V_{l+1}, u \in \mathcal S_l(v)\}$.
- **Node set storage**: each layer has a local mapping from global node ID to local row index in $H^{(l)}$.
- **Edge set storage**: edges are local index pairs (`src`, `dst` arrays), with a mapping for source nodes (current layer) and one for destination nodes (next layer).

### Q: In mini-batch GraphSAGE describe how $H^{(i)}$ changes over the layers. Suppose you have $L$ layers in total, which nodes does $H^{(i)}$ represent?
id: machine_learning-01-0015
source: 4.4
kind: explain
tags: graph-ml

- **Which nodes**: $H^{(i)}$ holds the embeddings of the sampled nodes at most $L-i$ hops from any target node: $H^{(i)} = \{h_v^{(i)} : v \in \mathcal N_{\leq L-i}(B)\}$.
- **$H^{(0)} = \operatorname{ENCODE}(X)$** covers all sampled nodes up to $L$ hops away and is the largest.
- **Shrinking**: each layer has fewer rows than the previous one.
- **$H^{(L)}$** holds only the embeddings of the mini-batch $B$.

### Q: What are some limitations of GraphSAGE?
id: machine_learning-01-0016
source: 4.5
kind: explain
tags: graph-ml

- **Information loss through sampling**: important neighbors may not be sampled.
- **Sampling variance**: different sampled neighborhoods can give different embeddings for the same node, potentially inconsistent predictions.
- **Neighborhood explosion**: neighborhood size grows approximately as $\mathcal O(k^L)$ ($k$ samples per node); with 25 samples and 3 layers up to $1 + 25 + 25^2 + 25^3 = 16{,}276$ nodes, costing memory (features, connections, intermediate representations) and computation.

### Q: Explain how data-parallel (distributed) mini-batch GraphSAGE training works.
id: machine_learning-01-0017
source: 4.6
kind: explain
tags: graph-ml, distributed-systems

- **Distributed graph storage**: node features $X$ and edges $E$ stored on multiple machines.
- **Distributed graph samplers**: CPU-based workers that each receive a batch $B_i$, sample neighbors up to $L$ hops, build $V_l$ and $E_l$, retrieve features $X$, and transfer the tensors and graph structure to their GPU worker.
- **GPU replicas**: each GPU has its own model replica and computes forward and backward pass on its own batch to get a gradient $g_i$; e.g. 4 GPUs with a global batch of 1024 get 256 nodes each.
- **AllReduce**: the $K$ GPUs compute the average gradient $g = \frac{1}{K}\sum_i g_i$ and each applies the same update $\theta' = \operatorname{OptimizerStep}(\theta, g)$, so the replicas stay consistent.
- **Epochs**: multiple epochs, with batches reshuffled each epoch.

## 5. Graph Attention Networks (GAT)

### Q: Describe the message passing layer of GAT (Graph Attention Network).
id: machine_learning-01-0018
source: 5.1
kind: explain
tags: graph-ml

- **Linear transformation**: $z_v^{(l)} = W^{(l)}h_v^{(l)}$, $W^{(l)}$ shared by all nodes.
- **Attention scores**: $e_{vu} = \operatorname{LeakyReLU}(a^\top[z_v \Vert z_u])$ with learnable $a \in \mathbb R^{2d_{out}}$.
- **Softmax normalization**: $\alpha_{vu} = \frac{\exp(e_{vu})}{\sum_{k \in \mathcal N(v) \cup \{v\}}\exp(e_{vk})}$, a probability distribution over the neighborhood.
- **Weighted aggregation**: $m_v^{(l)} = \sum_{u \in \mathcal N(v) \cup \{v\}} \alpha_{vu} z_u$.
- **Activation**: $h_v^{(l+1)} = \sigma(m_v^{(l)})$.

### Q: The GAT architecture uses multi-head attention in its message-passing layers. Please explain what that looks like, and what the benefits of multiple heads (as opposed to one head) are?
id: machine_learning-01-0019
source: 5.2
kind: explain
tags: graph-ml

- **Single-head limitation**: each neighbor gets one scalar $\alpha_{vu}$ applied to every dimension of $z_u$, so entries cannot be weighted differently, though dimensions may learn different things of different importance.
- **Heads**: each head $i$ has its own $W_i$ and $a_i$, takes the full $h_v^{(l)}$, and computes projection, attention, softmax, weighted aggregation and $h'_{v,i} = \sigma(m_v^{(i)})$.
- **Concatenation**: $h_v^{(l+1)} = h'_{v,1} \Vert \cdots \Vert h'_{v,K}$; each head computes a slice of the update (e.g. $K = 8$ heads of size 32 from $d_{\text{in}} = 128$).
- **Benefit**: different coefficients for separate slices; each head learns which features are important (via $W_i$) and which neighbors are important (via $a_i$), e.g. one head for financial relationships, one for content similarity, one for shared infrastructure.

## 6. Choosing Between GCN, GraphSAGE, and GAT

### Q: What are trade-offs between GCN, GraphSAGE, and GAT? When would you use which?
id: machine_learning-01-0020
source: 6
kind: explain
tags: graph-ml

- **GCN**: computationally efficient (especially with sparse $A$), downweights high-degree nodes, simple; but cannot learn which neighbors are more informative and full-graph training is expensive on large graphs. Use when simplicity and efficiency matter most: the neighborhood structure is informative enough without learned weighting.
- **GraphSAGE**: excellent scalability via sampling, predictable compute and memory, mini-batch and distributed training, inductive, separate self/neighbor transforms, flexible aggregation; but sampling misses neighbors, adds variance, and has neighborhood explosion. Use when scalability matters most (large, dynamic graph, inference on unseen nodes).
- **GAT**: learns which neighbors are informative, inductive, very flexible; but extra computation per edge and head and more memory for attention coefficients. Use when neighbor importance matters most: different neighbors provide substantially different types and qualities of information; without considering scalability it is likely the best option.
- **Combine**: the ideas can be mixed, e.g. a **sampled GAT** when both scalability and neighbor importance matter.

## 7. Link Prediction

### Q: Describe what link prediction is.
id: machine_learning-01-0021
source: 7.1
kind: recall
tags: graph-ml

Predicting **which edges are missing or will appear in the future**, by estimating $p_{uv} = P((u,v) \in E^* \mid G, X)$, with $G$ the observed graph, $E^*$ the true or future edges, $X$ the features. In heterogeneous graphs the relationship type can be included: $p^{(r)}_{uv} = P((u,r,v) \in E^* \mid G, X)$.

### Q: What is a concrete use case of link prediction?
id: machine_learning-01-0022
source: 7.2
kind: recall
tags: graph-ml

**Entity resolution**, e.g. whether two business records represent the **same real-world business** (to merge them), or whether two accounts are run by the **same operator** (e.g. a new account belonging to the operator of a suspended one), with the score used for review, as a feature for downstream models, or for graph augmentation.

### Q: Describe the general architecture of a GNN-based link prediction model.
id: machine_learning-01-0023
source: 7.3
kind: explain
tags: graph-ml

- **Encoder**: a typical GNN (GCN, GraphSAGE, GAT) outputs an embedding for every node: $H^{(L)} = \text{GNN}_\theta(G, X) \in \mathbb R^{N \times d}$.
- **Decoder**: for each candidate pair, extracts $h_u = H^{(L)}_{u,:}$ and $h_v = H^{(L)}_{v,:}$ and computes $\hat p_{uv} = \sigma(f_\phi(h_u, h_v))$, where $f_\phi$ produces a logit and $\sigma$ is the sigmoid.

### Q: A link decoder processes pairs of nodes. Processing all pairs of nodes is $\mathcal O(N^2)$, which is infeasible for large graphs. How is this problem solved?
id: machine_learning-01-0024
source: 7.4
kind: recall
tags: graph-ml

A **two-stage approach: candidate generation, then link prediction**. Up to $K$ candidates per node reduce decoder passes to $\mathcal O(K \cdot N)$. Candidates come from **graph proximity** (nodes 2 to 3 hops away) or **ANN search** for the top-$K$ most similar embeddings (GNN embeddings trained for similarity, or other embeddings of the node or entity).

### Q: A potential link decoder architecture is the **dot-product decoder**. How does it work? Properties?
id: machine_learning-01-0025
source: 7.5
kind: explain
tags: graph-ml

- **How**: $\hat p_{uv} = \sigma(h_u^\top h_v)$.
- **No learnable parameters**: the GNN must learn embeddings whose dot product is predictive.
- **Properties**: highly scalable at $\mathcal O(d)$ per candidate edge; limited expressiveness; symmetric, $\hat p_{uv} = \hat p_{vu}$.

### Q: A potential link decoder architecture is the **bilinear decoder**. How does it work? Properties?
id: machine_learning-01-0026
source: 7.6
kind: explain
tags: graph-ml

- **How**: learnable $W \in \mathbb R^{d \times d}$, $\hat p_{uv} = \sigma(h_u^\top W h_v)$, i.e. $s_{uv} = \sum_{i}\sum_{j} h_{u,i}W_{ij}h_{v,j}$.
- **Learns interactions between different embedding dimensions.**
- **Properties**: more expressive than dot product; $\mathcal O(d^2)$ per candidate pair; not necessarily symmetric.

### Q: A potential link decoder architecture is the **DistMult decoder**. How does it work? Properties?
id: machine_learning-01-0027
source: 7.7
kind: explain
tags: graph-ml

- **Relation-aware**: inputs are $u$, $v$ and relationship type $r$; each $r$ has a learnable vector $w_r \in \mathbb R^d$, i.e. a diagonal matrix $W_r = \operatorname{diag}(w_r)$.
- **Score**: $\hat p_{uv}^{(r)} = \sigma(\sum_{i} h_{u,i}w_{r,i}h_{v,i}) = \sigma(h_u^\top W_r h_v)$.
- **Intuition**: different relationships depend on different embedding dimensions; unimportant dimensions get $w_{r,i}$ near 0, important ones larger absolute values.
- **Properties**: handles relationship types (relevant for heterogeneous graphs); $\mathcal O(d)$ per candidate edge; symmetric.

### Q: A potential link decoder architecture is the **MLP decoder**. How does it work? Properties?
id: machine_learning-01-0028
source: 7.8
kind: explain
tags: graph-ml

- **How**: a standard feedforward network of fully connected layers, nonlinear activations, and a scalar output; e.g. concatenate $z_{uv} = h_u \Vert h_v$, two ReLU hidden layers, a linear output logit $s_{uv}$, then $\hat p_{uv} = \sigma(s_{uv})$.
- **Properties**: the most expressive of the decoders (learns complex nonlinear interactions between dimensions); fairly expensive at $\mathcal O(d^2)$ per candidate pair; not symmetric.

### Q: A potential loss function for a link prediction decoder is the **Binary cross-entropy (BCE)**. Explain how it works, and why it might be used for link prediction.
id: machine_learning-01-0029
source: 7.9
kind: explain
tags: graph-ml

- **Formula**: $\mathcal L = -\frac{1}{|\mathcal B|}\sum_{(u,v) \in \mathcal B}[y_{uv}\log\hat p_{uv} + (1-y_{uv})\log(1-\hat p_{uv})]$.
- **Positive pair** contributes $-\log\hat p_{uv}$: near 0 when $\hat p_{uv} \to 1$, large when $\hat p_{uv} \to 0$; **negative pair** analogously $-\log(1-\hat p_{uv})$.
- **Why**: the labels are binary, either the edge should exist or not.

### Q: A potential loss function for a link prediction decoder is the **Weighted binary cross-entropy (BCE)**. Explain how it works, and why it might be used for link prediction.
id: machine_learning-01-0030
source: 7.10
kind: explain
tags: graph-ml, class-imbalance

- **Formula**: $\mathcal L = -\frac{1}{|\mathcal B|}\sum_{(u,v) \in \mathcal B}[w_+y_{uv}\log\hat p_{uv} + w_-(1-y_{uv})\log(1-\hat p_{uv})]$.
- **Weights**: increase $w_-$ to penalize errors on negatives more, $w_+$ to penalize errors on positives more.
- **Why**: when either false positives or false negatives should be penalized more heavily.

### Q: A potential loss function for a link prediction decoder is the **Focal loss**. Explain how it works, and why it might be used for link prediction.
id: machine_learning-01-0031
source: 7.11
kind: explain
tags: graph-ml, class-imbalance

- **$p_t$**: $\hat p_{uv}$ if $y_{uv} = 1$, else $1 - \hat p_{uv}$; close to 1 when the prediction is close to the label.
- **Class weight $\alpha_t$**: $\alpha$ for positives, $1-\alpha$ for negatives; high $\alpha$ if positives are rare, low if negatives are rare.
- **Modulating factor**: $\gamma$ controls how strongly easy examples are discounted.
- **Formula**: $\mathcal L_{\text{focal}} = -\alpha_t(1-p_t)^\gamma\log(p_t)$.
- **Why**: extends BCE by discounting easy predictions and addressing class imbalance; for learning hard decision boundaries and/or class imbalance.

### Q: A potential loss function for a link prediction decoder is the **Bayesian Personalized Ranking (BPR) loss**. Explain how it works, and why it might be used for link prediction.
id: machine_learning-01-0032
source: 7.12
kind: explain
tags: graph-ml

- **Pairwise ranking**: directly optimizes the relative ordering of candidate edges, scoring positive relationships above negative ones.
- **Triplets** $(u, v^+, v^-)$: anchor, known positive, known or sampled presumed negative.
- **Decoder used twice**, outputting scores: $s^+ = f_\phi(h_u, h_{v^+})$, $s^- = f_\phi(h_u, h_{v^-})$.
- **Loss**: what matters is the margin $\Delta = s^+ - s^-$; $\mathcal L_{\text{BPR}} = -\log\sigma(s^+ - s^-) = \log(1 + e^{-\Delta})$, averaged over a batch of triplets; small when $s^+$ is large relative to $s^-$.
- **Output**: a raw ranking score, not a calibrated probability.

### Q: What are use cases where a BPR-trained link prediction model could be useful?
id: machine_learning-01-0033
source: 7.12
kind: explain
tags: graph-ml

- **Review queue prioritization**: rank candidates for a known account of interest by score and fill a review queue.
- **Top-$K$ related-entity retrieval**: $R_u = \operatorname{TopK}_{v \in C(u)} s_{uv}$, passed to downstream classifiers or systems.
- **Group expansion**: for known group members $S$, rank related nodes, aggregate, e.g. $s(v, S) = \max_{u \in S} s_{uv}$, investigate the top candidates and add confirmed members.

## 8. Inductive vs. Transductive Learning

### Q: Explain what it means when a method/model is either inductive or transductive.
id: machine_learning-01-0034
source: 8
kind: recall
tags: graph-ml, ml-fundamentals

- **Transductive**: outputs are defined only for examples present at training time; it learns a value per example, not a function from features to outputs, so it does not work for new examples.
- **Inductive**: learns a function that applies to any example, seen or unseen.

### Q: For the following methods, determine whether they are inductive or transductive: Label spreading, PageRank, Connected components, Louvain, DeepWalk, node2vec, struc2vec, GBMs on graph features, GCN, GraphSAGE and GAT.
id: machine_learning-01-0035
source: 8
kind: recall
tags: graph-ml

- **Inductive**: GAT, GraphSAGE, GBMs on graph features.
- **Transductive**: label spreading, PageRank, connected components, Louvain, DeepWalk, node2vec, struc2vec, GCN.

### Q: Can transductive methods still be used online?
id: machine_learning-01-0036
source: 8
kind: recall
tags: graph-ml, serving

**Yes, with a caveat**: their outputs are served as **features to inductive models**. They are computed on a schedule and the freshest values written to a feature store, from which inductive models read them in real time.

## 9. Heterogeneous Graphs

### Q: In heterogeneous graphs, what is a **metapath**?
id: machine_learning-01-0037
source: 9.1
kind: recall
tags: graph-ml

A **sequence of node types and edge types that describes a particular semantic relationship** between nodes, a pattern a path must follow, e.g. Account $\rightarrow$ Card $\rightarrow$ Account (two accounts sharing a card). It can be arbitrarily long. Idea: it matters not only whether two nodes are connected, but how.

### Q: How is a metapath count matrix $M_{\mathcal P}$ for a given metapath $\mathcal P : A \rightarrow r_1 \rightarrow B \rightarrow \dots \rightarrow r_k \rightarrow Z$ constructed? What do its entries mean?
id: machine_learning-01-0038
source: 9.2
kind: recall
tags: graph-ml

**Multiply the relationship-specific adjacency matrices**: $M_{\mathcal P} = A_{r_1}A_{r_2}\dots A_{r_k}$ (the same $A_r$ can appear more than once). $(M_{\mathcal P})_{uv} = x$ means **$x$ instances of the metapath connect $u$ and $v$**.

### Q: What are concrete use cases for metapaths?
id: machine_learning-01-0039
source: 9.3
kind: explain
tags: graph-ml, feature-engineering

- **Feature engineering**: e.g. for an LGBM with known labeled accounts $S$, $f_{\mathcal P}(v) = \sum_{u \in S}(M_{\mathcal P})_{vu}$ counts metapath instances connecting $v$ to labeled accounts.
- **Similarity / related-entity retrieval**: PathSim $s_{\mathcal P}(u,v) = \frac{2M_{\mathcal P}(u,v)}{M_{\mathcal P}(u,u) + M_{\mathcal P}(v,v)}$, normalizing for densely connected nodes; e.g. similarity of an account to known accounts of interest.
- **Heterogeneous GNNs**: metapaths define which nodes exchange messages, e.g. HAN does message passing per metapath and combines them with learned semantic attention $z_v = \sum_{\mathcal P}\beta_{\mathcal P}z_v^{\mathcal P}$.

### Q: What is the intuition and motivation behind Relational Graph Convolutional Network (R-GCN)?
id: machine_learning-01-0040
source: 9.4
kind: explain
tags: graph-ml

- **GCN ignores how neighbors are connected**: it uses the same $W^{(l)}$ regardless of the connection to $v$.
- **Relations differ**: in heterogeneous graphs relationship types carry different semantics and signal strength, e.g. `shares_payment_instrument` is potentially more telling for "same operator" than `shares_website_template`.
- **Idea**: transform messages differently per relationship type via a separate learnable weight matrix for every relationship type in every layer.

### Q: Describe the message passing layer of the Relational Graph Convolutional Network (R-GCN).
id: machine_learning-01-0041
source: 9.4
kind: explain
tags: graph-ml

- **Layer**: $h_v^{(l+1)} = \sigma(W_0^{(l)}h_v^{(l)} + \sum_{r \in \mathcal R}\sum_{u \in \mathcal N_r(v)}\frac{1}{c_{v,r}}W_r^{(l)}h_u^{(l)})$, with $\mathcal N_r(v)$ the neighbors via relation $r$ and commonly $c_{v,r} = |\mathcal N_r(v)|$.
- **Per-relation aggregation**: $a_{v,r}^{(l)}$ is one aggregated (mean) message vector per relation type.
- **Sum over relations**: $a_v^{(l)} = \sum_r a_{v,r}^{(l)}$, so all $W_r^{(l)}$ must have the same shape $d_{l+1} \times d_l$.
- **Self-connection**: $W_0^{(l)}h_v^{(l)}$ keeps the node's own features; $h_v^{(l+1)} = \sigma(s_v^{(l)} + a_v^{(l)})$.
- **Matrix form**: $H^{(l+1)} = \sigma(H^{(l)}W_0^{(l)\top} + \sum_r D_r^{-1}A_rH^{(l)}W_r^{(l)\top})$.

### Q: An important property of R-GCNs is that they support directed relationships. Briefly explain why that might be important and how R-GCNs can naturally handle this.
id: machine_learning-01-0042
source: 9.5
kind: explain
tags: graph-ml

- **Why**: the semantics of a relationship differ by direction, yet the inverse direction can still carry valuable information that should be included; e.g. an account `pays_to` a beneficiary is not symmetric.
- **How**: for each relation $r$ define a new relation type $r^{-1}$ with adjacency $A_{r^{-1}} = A_r^\top$ and its own weight matrix $W_{r^{-1}}^{(l)}$.

### Q: What is the intuition and motivation behind Relational Graph Attention Network (RGAT)?
id: machine_learning-01-0043
source: 9.6
kind: explain
tags: graph-ml

- **Combines R-GCN and GAT**: relation-specific message transformations plus attention coefficients for individual neighbors.
- **Learns two things**: how to interpret information arriving through a specific relationship, and how much importance to assign to it.
- **Fixes R-GCN's equal weights**: with mean aggregation every neighbor within a relation type gets the same weight.

### Q: Describe the message passing layer of the RGAT (using additive attention, not multiplicative attention).
id: machine_learning-01-0044
source: 9.6
kind: explain
tags: graph-ml

- **Layer**: the R-GCN layer with $\frac{1}{c_{v,r}}$ replaced by learned $\alpha_{vu}^{(l,r)}$: $h_v^{(l+1)} = \sigma(W_0^{(l)}h_v^{(l)} + \sum_r\sum_{u \in \mathcal N_r(v)}\alpha_{vu}^{(l,r)}W_r^{(l)}h_u^{(l)})$.
- **Parameters per layer and relation**: $W_r^{(l)}$ and attention vector $a_r \in \mathbb R^{2d_{\text{out}}}$.
- **Attention**: project $z_u^{(r)} = W_rh_u$, $z_v^{(r)} = W_rh_v$; score $e_{vu}^{(r)} = \operatorname{LeakyReLU}(a_r^\top[z_v^{(r)} \Vert z_u^{(r)}])$; softmax within the relation (WIRGAT) or across relations (ARGAT).
- **Weighted message**: $m_{u \rightarrow v}^{(r)} = \alpha_{vu}^{(r)}W_rh_u$, summed with the self-connection.
- **Multi-head**: $K$ heads with own $W_{r,k}$, $a_{r,k}$, outputs concatenated.

### Q: Explain how multiplicative attention works in RGAT.
id: machine_learning-01-0045
source: 9.7
kind: explain
tags: graph-ml

- **Query**: what information the receiving node is looking for; **key**: what the sending node can offer; **dot product**: how well they match.
- **Parameters**: instead of $a_r$, a query and key matrix per relation, $Q_r, K_r \in \mathbb R^{d_a \times d_{\text{out}}}$.
- **Score**: $q_v^{(r)} = Q_rz_v^{(r)}$, $k_u^{(r)} = K_rz_u^{(r)}$, $e_{vu}^{(r)} = (q_v^{(r)})^\top k_u^{(r)}$.

### Q: Explain why multiplicative attention is more expressive than additive attention in RGAT.
id: machine_learning-01-0046
source: 9.7
kind: explain
tags: graph-ml

- **Additive splits into two terms**: $e_{vu}^{(r)} = \operatorname{LeakyReLU}(a_{\text{first}}^\top z_v^{(r)} + a_{\text{second}}^\top z_u^{(r)})$.
- **Static attention**: since $a_r$ is shared by all edges of $r$, the target contributes the same scalar to every neighbor's score, so it cannot change the relative ranking of its neighbors.
- **Multiplicative**: $e_{vu}^{(r)} = (z_v^{(r)})^\top Q_r^\top K_r z_u^{(r)} = (K_r^\top Q_r z_v^{(r)})^\top z_u^{(r)}$; the target contributes a vector that weights the source's dimensions, so each target has its own criteria for ranking its neighbors.

### Q: What is the intuition and motivation behind the Heterogeneous Graph Transformers (HGT) architecture?
id: machine_learning-01-0047
source: 9.8
kind: explain
tags: graph-ml

- **Node types too**: R-GCN and RGAT consider edge types but not node types; HGT uses node-type-specific and edge-type-specific weights, which matters when node types carry meaning.
- **More expressive**: it uses multiplicative attention, more expressive than R-GCN or additive RGAT.

### Q: What is a **meta-relation**?
id: machine_learning-01-0048
source: 9.8
kind: recall
tags: graph-ml

A **triplet of two node types and an edge type, $(\tau(u), r, \tau(v))$**: it describes a single typed edge including the types of its source and target nodes.

### Q: Describe the message passing layer of the HGT.
id: machine_learning-01-0049
source: 9.8
kind: explain
tags: graph-ml

- **Heterogeneous mutual attention**: per node type query, key, value matrices: $q_v = Q_{\tau(v)}h_v$ (what the target looks for), $k_u = K_{\tau(u)}h_u$ (what makes the source relevant), $b_u = V_{\tau(u)}h_u$ (what the source communicates); score $e_{vu}^{(r)} = \frac{q_v^\top W_r^{\text{ATT}}k_u}{\sqrt{d_h}}$, depending on target type, edge type and source type; softmax over all incoming edges of the target.
- **Heterogeneous message passing**: $m_{u \rightarrow v}^{(r)} = W_r^{\text{MSG}}b_u$.
- **Target-specific aggregation**: $\tilde h_v = \sum_r\sum_{u \in \mathcal N_r(v)}\alpha_{vu}^{(r)}m_{u \rightarrow v}^{(r)}$, then $h_v^{(l+1)} = A_{\tau(v)}\sigma(\tilde h_v) + h_v^{(l)}$ (type-specific transformation plus residual).
- **Multiple heads** per layer, outputs concatenated; many parameters (a single-head layer has $3M$ for Q/K/V, $|\mathcal R|$ each for $W^{\text{ATT}}$ and $W^{\text{MSG}}$, $M$ for $A_\tau$).

## 10. Temporal Graphs

### Q: What is the motivation and intuition behind temporal graph networks (TGN)?
id: machine_learning-01-0050
source: 10.1
kind: explain
tags: graph-ml

- **Evolution matters**: useful when not only the current snapshot matters but also the graph's evolution; e.g. after some accounts are banned the operator removes the shared card from the rest, and a snapshot loses the link.
- **When matters**: snapshots do not capture when events happened; removing a card before or after a related ban signals different intent but looks the same in a snapshot.
- **Persistent node memory**: every node keeps a learnable memory $s_v(t)$ of its history, updated (overwritten) when it participates in an event, remembering events no longer visible as edges.
- **Two mechanisms**: a GRU for a node's own history, and GNN message passing for the influence of neighbors' histories.

### Q: Explain how a **continuous-time dynamic graph** is modeled.
id: machine_learning-01-0051
source: 10.2
kind: recall
tags: graph-ml

As an **ordered sequence of timestamped edge events** $\mathcal E = (\epsilon_1, \dots, \epsilon_N)$ with $\epsilon_k = (u_k, v_k, t_k, x_k)$: source, target, timestamp, event or edge features. The graph as of time $t$ is built from the earlier events $\mathcal E_{<t} = \{(u_k, v_k, t_k, x_k) \mid t_k < t\}$.

### Q: Describe the high-level architecture/components of a TGN.
id: machine_learning-01-0052
source: 10.3
kind: explain
tags: graph-ml

- **Input**: timestamped edge events $(u, v, t, x_{uv})$.
- **Message function**: messages $m_u(t)$, $m_v(t)$ for source and target from their memories $s_u(t^-)$, $s_v(t^-)$, time since each node's last event, and $x_{uv}$.
- **Message aggregator**: aggregates pending messages per node into $\tilde m_v$.
- **Memory updater**: learned to decide what of the old memory to keep and what of the new message to incorporate.
- **Persistent node memory**: one vector $s_v(t)$ per node, overwritten on update, also input to the message function.
- **Graph embedding module**: memory can be stale (blind to recent neighborhood changes), so an attention network over historical interaction partners computes $z_v(t)$ used for prediction.

### Q: Describe the TGNs **persistent node memory component**.
id: machine_learning-01-0053
source: 10.4
kind: explain
tags: graph-ml

- **Lookup table**: one vector $s_v(t) \in \mathbb R^{d_s}$ per node.
- **Learned, potentially lossy compression** of the node's event history; what is kept or forgotten is learned indirectly via the downstream objective.
- **Event-driven updates**: updated when the node participates in an event, unchanged between events.
- **Feeds** both the message function and the graph embedding module.

### Q: Describe how the TGNs **message function component** works.
id: machine_learning-01-0054
source: 10.5
kind: explain
tags: graph-ml

- **Time encoding**: $\Delta t_v = t - t_v^{\text{last}}$, time since the node's memory was last updated (rapid events can signal automated activity); commonly mapped to $\phi(\Delta t) = (\cos(\omega_i\Delta t + b_i))_{i=1}^{d_t}$ with learnable $\omega_i$, $b_i$.
- **Message**: an MLP over the concatenation of memories, time encoding and event features: $m_u(t) = \operatorname{MLP}_\theta(s_u(t^-) \Vert s_v(t^-) \Vert \phi(\Delta t_u) \Vert x_{uv}(t))$, e.g. a ReLU hidden layer then a linear layer.
- **Both endpoints**: a message is computed for source and target, $m_u(t)$ and $m_v(t)$.

### Q: Describe how the TGNs **message aggregating component** works.
id: machine_learning-01-0055
source: 10.6
kind: recall
tags: graph-ml

**Aggregation is per node**: a batch may contain several events, hence several messages, per node, combined as $\tilde m_v = \operatorname{AGG}(m_v(t_1), m_v(t_2), m_v(t_3))$. The aggregator can be **learned or a simple mean**.

### Q: Describe how the TGNs **memory updating component** works.
id: machine_learning-01-0056
source: 10.7
kind: explain
tags: graph-ml

- **A GRU**: $s_v(t) = \operatorname{GRU}_\theta(\tilde m_v(t), s_v(t^-))$.
- **Update gate**: $g_z = \operatorname{sigmoid}(W_z\tilde m_v(t) + U_zs_v(t^-) + b_z)$, how much of the previous memory to preserve.
- **Reset gate**: $g_r = \operatorname{sigmoid}(W_r\tilde m_v(t) + U_rs_v(t^-) + b_r)$, how much history influences the candidate.
- **Candidate memory**: $\tilde s_v(t) = \tanh(W_h\tilde m_v(t) + U_h(g_r \odot s_v(t^-)) + b_h)$; tanh is nonlinear, and its values in $(-1, 1)$ can be negative, so the memory does not necessarily grow with each update.
- **Final update**: $s_v(t) = g_z \odot s_v(t^-) + (1 - g_z) \odot \tilde s_v(t)$, per dimension mixing old and candidate memory.

### Q: Explain how the **embedding module** of the TGN works.
id: machine_learning-01-0057
source: 10.8
kind: explain
tags: graph-ml

- **Purpose**: outputs $z_v(t)$ for node $v$ at time $t$, refreshing possibly stale memory with neighbors' latest information.
- **Sampled history**: from $\mathcal N_v(t) = \{(u, t_{vu}, x_{vu}) : t_{vu} < t\}$ sample $\mathcal S_v(t)$ (k most recent, uniform, recency-weighted, or time-window).
- **Representations**: target $c_v(t) = s_v(t^-) \Vert x_v(t)$; neighbor $c_{vu}(t) = s_u(t^-) \Vert x_u(t) \Vert x_{vu}(t_{vu}) \Vert \phi(t - t_{vu})$.
- **Attention**: $q_v = Qc_v$, $k_{vu} = Kc_{vu}$, $b_{vu} = Vc_{vu}$; $e_{vu} = \frac{q_v^\top k_{vu}}{\sqrt{d_h}}$, softmax over $\mathcal S_v(t)$; $a_v(t) = \sum_u\alpha_{vu}b_{vu}$.
- **Output**: $z_v(t) = \operatorname{MLP}(c_v(t) \Vert a_v(t))$; in practice multi-head, and multi-hop is possible.

## 11. Graph Anomaly Detection

### Q: Describe the egonet/OddBall approach to anomaly detection.
id: machine_learning-01-0058
source: 11.1
kind: explain
tags: graph-ml, anomaly-detection

- **Egonet**: subgraph of $v$ and its neighbors including edges among neighbors, $V_v = \{v\} \cup \mathcal N(v)$, $E_v = \{(i,j) \in E \mid i,j \in V_v\}$; density of an undirected egonet $D_v = \frac{2|E_v|}{N_v(N_v-1)}$.
- **Egonet types**: star (ego connects to many mutually unrelated nodes), intermediate (some interconnectedness among neighbors), clique (every node connected to every other); OddBall finds structures unusual relative to the rest of the graph (e.g. a near-star among near-cliques).
- **Density power law**: $E_v \approx C \cdot N_v^\alpha$ fitted; expected edges $\hat E_v = CN_v^\alpha$; score $a_v = |\log E_v - \log\hat E_v|$.
- **Weight power law**: $W_v = \sum_{e \in E_v} w_e \approx C_wE_v^\beta$; score $a_v = |\log W_v - \log\hat W_v|$.
- **Output**: one anomaly score per node.

### Q: Describe the intuition and motivation behind GNN autoencoders.
id: machine_learning-01-0059
source: 11.2
kind: explain
tags: graph-ml, anomaly-detection

- **Autoencoder principle**: learn a compressed representation of the input, then reconstruct the original from it.
- **What to reconstruct**: node attributes $X$, graph structure $A$, or both.
- **Anomaly detection**: the autoencoder fails to reconstruct nodes or structure that deviate strongly from the norm, so comparing reconstruction and original reveals anomalies.

### Q: Describe the DOMINANT GNN autoencoder architecture.
id: machine_learning-01-0060
source: 11.3
kind: explain
tags: graph-ml, anomaly-detection

- **Encoder**: a standard GNN (e.g. GCN) gives one embedding per node, $Z \in \mathbb R^{n \times d}$, feeding two decoders.
- **Structure decoder**: reconstructs $A$, e.g. $\hat A = \sigma(ZZ^\top)$, optionally after $Z_S = \operatorname{ReLU}(\tilde AZW_S)$.
- **Attribute decoder**: reconstructs $X$; DOMINANT uses a GCN-based decoder, e.g. $H = \operatorname{ReLU}(\tilde AZW_1)$, $\hat X = \tilde AHW_2$.
- **Loss**: $\mathcal L = \alpha\mathcal L_S + (1-\alpha)\mathcal L_X$ with squared Frobenius norms $\|A - \hat A\|_F^2$ and $\|X - \hat X\|_F^2$, updating all parameters including the shared encoder.
- **Anomaly score**: $a_v = \alpha \cdot a_v^S + (1-\alpha) \cdot a_v^X$ (or either alone), per-node reconstruction errors; nodes ranked by score.
