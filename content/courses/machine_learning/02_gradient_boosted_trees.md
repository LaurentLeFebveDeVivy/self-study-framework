# Gradient Boosted Trees

## 1. CART
**CART** stands for Classification And Regression Tree. 

### 1.1 Architecture
Defining characteristics of a CART tree:
- The input is a feature vector $ \mathbf x_i = (x_{i1}, \dots, x_{id})$ (single example) or a feature matrix $X \in \mathbb R^{n \times d}$ for multiple observations.
- It is a binary tree. Each node has at two or zero children.
- A node $u$ represents a subset $R_u$ of the training observations $X$. In the illustration below, the root node represents all observations. The left internal node represents all customers whose subscription is younger than 30 days. The right internal node represents all customers whose subscription is older than 30 days. So, a node itself does not represent the split of its own check, but rather the result of the parent node's check. 
- Any non-leaf node splits into two children based on the value of a single feature $x_j$ and a corresponding threshold $t$. All observations whose $x_j$ is smaller than the threshold go to the left child, while all others go to the right child:
    $$
    R_{\text{left}} = \{ \mathbf x_i \in R_u : x_j \le t \}
    $$

    $$
    R_{\text{right}} = \{ \mathbf x_i \in R_u : x_j > t \}
    $$
- Leaf nodes represents a final partition of the feature space and contain the prediction assigned to that region $R_u$. The prediction assigned to the region is typically some aggregate of the target values of the observations that fall into that region. 

![Cart Tree Structure](../../../assets/machine_learning/02_gradient_boosted_trees/cart_tree_example.png)

Geometrically, each split is a line that divides the remaining feature space into two regions.

![Cart Tree Geometric Interpretation](../../../assets/machine_learning/02_gradient_boosted_trees/cart_tree_geometric_interpretation.png)

### 1.2 Regression vs. Classification Trees

The key distinction between regression and classification trees is how predictions (leaf values) are computed. 

In **classification trees** the tree computes the empirical class distribution for each within each region/leaf $R_j$. The empirical probability for a given class $k$ is simply the fraction of the targets with class $k$

$$
\hat p_{jk} = \frac{1}{N_j} \sum_{i:x_i \in R_j} 1(y_i = k)
$$

For example, if $R_j$ consists of 100 examples, 90 of which are labeled as churn, 5 as downgrade and 5 as retain, we have the probability distribution
$$
\hat P(Y=y) = \begin{cases}
0.9, \quad  y = \text{churn}\\
0.05, \quad y = \text{downgrade}\\
0.05, \quad y = \text{retain}\\
\end{cases}
$$

The predicted class for a new observation is simply the majority class of the region it falls into. 

$$
\hat y_j = \arg \max_{k}  \hat p_{jk}
$$

In **regression trees** a leaf value is the aggregation of the target values in that region. A common choice is the arithmetic mean:
$$
\hat y_{j} = \frac{1}{N_j} \sum_{i:x_i \in R_j} y_i
$$


Note that regression trees can be used for classification models. I.e., a classification GBM can use CART regression trees internally. 


### 1.3 As a Function

A CART tree can be seen as a **piecewise constant function**:

$$
f(\mathbf x_i)
= \begin{cases}
v_1 & \mathbf x_i \in R_1 \\
\vdots & \vdots \\
v_\ell & \mathbf x_i \in R_\ell
\end{cases}
$$

where $R_j$ is the region of the $j$-th leaf, and $v_j$ is the value associated with that leaf.

For the example above, we have

$$
f(\mathbf x_i)=
\begin{cases}
0.35 & \mathbf x_i \in R_1\\
0.91 & \mathbf x_i \in R_2\\
0.08 & \mathbf x_i \in R_3\\
0.72 & \mathbf x_i \in R_4
\end{cases}
$$

## 2. Gradient Boosted Machines (GBM) Architecture

### 2.1 General Architecture
A GBM is simply an ensemble of $M$ CART trees that together produce a raw score for a data point $\mathbf x$. 

$$
F_M(\mathbf x) = F_0 + \eta \sum_{m=1}^M h_m(\mathbf x)
$$

