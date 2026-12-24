## 1. Message Passing

- Q: A core part of GNNs is message passing. Explain how it works. <!-- id: machine_learning-01-0001 -->
- Q: Explain the intuitive ideas behind message passing. <!-- id: machine_learning-01-0002 -->

## 2. GNN Architecture

- Q: Describe the general architecture of a GNN. What are its inputs? Which steps or layers exist? How is it trained? <!-- id: machine_learning-01-0003 -->

## 3. Graph Convolutional Networks (GCN)

- Q: Describe the message passing layer of the Graph Convolutional Network (GCN). <!-- id: machine_learning-01-0004 -->
- Q: What are advantages of GCNs? <!-- id: machine_learning-01-0005 -->
- Q: A problem of GCNs is **oversmoothing**. What is oversmoothing, and how can it be addressed? <!-- id: machine_learning-01-0006 -->
- Q: A problem of GCNs is **oversquashing**. What is oversquashing? <!-- id: machine_learning-01-0007 -->
- Q: A limitation of GCN are the fixed neighbor weights that only depend on the node degrees: $\widehat{A}_{uv} = \frac{1}{\sqrt{d_u d_v}}$. Why is this a limitation? <!-- id: machine_learning-01-0008 -->
- Q: A limitation of GCN is that it ideally wants homophily in the graph. Explain why that is a potential limitation. <!-- id: machine_learning-01-0009 -->
- Q: What are some scalability issues of GCNs? <!-- id: machine_learning-01-0010 -->

## 4. GraphSAGE

- Q: Describe the message passing layer of GraphSAGE (Graph Sample and Aggregate). <!-- id: machine_learning-01-0011 -->
- Q: Describe how mini-batch training works for GraphSAGE. <!-- id: machine_learning-01-0012 -->
- Q: In (mini-batch) GraphSAGE, why do we usually compute the node set $V_l$ and edge set $E_l$ for each layer $l = 0, \dots, L$ before we even reach the message-passing layers? <!-- id: machine_learning-01-0013 -->
- Q: In mini-batch GraphSAGE, how does the sampler construct node and edge sets per layer $l$? How are they then stored? <!-- id: machine_learning-01-0014 -->
- Q: In mini-batch GraphSAGE describe how $H^{(i)}$ changes over the layers. Suppose you have $L$ layers in total, which nodes does $H^{(i)}$ represent? <!-- id: machine_learning-01-0015 -->
- Q: What are some limitations of GraphSAGE? <!-- id: machine_learning-01-0016 -->
- Q: Explain how data-parallel (distributed) mini-batch GraphSAGE training works. <!-- id: machine_learning-01-0017 -->

## 5. Graph Attention Networks (GAT)

- Q: Describe the message passing layer of GAT (Graph Attention Network). <!-- id: machine_learning-01-0018 -->
- Q: The GAT architecture uses multi-head attention in its message-passing layers. Please explain what that looks like, and what the benefits of multiple heads (as opposed to one head) are? <!-- id: machine_learning-01-0019 -->

## 6. Choosing Between GCN, GraphSAGE, and GAT

- Q: What are trade-offs between GCN, GraphSAGE, and GAT? When would you use which? <!-- id: machine_learning-01-0020 -->

## 7. Link Prediction

- Q: Describe what link prediction is. <!-- id: machine_learning-01-0021 -->
- Q: What is a concrete use case of link prediction? <!-- id: machine_learning-01-0022 -->
- Q: Describe the general architecture of a GNN-based link prediction model. <!-- id: machine_learning-01-0023 -->
- Q: A link decoder processes pairs of nodes. Processing all pairs of nodes is $\mathcal O(N^2)$, which is infeasible for large graphs. How is this problem solved? <!-- id: machine_learning-01-0024 -->
- Q: A potential link decoder architecture is the **dot-product decoder**. How does it work? Properties? <!-- id: machine_learning-01-0025 -->
- Q: A potential link decoder architecture is the **bilinear decoder**. How does it work? Properties? <!-- id: machine_learning-01-0026 -->
- Q: A potential link decoder architecture is the **DistMult decoder**. How does it work? Properties? <!-- id: machine_learning-01-0027 -->
- Q: A potential link decoder architecture is the **MLP decoder**. How does it work? Properties? <!-- id: machine_learning-01-0028 -->
- Q: A potential loss function for a link prediction decoder is the **Binary cross-entropy (BCE)**. Explain how it works, and why it might be used for link prediction. <!-- id: machine_learning-01-0029 -->
- Q: A potential loss function for a link prediction decoder is the **Weighted binary cross-entropy (BCE)**. Explain how it works, and why it might be used for link prediction. <!-- id: machine_learning-01-0030 -->
- Q: A potential loss function for a link prediction decoder is the **Focal loss**. Explain how it works, and why it might be used for link prediction. <!-- id: machine_learning-01-0031 -->
- Q: A potential loss function for a link prediction decoder is the **Bayesian Personalized Ranking (BPR) loss**. Explain how it works, and why it might be used for link prediction. <!-- id: machine_learning-01-0032 -->
- Q: What are use cases where a BPR-trained link prediction model could be useful? <!-- id: machine_learning-01-0033 -->