where 
- $F_0 = \arg \min_{c \in \mathbb R} \sum_{i=1}^N \mathcal L(y_i, c)$ is the initial prediction of the GBM before any CART tree has been constructed. It is typically a constant chosen to minimize the loss function across the entire training dataset.
- $h_m$ is the $m$-th CART tree. 
- $\eta$ is the learning rate hyperparameter. It controls how much each CART tree contributes to the ensemble's prediction. Smaller learning rates generally require more trees but often improve generalization.

When we make a prediction for a new data point $\mathbf x$, we run the data point through each tree $h_m$ to compute a score. We sum all tree scores and the initial prediction $F_0$ into a final raw score $F_M(\mathbf x_i)$. 

The raw score may again be transformed before entering a loss function. For example, if we want to produce a probability, we can consider the cumulative output of the trees to be the logit $z_i = F_M(\mathbf x_i)$, and subsequently feed that into the sigmoid function

$$
p_i = \sigma(z_i) = \frac{1}{1 + e^{-z_i}}
$$


### 2.2 Customer Score GBM Architecture

A natural architectural choice to produce a customer score would be to use **binary classification GBMs**, as they output scores between 0 and 1. A binary classification GBM is an ensemble of regression CARTs and a sigmoid function at the end. For a given data point $(\mathbf x_i, y_i)$, the predicted probability is

$$
p_i =  \sigma \left( F_0 + \eta \sum_{m=1}^M h_m(\mathbf x_i) \right)
$$


![GBM Architecture Example](../../../assets/machine_learning/02_gradient_boosted_trees/gbm_customer_score_architecture.png)

The objective is to minimize the binary cross-entropy loss over the training set:

$$
\mathcal L = - \sum_{i=1}^N [y_i \log(p_i) + (1-y_i)\log(1-p_i)]
$$



We may want multiple GBMs, each specialized for a specific label such as churn, upgrade, downgrade, and refund request.

![Customer Score GBMs Architecture](../../../assets/machine_learning/02_gradient_boosted_trees/gbms_customer_score.png)

This would result in a vector of customer scores:

$$
\mathbf{s}(x)=
\begin{bmatrix}
s_{\text{churn}}(x)\\
s_{\text{upgrade}}(x)\\
s_{\text{downgrade}}(x)\\
s_{\text{refund request}}(x)
\end{bmatrix}
$$

## 3. Second-order Gradient Boosting - Tree Construction

As binary classification GBMs are the most likely scenario for creating customer scores, the remainder of this chapter will focus on those.

### 3.1 Sequential Construction

The individual cart trees of GBMs are **constructed sequentially, where each subsequent tree attempts to correct the errors made by the existing ensemble**. 

Initially, we have the data set $\mathcal D = \{(\mathbf x_i, y_i)\}_{i=1}^N$. After each tree construction, we obtain a new temporary data set $\mathcal D_{m} = \{(\mathbf x_i, r_{im})\}_{i=1}^N$ that contains the pseudo-residuals that the current model produces as its targets, because this is specifically what the next tree aims to predict. 

Suppose we have already constructed $m-1$ trees. This means we currently have the model
$$
F_{m-1}(\mathbf x_i) = F_0 + \eta \sum_{j=1}^{m-1} h_j(\mathbf x_i)
$$

The goal is to construct $M$ trees at which point we have the final model.

### 3.2 First-Order Derivative - Pseudo-Residuals for binary classification GBMs using BCE

GBMs predict **pseudo-residuals** per data point, based on the current model $F_{m-1}$, the loss function $\mathcal L$ and the true label $y_i$. For a data point $(\mathbf x_i, y_i)$ the pseudo-label is defined to be **the negative gradient of the loss function w.r.t the current model output**.

$$
r_{im}=
-\left.
\frac{\partial L(y_i,F(\mathbf x_i))}
{\partial F(\mathbf x_i)}
\right|_{F=F_{m-1}}
$$

The **negative gradient represents the direction in which the current model's prediction should change to reduce the loss most rapidly, locally**. 

![Negative Gradient Visualization](../../../assets/machine_learning/02_gradient_boosted_trees/negative_gradient.png)

For a single data point $(\mathbf x_i, y_i)$ the BCE loss is

$$
\mathcal L(y_i, p_i) = - y_i \log(p_i) - (1-y_i)\log(1-p_i)
$$

where $p_i$ is itself a function

$$
p_i = \sigma(z_i) = \sigma \left( F_0 + \eta \sum_{j=1}^{m-1} h_j(\mathbf x_i) \right)
$$

Hence, the chain rule gives

$$
\frac{\partial \mathcal L}{\partial z_i} = \frac{\partial \mathcal L}{\partial p_i} \cdot \frac{\partial p_i}{\partial z_i}
$$

Deriving the BCE loss w.r.t to $p_i$ yields

$$
\boxed{
\frac{\partial L}{\partial p_i}
=
\frac{p_i-y_i}{p_i(1-p_i)}
}
$$

The function $p_i$ is simply the sigmoid function $\sigma(z)$ with the known derivative $\sigma'(z) = \sigma(z) (1-\sigma(z))$. Hence, 

$$
\boxed{
\frac{\partial p_i}{\partial z_i}
=p_i(1-p_i)
}
$$

Combining the two gives us 

$$
\frac{\partial L}{\partial z_i}
=
\frac{\partial L}{\partial p_i}
\cdot
\frac{\partial p_i}{\partial z_i}
= 
\frac{p_i-y_i}{p_i(1-p_i)}
\cdot p_i(1-p_i)
$$ 

simplifying to the gradient

$$
\boxed{
g_i = \frac{\partial L}{\partial z_i}=p_i-y_i
}
$$

Now, the pseudo-residual is defined to be the negative gradient and thus

$$
\boxed{r_{i}= - g_i = y_i-p_i = y_i - \sigma(F_{m-1}(\mathbf x_i))}
$$


### 3.3 Second Order Derivative 

While the first-order derivative tells us in which direction to correct the prediction, **the second-order derivative (curvature) tells us how large that correction should be**. 

![GBM 2nd Order Derivative - Low vs High Curvature](../../../assets/machine_learning/02_gradient_boosted_trees/gbm_2nd_order_derivative.png)

The second-order derivative is obtained by differentiating the first-order derivative once more with respect to the logit:
$$
h_i=\frac{\partial^2 L}{\partial z_i^2}
$$

Substituting our first-order derivative:
$$
h_i=\frac{\partial}{\partial z_i}(p_i-y_i)
$$

Since the ground-truth label $y_i$ is constant:
$$
h_i=\frac{\partial p_i}{\partial z_i}
$$

Recall that the derivative of the sigmoid function is:
$$
\frac{\partial\sigma(z)}{\partial z}
=\sigma(z)(1-\sigma(z))
$$

Consequently:
$$
\boxed{
h_i=p_i(1-p_i)
}
$$

Or, using the original ensemble notation:

$$
\boxed{
h_i=
\sigma(F_{m-1}(\mathbf x_i))
\left(1-\sigma(F_{m-1}(\mathbf x_i))\right)
}
$$

### 3.4 How a New Tree Makes Corrections via the Derivatives

We established that the gradient quantifies the direction of change that we want from a logit $z_i = F_m(\mathbf x_i)$ (cumulative tree outputs), and the Hessian quantifies the magnitude of that change. Together they quantify the correction we want to make for to logit.

Suppose with the current $m$ trees we have 

|Customer|Actual Logit $z_i = F_{m}(\mathbf x_i)$|Optimal Logit $z_i^*$|Desired Correction|Gradient $g_i$|Hessian $h_i$|
|---|---|---|---|---|---|
|A|23|27|4|-0.8|0.2|
|B|22|25|3|-0.6|0.2|
|C|18|14|-4|+0.8|0.2|
|D|31|28|-3|+0.6|0.2|


A tree makes a correction to the logit through the value of its assigned leaf node. If we were to assign all the above nodes to the same leaf value, then the corrections would cancel each other out. For example, positive corrections improve the logits for customer A and B, but worsen the logits for customer C and D. 

![GBM 2nd Order Derivative - Low vs High Curvature](../../../assets/machine_learning/02_gradient_boosted_trees/gbm_with_vs_without_splitting.png)

By splitting the data points into two separate regions (and ultimately different leafs), we can make more fine-grained corrections.