## 8. Inductive vs. Transductive Learning

- Q: Explain what it means when a method/model is either inductive or transductive. <!-- id: machine_learning-01-0034 -->
- Q: For the following methods, determine whether they are inductive or transductive: Label spreading, PageRank, Connected components, Louvain, DeepWalk, node2vec, struc2vec, GBMs on graph features, GCN, GraphSAGE and GAT. <!-- id: machine_learning-01-0035 -->
- Q: Can transductive methods still be used online? <!-- id: machine_learning-01-0036 -->

## 9. Heterogeneous Graphs

- Q: In heterogeneous graphs, what is a **metapath**? <!-- id: machine_learning-01-0037 -->
- Q: How is a metapath count matrix $M_{\mathcal P}$ for a given metapath $P : A \rightarrow r_1 \rightarrow B \rightarrow \dots \rightarrow r_k \rightarrow Z$ constructed? What do its entries mean? <!-- id: machine_learning-01-0038 -->
- Q: What are concrete use cases for metapaths? <!-- id: machine_learning-01-0039 -->
- Q: What is the intuition and motivation behind Relational Graph Convolutional Network (R-GCN)? <!-- id: machine_learning-01-0040 -->
- Q: Describe the message passing layer of the Relational Graph Convolutional Network (R-GCN). <!-- id: machine_learning-01-0041 -->
- Q: An important property of R-GCNs is that they support directed relationships. Briefly explain why that might be important and how R-GCNs can naturally handle this. <!-- id: machine_learning-01-0042 -->
- Q: What is the intuition and motivation behind Relational Graph Attention Network (RGAT)? <!-- id: machine_learning-01-0043 -->
- Q: Describe the message passing layer of the RGAT (using additive attention, not multiplicative attention). <!-- id: machine_learning-01-0044 -->
- Q: Explain how multiplicative attention works in RGAT. <!-- id: machine_learning-01-0045 -->
- Q: Explain why multiplicative attention is more expressive than additive attention in RGAT. <!-- id: machine_learning-01-0046 -->
- Q: What is the intuition and motivation behind the Heterogeneous Graph Transformers (HGT) architecture? <!-- id: machine_learning-01-0047 -->
- Q: What is a **meta-relation**? <!-- id: machine_learning-01-0048 -->
- Q: Describe the message passing layer of the HGT. <!-- id: machine_learning-01-0049 -->

## 10. Temporal Graphs

- Q: What is the motivation and intuition behind temporal graph networks (TGN)? <!-- id: machine_learning-01-0050 -->
- Q: Explain how a **continuous-time dynamic graph** is modeled. <!-- id: machine_learning-01-0051 -->
- Q: Describe the high-level architecture/components of a TGN. <!-- id: machine_learning-01-0052 -->
- Q: Describe the TGNs **persistent node memory component**. <!-- id: machine_learning-01-0053 -->
- Q: Describe how the TGNs **message function component** works. <!-- id: machine_learning-01-0054 -->
- Q: Describe how the TGNs **message aggregating component** works. <!-- id: machine_learning-01-0055 -->
- Q: Describe how the TGNs **memory updating component** works. <!-- id: machine_learning-01-0056 -->
- Q: Explain how the **embedding module** of the TGN works. <!-- id: machine_learning-01-0057 -->

## 11. Graph Anomaly Detection

- Q: Describe the egonet/OddBall approach to anomaly detection. <!-- id: machine_learning-01-0058 -->
- Q: Describe the intuition and motivation behind GNN autoencoders. <!-- id: machine_learning-01-0059 -->
- Q: Describe the DOMINANT GNN autoencoder architecture. <!-- id: machine_learning-01-0060 -->