Moreover, if we were to introduce an additional customer E with 

|Customer|Actual Logit $z_i = F_{m}(\mathbf x_i)$|Optimal Logit $z_i^*$|Desired Correction|Gradient $g_i$|Hessian $h_i$|
|---|---|---|---|---|---|
|E|50|27|-23|+4.6|0.2|

grouping simply by direction is not enough. A combined correction including customers C, D, and E might overshoot for customers C and D. This is to illustrate that magnitude matters as well. 

Conceptually, **we can think of each subsequent tree as learning a feature-based partition of the input space into regions that require similar corrections to the current ensemble's predictions**.

### 3.5 Second-Order Taylor Approximation for Approximating Corrections

The second-order Taylor approximation estimates the function value $f(x_0 + \Delta x)$ using three known quantities:
- $f(x_0)$: The function value
- $f'(x_0)$: The slope
- $f''(x_0)$: The curvature

The smaller $\Delta x$ is the better the approximation. 

![Taylor Approximation Plot Example](../../../assets/machine_learning/02_gradient_boosted_trees/taylor_approx_example.png)

The approximation is

$$
\boxed{
\begin{aligned}
f(x_0+\Delta x)\approx\;&f(x_0) +f'(x_0)\Delta x +\frac12 f''(x_0)(\Delta x)^2
\end{aligned}
}
$$

In GBMs we use the second-order Taylor approximation to **approximate the optimal correction $w_i^*$** to the current ensemble logit $z_i$. If we corrected the logit $z_i$ of data point $(\mathbf x_i, y_i)$ by $w_i$, the loss would approximately be

$$
\mathcal L(y_i, z_i + w_i) \approx \tilde{\mathcal L}(w_i) = \mathcal L(y_i, z_i) + g_i w_i + \frac{1}{2} h_i w_i^2
$$

Obviously, we want to minimize the loss which, for second-degree polynomials, occurs when the derivative is 0. The derivative of the Taylor approximation is

$$
\frac{\partial\tilde L}{\partial\Delta_i}
=g_i+h_i w_i
$$

Setting to 0 and solving for $w_i$ gives the optimal correction for a single data point:

$$
\boxed{w_i^*=-\frac{g_i}{h_i}}
$$

As previously established, a tree must make the same correction $w_j$ to all data points in a region $R_j$. Hence, we generalize the above approximation to a collection of data points in a given region $R_j$. For a given correction $w_j$, the cumulative Taylor approximation loss is

$$
\tilde{\mathcal L}_j(w_j)=
\sum_{i\in R_j}
\left[
L(y_i,z_i)+g_iw_j+\frac12h_iw_j^2
\right]
$$

For a region $R_j$ we denote the aggregated gradients and Hessians as

$$
G_j = \sum_{i \in R_j} g_{i}, \qquad H_j = \sum_{i \in R_j} h_{i}
$$

Ignoring the constant term $L(y_i,z_i)$, which does not influence the optimal correction we simplify to 

$$
\tilde{\mathcal L}_j(w_j)=
\underbrace{\left(\sum_{i\in R_j}g_i\right)}_{G_j}w_j
+
\frac12
\underbrace{\left(\sum_{i\in R_j}h_i\right)}_{H_j}w_j^2
$$

or

$$
\boxed{
\tilde{\mathcal L}_j(w_j)=G_jw_j+\frac12H_jw_j^2
}
$$

Computing the derivative, setting it to 0 and solving for the correction gives:
$$
w_j^*=-\frac{G_j}{H_j}
$$ 

We introduce an additional L2 leaf regularization parameter. Hence

$$
\boxed{w_j^*=-\frac{G_j}{H_j+\lambda}}
$$

So, the **second-order Taylor approximation allows us to approximate the optimal shared logit correction $w^*_j$ for all data points within a candidate region $R_j$.**

Concretely, this is applied for two purposes in GBMs:
1. **Split evaluation**: Second-order Taylor approximation allows us to estimate the reduction in loss achieved by splitting a parent region into two child regions.
2. **Leaf output computation**: Compute the shared logit correction for all data points in the leaf as
    $$
    w_j^*=-\frac{G_j}{H_j+\lambda}
    $$

### 3.6 Tree Construction via Splitting

To construct the $m$-th tree our temporary data set is

$$
\mathcal D_m = \{ (\mathbf x_i, g_{im}, h_{im}) \}_{i=1}^N
$$

where $g_{im}$ and $h_{im}$ represent the gradients and Hessians of the loss $\mathcal L$ w.r.t to the output of the already constructed $m-1$ trees.  

Initially, we start at the root node, but w.l.o.g we perform the following two operations at each node until we decide a node is a leaf:
1. **Candidate split generation**: For each feature dimension $x_{ik}$ we generate a set of candidate split thresholds. For example
    ```py
    AGE_TRESHOLDS = [10, 30, 40, 70, 90]
    SUPPORT_TICKET_TRESHOLDS = [0, 1, 2, 5, 10]
    ```
    We will not look at how exactly these thresholds are computed per feature.
2. **Greedy split selection**: For a given parent region $R_P$ we evaluate each candidate split $s \in \mathcal S$ using the split gain formula. We greedily select the split with the largest gain:
    $$
    \boxed{s^*=\arg\max_{s\in\mathcal S}\operatorname{Gain}(s)}
    $$

The **split gain formula** measures how much the regularized loss is expected to decrease when splitting a parent region $R_P$ into two child regions $R_L$ and $R_R$. 

We recall that the regularized second-order Taylor approximation for a region $R_j$ is

$$
\tilde{\mathcal L}_j(w_j)
=G_jw_j+\frac12(H_j+\lambda)w_j^2
$$

Substituting in the optimal correction 

$$
w_j^*=-\frac{G_j}{H_j+\lambda}
$$

gives us

$$
\begin{aligned}
\tilde{\mathcal L}_j(w_j^*)
&=-\frac{G_j^2}{H_j+\lambda}
+\frac12\frac{G_j^2}{H_j+\lambda}\\[6pt]
&=-\frac12\frac{G_j^2}{H_j+\lambda}
\end{aligned}
$$

This **estimates the change in regularized loss when applying the optimal correction to region $R_j$**. Thus, its positive counterpart represents the estimated loss reduction:
$$
\boxed{
S(R_j)=\frac12\frac{G_j^2}{H_j+\lambda}
}
$$

The standard XGBoost split gain formula for a split $s$ is then

$$
\boxed{
\text{Gain}(s) = S(R_L) + S(R_R) - S(R_P) - \gamma
}
$$

We forfeit the loss reduction we would have by keeping the parent as a leaf node, but gain the loss reduction from introducing the additional leafs. $\gamma$ is a tree complexity penalty parameter. It penalizes each additional leaf. 

### 3.7 Node Termination

Each split decreases the number of nodes that are in the leaf regions. Introducing a lot of splits would mean that each leaf region includes only very few data points, thereby enabling very targeted corrections $w_j$. However, complex trees quickly overfit on the training data, and thus do not generalize well to unseen data points. Thus, we want to introduce some constraints that prevent the trees from growing overly complex. These are called **node termination criteria**, effectively deciding whether a node should be split further or become a leaf node. 

#### 3.7.1 Insufficient Split Gain

We denote 

$$
s^*=\arg\max_{s\in\mathcal S}\operatorname{Gain}(s)
$$

as the split with the highest gain. If its gain is negative, we terminate at this node. Recall the split gain formula:

$$
\operatorname{Gain}(s)=S(R_L)+S(R_R)-S(R_P)-\gamma
$$

The pure gain $S(R_L)+S(R_R)-S(R_P)$ must exceed the model complexity penalty $\gamma$ for us to consider an additional split worthy. I.e., by subtracting $\gamma$ we essentially say: *"If the gain does not exceed $\gamma$, then the additional model complexity is not worth the split."*

#### 3.7.2 Maximum Tree Depth
GBMs have a hyperparameter `max_depth` that defines the maximum depth any node in the tree is allowed to have. If a node reaches this depth, it automatically becomes a leaf node. 

![GBM Max Depth Illustration](../../../assets/machine_learning/02_gradient_boosted_trees/gbm_max_depth.png)

#### 3.7.3 Minimum Number of Observations per Leaf
A candidate split may be rejected if the resulting child regions contain less than $n_{\text{min}}$ nodes. The intuition being that overly small regions are more likely to capture noise instead of generalizable patterns.

#### 3.7.4 Maximum Number of Leaves

This is another hyperparameter with which we determine the maximum number of leaf nodes, often called `max_leaves` or `num_leaves`. It limits the number regions the input space can be split into. Furthermore, it limits the depth of the tree. If the maximum number of leaves is $k$, the maximum depth is $k-1$.  




### 3.8 Leaf Value Computation

Once we decide a node will not be split further, we must compute the correction it makes to the logit of the data points in its region. We've seen this before. It is simply

$$
\boxed{w_j^*=-\frac{G_j}{H_j+\lambda}}
$$

## 4. Hyperparameters
Note that the exact names of the hyperparameters may differ by model-provider. 


### 4.1 Boosting Hyperparameters

#### 4.1.1 The Learning Rate (`Eta`)

We recall the general GBM architecture

$$
F_M(\mathbf x)=F_0+\eta\sum_{m=1}^M h_m(\mathbf x)
$$

which is equivalent to

$$
F_0 + \eta h_1(\mathbf x) + \dots + \eta h_M(\mathbf x)
$$

The learning rate $\eta$ controls how much each tree contributes to the ensemble's prediction. 
- A **small learning rate**:
    - means that the corrections of each tree are smaller. This prevents a few trees from making up a large fraction of the corrections.
    - requires more trees in total.
    - converges slower.
    - often generalizes better.
- A **large learning rate**:
    - allows larger corrections from each tree. 
    - requires less trees in total.
    - converges quicker.
    - increases the risk of overfitting.

Typical values for $\eta$ lie in the range $[0.01 , 0.3]$. 


#### 4.1.2 Number of Trees (`n_estimators`)

The number of trees $M$ determines how many successive boosting iterations are performed. Each tree allows the ensemble to make corrections on the remaining errors. However, as more trees are introduces, the model may increasingly fit noise in the training set, rather than generalizable patterns. 

![GBM Training vs. Validation Loss](../../../assets/machine_learning/02_gradient_boosted_trees/gbm_training_and_validation_loss.png)

The optimal number of trees $M$ heavily depends on the learning rate. Decreasing the learning rate means we need more trees, as the contribution of each tree is limited, and vice-versa.

Typical values for the number of trees lie in the range $[100, 2000]$.

#### 4.1.3 Early Stopping (`early_stopping_rounds`)

Rather than fixing the number of trees $M$ exactly, we can specify an upper limit and continuously evaluate the ensemble on a validation set. If the $k$ subsequent boosting iterations do not increase the validation metric, we stop training. The best-performing iteration is recorded and used for inference. **Early stopping addresses ensemble-level overfitting**.

### 4.2 Tree Structure Hyperparameters

We already looked at these in the Section 3.7 (Node Termination). We briefly recap.

#### 4.2.1 Max Depth (`max_depth`)

A binary tree with max depth $d$ can have at most $2^d$ leaves. 

![GBM Max Depth Visualization](../../../assets/machine_learning/02_gradient_boosted_trees/gbm_max_depth_2.png)

This hyperparameter reduces structural complexity and overfitting. Typical values lie in the range $[3,10]$.

#### 4.2.2 Maximum Number of Leaves (`max_leaves`)

Limits the total number of distinct regions an individual tree can represent. Unlike maximum depth, it allows the tree to grow asymmetrically while controlling its overall complexity. It addresses overfitting. 

#### 4.2.3 Minimum Observations per Leaf (`min_data_in_leaf`)

This hyperparameter requires every leaf region to contain at least $n_{\text{min}}$ observations. I.e., the constraint is

$$
|R_j| \ge n_{\text{min}}
$$

It prevents the model from learning statistically unreliable patterns. A small group of observations may not represent the true population accurately and thus not generalize well. 


### 4.3 Regularization Hyperparameters

#### 4.3.1 Tree Complexity Penalty (`gamma`)

The parameter $\gamma$ penalizes each additional leaf introduction. We recall, the gain of a split is defined as

$$
\text{Gain}(s) = S(R_L) + S(R_R) - S(R_P) - \gamma
$$

If the complexity penalty $\gamma$ is larger than the pure split gain $S(R_L) + S(R_R) - S(R_P)$, we don't make the split. $\gamma$ avoids unnecessary splits that provide marginal improvements. A larger $\gamma$ requires a greater reduction in approximated loss before a split is considered beneficial.

#### 4.3.2 L2 Leaf Regularization (`reg_lambda`)

We recall that the optimal correction of a leaf is given by 
$$
\boxed{w_j^*=-\frac{G_j}{H_j+\lambda}}
$$

Increasing $\lambda$ reduces the magnitude of the optimal leaf correction. This means that $\lambda$ addresses excessive leaf corrections. 

#### 4.3.3 L1 Leaf Regularization (`reg_alpha`)

The L1 regularization parameter $\alpha$ penalizes the absolute magnitude of leaf corrections. **If a leaf correction is too small it can be forced to become exactly zero**. This works by introducing $\alpha$ into the Taylor approximated loss as follows:

$$
\tilde{\mathcal L}_j(w_j)=
G_jw_j+\frac12(H_j+\lambda)w_j^2+
\alpha|w_j|
$$

The optimal leaf correction is then

The optimal leaf correction is:
$$
\boxed{
w_j^*=
-\frac{
\operatorname{sign}(G_j)
\max(|G_j|-\alpha,0)
}{H_j+\lambda}
}
$$


This means:
$$
|G_j| - \alpha \le 0 \implies w_j^* = 0
$$

This hyperparameter addresses weak or noisy correction signals. 

#### 4.3.4 Maximum Correction (`max_delta_step`)

We can introduce a hard cap on any correction by introducing the constraint

$$
|w_j| \le \delta_{\max}
$$

This can be extremely useful for imbalanced binary classification problems, as we will see later. It addresses extreme logit corrections. 

### 4.4 Sampling Hyperparameters

Without sampling, each subsequent tree is constructed using the entire training data set and all available dimensions. Introducing stochasticity into the process reduces overfitting and computational costs.

#### 4.4.1 Observation Sampling (`subsample`)

This hyperparameter determines the **fraction of the training set is used to construct a tree**. With `subsample = 0.8` 80'000 out of 100'000 customer feature vectors are sampled to construct each tree. 

![GBM Observation Sampling](../../../assets/machine_learning/02_gradient_boosted_trees/gbm_observation_sampling.png)

Different subsets expose the trees to slightly different training distributions, reducing their tendency to fit the same noise repeatedly. Typical values lie in $[0.6, 1.0]$.

#### 4.4.2 Feature Subsampling (`colsample_bytree`)

This hyperparameter determines the **fraction of feature dimensions that are available to construct a tree**. It prevents the ensemble from relying too heavily on a small set of dominant features and encourages the discovery of alternative predictive signals. 

### 4.5 Objective and Observation Weighting

#### 4.5.1 Objective Function `objective`
We can define the loss function that the GBM optimizes over a parameter. This allows us to supply the loss function that best fits the use case. For the customer score scenario, a natural choice is `binary:logistic` which corresponds to binary classification using BCE. 

#### 4.5.2 Positive Class Weighting (`scale_pos_weight`)

We may encounter highly imbalanced datasets. For example, in the customer data set with churn labels, only 10% might have a positive label. The `scale_pos_weight` parameter increases the contribution of positive observations to the training loss by introducing

$$
a_i = 
\begin{cases}
c \quad y_i = 1 \\
1 \quad y_i = 0
\end{cases}
$$

The weighted BCE loss is then

$$
\mathcal L=-\sum_{i=1}^{N}a_i
[y_i\log(p_i)+(1-y_i)\log(1-p_i)]
$$

Consequently, the gradients and Hessians become:
$$
\boxed{
\begin{aligned}
g_i&=a_i(p_i-y_i)\\
h_i&=a_ip_i(1-p_i)
\end{aligned}
}
$$

Positive observations now have greater influence on both split selection and leaf corrections. A common starting heuristic for the scaling parameter is 

$$
c = \frac{N_{\text{negative}}}{N_\text{positive}}.
$$