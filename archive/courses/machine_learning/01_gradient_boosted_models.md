---
course: machine_learning
chapter: 1
title: Gradient Boosted Models
tags: [tree-models, classification, ml-fundamentals]
prerequisites: []
status: reviewed
last_revised: 2026-11-10
---

# Gradient Boosted Models

## Learning Objectives

- Explain why gradient boosting fits an additive ensemble of shallow trees to the gradient of the loss, and how shrinkage controls the bias/variance trade.
- Trace the growth of a CART regression tree and three rounds of boosting by hand on a small dataset.
- Derive the optimal leaf weight and the split-gain formula of second-order boosting from the Taylor-expanded objective, and predict what $\lambda$, $\gamma$, and `min_child_weight` do to them.
- Describe the exact input contract and the output forms (margin, probability, leaf index, contribution) of a boosted model.
- Compare XGBoost, LightGBM, CatBoost, scikit-learn, and YDF by the training mechanics each one changes.
- Map the most common hyperparameters to the mechanisms they control and predict how they interact.
- Read a serialized model file (XGBoost JSON, LightGBM text) and recover the tree structure and a prediction from it.
- Judge when a GBM is the right tool, when it is not, and what its production risks are.

## Table of Contents

- [1. The Problem Boosting Solves](#1-the-problem-boosting-solves)
  - [1.1 A Tabular Scoring Problem](#11-a-tabular-scoring-problem)
  - [1.2 The Core Idea: Fit What the Ensemble Still Gets Wrong](#12-the-core-idea-fit-what-the-ensemble-still-gets-wrong)
  - [1.3 Positioning: Boosting vs. Bagging vs. Single Trees vs. Linear vs. Neural](#13-positioning-boosting-vs-bagging-vs-single-trees-vs-linear-vs-neural)
- [2. Decision Trees from Scratch (CART)](#2-decision-trees-from-scratch-cart)
  - [2.1 Anatomy: A Tree Is a Piecewise-Constant Function](#21-anatomy-a-tree-is-a-piecewise-constant-function)
  - [2.2 Growing a Regression Tree: Greedy Split Search Traced by Hand](#22-growing-a-regression-tree-greedy-split-search-traced-by-hand)
  - [2.3 Categorical Features, Missing Values, and Default Directions](#23-categorical-features-missing-values-and-default-directions)
  - [2.4 Why a Lone Tree Overfits and Why a Shallow Tree Is the Right Weak Learner](#24-why-a-lone-tree-overfits-and-why-a-shallow-tree-is-the-right-weak-learner)
- [3. Inputs and Outputs](#3-inputs-and-outputs)
  - [3.1 Inputs: The Feature Matrix and Its Wrappers](#31-inputs-the-feature-matrix-and-its-wrappers)
  - [3.2 Outputs: Margin, Probability, Leaf Index, Contribution](#32-outputs-margin-probability-leaf-index-contribution)
  - [3.3 Objectives: What the Model Is Asked to Fit](#33-objectives-what-the-model-is-asked-to-fit)
- [4. Anatomy of a Boosted Ensemble](#4-anatomy-of-a-boosted-ensemble)
  - [4.1 The Additive Model and One Prediction Walked Through Three Trees](#41-the-additive-model-and-one-prediction-walked-through-three-trees)
  - [4.2 In-Memory Layout: Node Arrays and Oblivious Tables](#42-in-memory-layout-node-arrays-and-oblivious-tables)
  - [4.3 Inference Mechanics and Cost](#43-inference-mechanics-and-cost)
- [5. How Boosting Learns](#5-how-boosting-learns)
  - [5.1 Functional Gradient Descent: Friedman's Algorithm Traced by Hand](#51-functional-gradient-descent-friedmans-algorithm-traced-by-hand)
  - [5.2 Second-Order Boosting: Leaf Weights and Split Gain from the Taylor Expansion](#52-second-order-boosting-leaf-weights-and-split-gain-from-the-taylor-expansion)
  - [5.3 Split Finding: Exact Scans, Histograms, and Quantile Sketches](#53-split-finding-exact-scans-histograms-and-quantile-sketches)
  - [5.4 Regularization During Training](#54-regularization-during-training)
  - [5.5 The End-to-End Training Loop, Complexity, and Parallelism](#55-the-end-to-end-training-loop-complexity-and-parallelism)
- [6. Hyperparameters](#6-hyperparameters)
  - [6.1 The Map: Capacity, Learning, Regularization, Sampling, Categoricals](#61-the-map-capacity-learning-regularization-sampling-categoricals)
  - [6.2 Interactions](#62-interactions)
  - [6.3 Tuning in Practice](#63-tuning-in-practice)
- [7. Variants and Implementations](#7-variants-and-implementations)
  - [7.1 Lineage: AdaBoost, Friedman's GBM, and Random Forests as the Contrast](#71-lineage-adaboost-friedmans-gbm-and-random-forests-as-the-contrast)
  - [7.2 XGBoost](#72-xgboost)
  - [7.3 LightGBM](#73-lightgbm)
  - [7.4 CatBoost](#74-catboost)
  - [7.5 scikit-learn HistGradientBoosting and YDF](#75-scikit-learn-histgradientboosting-and-ydf)
  - [7.6 Other Variants: DART, Linear Leaves, Multi-Output, Ranking, Quantiles](#76-other-variants-dart-linear-leaves-multi-output-ranking-quantiles)
- [8. Persistence: What Gets Written to Disk](#8-persistence-what-gets-written-to-disk)
  - [8.1 What a Model File Must Contain, and What It Must Not](#81-what-a-model-file-must-contain-and-what-it-must-not)
  - [8.2 XGBoost JSON and UBJSON](#82-xgboost-json-and-ubjson)
  - [8.3 LightGBM Text Model](#83-lightgbm-text-model)
  - [8.4 CatBoost, scikit-learn, and YDF Files](#84-catboost-scikit-learn-and-ydf-files)
  - [8.5 Portable and Serving Formats: ONNX, PMML, Compiled Trees](#85-portable-and-serving-formats-onnx-pmml-compiled-trees)
- [9. Interpretability](#9-interpretability)
  - [9.1 Feature Importance and Its Biases](#91-feature-importance-and-its-biases)
  - [9.2 SHAP and TreeSHAP Worked by Hand](#92-shap-and-treeshap-worked-by-hand)
  - [9.3 Monotonic and Interaction Constraints](#93-monotonic-and-interaction-constraints)
- [10. Where GBMs Win and Lose](#10-where-gbms-win-and-lose)
  - [10.1 Strengths and the Benchmark Evidence](#101-strengths-and-the-benchmark-evidence)
  - [10.2 Weaknesses](#102-weaknesses)
  - [10.3 Production Considerations](#103-production-considerations)

All code in this chapter was run with XGBoost 3.4.1, LightGBM 4.7.0, CatBoost 1.2.10, scikit-learn 1.9.1, YDF 0.17.0, onnxmltools 1.16.0, and onnxruntime 1.31.1 on CPython 3.12. Every number in a trace or table comes from those runs. Blocks whose first line is a `# file:` comment are complete scripts; the other blocks are fragments and are labelled as such.

---

## 1. The Problem Boosting Solves

### 1.1 A Tabular Scoring Problem

Take the kind of table a merchant-risk team scores every day: one row per merchant account, a few hundred columns such as account age in days, median listing price divided by the market median for the same product, number of listings uploaded in the last seven days, whether identity verification succeeded, chargeback rate over 90 days, and so on. The target is either a number (next-quarter chargeback rate) or a binary label (was this account confirmed fraudulent). Three things about such a table matter for model choice:

1. **The columns are heterogeneous.** Counts, ratios, ages, booleans, heavy-tailed money amounts. They live on different scales and have different meanings. There is no natural notion of "distance" between two rows.
2. **Missing values are informative, not noise.** A 3-day-old account has no 90-day chargeback rate. The absence itself is a signal.
3. **The signal lives in thresholds and their interactions.** "Price ratio below 0.5 *and* account younger than 30 days *and* more than five luxury brands in the catalog" is a sharp, axis-aligned region of feature space. A linear model cannot express the *and* without hand-built interaction features. A neural network can, but needs scaling, imputation, and far more rows than labeled abuse data usually offers.

A **decision tree** carves feature space into axis-aligned boxes and assigns a constant to each box, which is exactly the shape of that signal. A single tree, however, is either too simple (a few boxes, high bias) or too unstable (hundreds of boxes fit to noise, high variance). **Gradient boosting** resolves this by adding many small trees, each one correcting what the previous ones got wrong. The result is the default winner on this kind of data, and the rest of the chapter explains why, how, and where it stops being the winner.

### 1.2 The Core Idea: Fit What the Ensemble Still Gets Wrong

Start with the simplest possible model: predict the mean of the target for everyone. Compute each row's **residual**, the difference between its true target and the current prediction. Fit a small tree to the residuals. Add a fraction of that tree's output to the prediction. Recompute residuals. Repeat.

```mermaid
flowchart LR
    A["F0(x) = constant"] --> B["residuals r_i = y_i - F(x_i)"]
    B --> C["fit small tree h(x) to r"]
    C --> D["F(x) := F(x) + eta * h(x)"]
    D --> B
```

Each tree sees only the *remaining* error, so the ensemble concentrates its capacity on the rows that are still mispredicted. The fraction $\eta$ (the **learning rate** or **shrinkage**) deliberately under-corrects: taking many small steps instead of a few large ones leaves room for later trees to fix the mistakes of earlier ones, and empirically generalizes much better than taking the full step.

Three facts turn this intuition into the general algorithm:

- For squared loss $\tfrac12 (y - F)^2$, the residual $y - F$ is exactly the **negative gradient** of the loss with respect to the prediction $F$. So "fit the residual" is really "take a gradient step in function space". Replacing squared loss with log-loss, Poisson deviance, or a ranking loss just changes what the "residual" is.
- The model is **additive**: $F_M(x) = F_0 + \eta \sum_{m=1}^{M} h_m(x)$. Nothing already added is ever revisited; training is a greedy forward pass.
- The base learner $h_m$ is a **shallow tree** with a handful of leaves. Each tree is a weak learner on its own, but it can express threshold interactions, handles mixed scales and missing values natively, and is cheap to fit.

The rest of the chapter makes every one of these precise: how a tree is grown, how the gradient step becomes leaf values and splits, and what the libraries change.

### 1.3 Positioning: Boosting vs. Bagging vs. Single Trees vs. Linear vs. Neural

| Model | Function class | Main error source | Needs scaling / imputation | Where it wins |
|---|---|---|---|---|
| Linear / logistic regression | hyperplane in feature space | bias (cannot express thresholds or interactions) | yes (scaling matters for regularization, missing must be imputed) | tiny data, strict interpretability, as a baseline |
| Single deep tree | axis-aligned boxes, one constant per box | variance (unstable to small data changes) | no | explanation of a single decision path |
| Random forest (bagging) | average of many deep trees, each on a bootstrap sample and random feature subsets | variance is averaged away; bias of deep trees stays low | no | strong default with almost no tuning, noisy labels |
| Gradient boosting | sum of many shallow trees, each fit to the current loss gradient | bias is removed stage by stage; variance controlled by shrinkage, depth, subsampling | no | tabular data with $10^4$ to $10^8$ rows; best accuracy per unit of tuning |
| Neural network (MLP) | smooth composition of affine maps and nonlinearities | optimization and overfitting on small data | yes | raw text, images, audio; very large data; multi-modal inputs |

**Random forests and boosted trees are the same model class** (a sum of trees) trained in opposite ways. A forest fits every tree independently on resampled data and averages them, so it reduces variance of a low-bias, high-variance base learner. Boosting fits trees sequentially on the residual of the sum so far, so it reduces bias of a high-bias, low-variance base learner. The practical consequences: a forest cannot overfit by adding trees (more trees only stabilize the average) but cannot get below the bias of its deep trees; boosting can overfit by adding trees and needs early stopping, but can reach lower error on the same data because each tree is aimed at what is still wrong.

Deep learning on tabular data is an active research area, and the honest summary of the benchmark literature is: on typical medium-sized tabular datasets, well-tuned boosted trees still win or tie, with the gap narrowing as datasets become large, regular, and low-noise.

---

## 2. Decision Trees from Scratch (CART)

### 2.1 Anatomy: A Tree Is a Piecewise-Constant Function

A **CART tree** (Classification And Regression Tree, after Breiman, Friedman, Olshen, and Stone, 1984) is a binary tree where every **internal node** holds a test on one feature (`ratio < 0.475`) and every **leaf** holds a constant output value. To predict for a row, start at the root, apply the test, go left if true and right if false, and repeat until a leaf; the leaf's constant is the prediction.

Geometrically, a depth-2 tree over two features partitions the plane into four axis-aligned rectangles:

```text
                 ratio
                   ^
                   |
             0.975 +---------------+-------------------------------
                   |   leaf RR     |
                   |   value 1.0   |          (ratio >= 0.975)
                   |               |
                   +---------------+-------------------------------
                   |   leaf RL                                      
             0.475 |   value 2.33            (0.475 <= ratio < 0.975)
                   +-------+---------------------------------------
                   |  LL   |          leaf LR
                   | 9.0   |          value 6.5     (ratio < 0.475, age >= 6.5)
                   +-------+---------------------------------------> age
                          6.5
```

The function the tree computes is **piecewise constant**: flat inside each rectangle, with jumps at the boundaries. Two consequences follow immediately. A tree never extrapolates: for an input outside every training range it returns the value of whichever leaf the input falls into, which is the value of the boundary region. And a tree is invariant to any monotone transformation of a feature (log, rank, standardization), because only the *ordering* of values matters for the `<` tests. That is why trees do not need feature scaling.

The **parameters** of a tree are its structure (which feature and threshold at each internal node, and the shape of the tree) plus the leaf values. Learning the structure is a combinatorial problem; CART solves it greedily, one split at a time.

### 2.2 Growing a Regression Tree: Greedy Split Search Traced by Hand

Use this 8-row dataset throughout the chapter. `age` is account age in days, `ratio` is the merchant's median listing price divided by the market median, `y` is the chargeback rate in percent (a regression target), and `fraud` is a binary label used later.

```text
row  age   ratio    y    fraud
  1    3   0.30   9.0     1
  2   10   0.45   7.0     1
  3   25   0.95   2.0     0
  4   40   0.35   6.0     1
  5  120   1.00   1.0     0
  6  200   0.50   3.0     0
  7  365   1.05   1.0     0
  8  700   0.90   2.0     0
```

**The criterion.** For a regression tree the quality of a node is its **sum of squared errors** around the node mean, $\mathrm{SSE}(S) = \sum_{i \in S} (y_i - \bar y_S)^2$. The constant that minimizes SSE in a leaf is the mean, which is why leaves hold means. A candidate split of node $S$ into $L$ and $R$ has **gain** $\mathrm{SSE}(S) - \mathrm{SSE}(L) - \mathrm{SSE}(R)$. The greedy algorithm evaluates every candidate (every feature, every threshold halfway between consecutive distinct sorted values) and keeps the one with the largest gain.

**Root.** All 8 rows, mean $\bar y = 3.875$, $\mathrm{SSE} = 64.875$. There are 7 candidate thresholds per feature (8 distinct values each), 14 candidates in total:

```text
feature   thr    nL  nR    SSE_L    SSE_R     gain
age     6.500     1   7   0.0000  34.8571  30.0179
age    17.500     2   6   2.0000  17.5000  45.3750
age    32.500     3   5  26.0000  17.2000  21.6750
age    80.000     4   4  26.0000   2.7500  36.1250
age   160.000     5   3  46.0000   2.0000  16.8750
age   282.500     6   2  49.3333   0.5000  15.0417
age   532.500     7   1  60.8571   0.0000   4.0179
ratio   0.325     1   7   0.0000  34.8571  30.0179
ratio   0.400     2   6   4.5000  25.3333  35.0417
ratio   0.475     3   5   4.6667   2.8000  57.4083   <-- best
ratio   0.700     4   4  18.7500   1.0000  45.1250
ratio   0.925     5   3  33.2000   0.6667  31.0083
ratio   0.975     6   2  42.8333   0.0000  22.0417
ratio   1.025     7   1  55.4286   0.0000   9.4464
```

Check one line by hand. `ratio < 0.475` sends rows 1, 2, 4 left ($y = 9, 7, 6$, mean $7.333$, SSE $= (1.667)^2 + (0.333)^2 + (1.333)^2 = 2.778 + 0.111 + 1.778 = 4.667$) and rows 3, 5, 6, 7, 8 right ($y = 2, 1, 3, 1, 2$, mean $1.8$, SSE $= 0.04 + 0.64 + 1.44 + 0.64 + 0.04 = 2.8$). Gain $= 64.875 - 4.667 - 2.8 = 57.408$.

**Left child** (rows 1, 2, 4; mean 7.333; SSE 4.667). Only 4 candidates remain because only 3 distinct values of each feature are present:

```text
feature   thr    nL  nR   SSE_L   SSE_R    gain
age     6.500     1   2  0.0000  0.5000  4.1667   <-- best (tie with ratio < 0.325, first wins)
age    25.000     2   1  2.0000  0.0000  2.6667
ratio   0.325     1   2  0.0000  0.5000  4.1667
ratio   0.400     2   1  4.5000  0.0000  0.1667
```

**Right child** (rows 3, 5, 6, 7, 8; mean 1.8; SSE 2.8):

```text
feature   thr    nL  nR   SSE_L   SSE_R    gain
age    72.500     1   4  0.0000  2.7500  0.0500
age   160.000     2   3  0.5000  2.0000  0.3000
age   282.500     3   2  2.0000  0.5000  0.3000
age   532.500     4   1  2.7500  0.0000  0.0500
ratio   0.700     1   4  0.0000  1.0000  1.8000
ratio   0.925     2   3  0.5000  0.6667  1.6333
ratio   0.975     3   2  0.6667  0.0000  2.1333   <-- best
ratio   1.025     4   1  2.0000  0.0000  0.8000
```

With `max_depth = 2` growth stops here. The four leaves hold the means of their rows: LL (row 1) $= 9.0$, LR (rows 2, 4) $= 6.5$, RL (rows 3, 6, 8) $= 2.333$, RR (rows 5, 7) $= 1.0$. This is the partition drawn in 2.1. scikit-learn's `DecisionTreeRegressor(max_depth=2)` grows the identical tree:

```python
# file: cart_trace.py
import numpy as np
from sklearn.tree import DecisionTreeRegressor, export_text

age   = np.array([3, 10, 25, 40, 120, 200, 365, 700], dtype=float)
ratio = np.array([0.30, 0.45, 0.95, 0.35, 1.00, 0.50, 1.05, 0.90])
y     = np.array([9.0, 7.0, 2.0, 6.0, 1.0, 3.0, 1.0, 2.0])
X = np.column_stack([age, ratio])

tree = DecisionTreeRegressor(max_depth=2, random_state=0).fit(X, y)
print(export_text(tree, feature_names=["age", "ratio"], decimals=4))
```

```text
|--- ratio <= 0.4750
|   |--- age <= 6.5000
|   |   |--- value: [9.0000]
|   |--- age >  6.5000
|   |   |--- value: [6.5000]
|--- ratio >  0.4750
|   |--- ratio <= 0.9750
|   |   |--- value: [2.3333]
|   |--- ratio >  0.9750
|   |   |--- value: [1.0000]
```

One detail of the left child deserves a note: `age < 6.5` and `ratio < 0.325` tie at gain $4.1667$, because both isolate row 1. The hand trace took the first candidate in scan order; scikit-learn visits features in a seeded random order and picks the same split with `random_state=0` but `ratio <= 0.325` with some other seeds. The partition of the training rows is identical either way, which is the general situation with ties: they change the tree's description, not its fit, until an unseen row falls between the two thresholds.

Note the convention difference: scikit-learn and LightGBM test `feature <= threshold` for the left branch, XGBoost tests `feature < threshold`, and YDF writes conditions as `feature >= threshold` with the true branch called "pos". Since thresholds sit halfway between observed values, the three conventions produce the same partition on training data but can differ on an unseen value that lands exactly on a threshold.

**Classification trees** use the same greedy procedure with a different impurity, typically Gini $1 - \sum_k p_k^2$ or entropy $-\sum_k p_k \log p_k$ of the class proportions in a node. Boosting does not need them: every boosted tree is a *regression* tree fit to gradient statistics, regardless of the task.

### 2.3 Categorical Features, Missing Values, and Default Directions

**Categorical features.** A split on a categorical feature with $k$ distinct values is a partition of the values into two subsets, and there are $2^{k-1} - 1$ of them. Two routes avoid enumerating them. One-hot encoding turns the feature into $k$ binary columns, so each split tests a single category; this needs depth to express "category in {A, B, C}" and makes trees unbalanced for high cardinality. The other route uses a result by Fisher (1958): for a regression criterion, the optimal binary partition is found among the $k - 1$ splits of the categories *sorted by their mean target* (in boosting, sorted by gradient sum divided by hessian sum). That costs $O(k \log k)$ instead of $O(2^k)$. LightGBM, XGBoost (partition-based splits), scikit-learn's histogram estimators, and YDF implement this; CatBoost takes a different route (section 7.4).

**Missing values.** Pre-2016 tree code imputed. Modern boosting libraries treat missing as a first-class value: at every split, the training algorithm tries sending the rows with missing values left, then right, and keeps whichever gives more gain. The chosen side is the node's **default direction** and is stored in the model. At prediction time a missing value follows that direction. This is what XGBoost's paper calls **sparsity-aware split finding**, and it has two consequences worth remembering: a feature can carry signal purely through its missingness pattern (a tree can split "missing vs. present"), and a feature that was never missing at training time still routes missing values somewhere, along a path that was never validated: XGBoost records a default direction anyway (its `hist` method sent never-missing features right and `exact` sent them left in the runs for this chapter), scikit-learn sends them to the child with more training samples, and LightGBM, which records that no missing values were seen, converts NaN to $0$ and applies the ordinary `<=` test. New missingness at serving time therefore does not crash; it silently changes predictions.

### 2.4 Why a Lone Tree Overfits and Why a Shallow Tree Is the Right Weak Learner

Grow the 8-row tree without a depth limit and every row ends in its own leaf with SSE zero. The tree has memorized the table. Its predictions for new merchants are the targets of whichever training rows happened to share a box, and tiny changes in the data (one row moved) change the first split and therefore the whole tree. That is high variance. Classic remedies are cost-complexity pruning (grow fully, then cut back subtrees whose gain does not justify their leaves) and minimum leaf sizes.

Boosting uses a different remedy: **do not let any single tree be good**. A depth-1 tree (a **stump**) can only express a single threshold on a single feature; a depth-$d$ tree can express interactions of at most $d$ features. Friedman observed that boosting works best with trees of depth 2 to 8: deep enough to capture the interaction order actually present in the data, shallow enough that each tree contributes a small, low-variance correction. The *ensemble* reaches low bias through the sum, not through any one tree. The depth of the trees is therefore a hyperparameter about the **interaction order** of the data, not about model capacity in general. Capacity comes from the number of trees.

---

## 3. Inputs and Outputs

### 3.1 Inputs: The Feature Matrix and Its Wrappers

The input to a boosted tree model is a matrix $X \in \mathbb{R}^{n \times d}$: $n$ rows (one per unit of prediction, a merchant, a listing, a transaction) and $d$ features. The contract is simpler than for neural networks and is worth stating precisely:

- **No scaling or normalization.** Splits are order-based; `log(price)` and `price` give identical trees.
- **Missing values are allowed and meaningful.** NaN in a float column is routed by the learned default direction. In XGBoost, a configurable `missing` sentinel (default NaN) marks them; LightGBM also treats zeros in sparse input as missing when `zero_as_missing` is set.
- **Dense or sparse.** All libraries accept a NumPy array or a pandas DataFrame; XGBoost and LightGBM also take SciPy CSR/CSC matrices and exploit sparsity during histogram construction (LightGBM needs $O(\text{nonzeros})$ per feature to build a histogram, not $O(n)$).
- **Categorical features need a declaration.** Trees see numbers. A column of category codes is treated as ordinal unless the library is told it is categorical: a pandas `category` dtype with `enable_categorical=True` in XGBoost, `categorical_feature=` in LightGBM, `cat_features=` in CatBoost, `categorical_features=` in scikit-learn, and automatic detection of string columns in YDF. Once declared, the split becomes "value in subset" instead of "value < threshold". A category never seen in training is handled differently by each library: scikit-learn treats it as missing, LightGBM routes it like a missing value, XGBoost's DataFrame re-coder raises an error for an unknown string category (with raw integer codes, a code outside a split's set simply takes the "not in set" branch), CatBoost gives it the prior of its target statistic, and YDF maps it to an out-of-vocabulary item.
- **Feature names and types travel with the model.** XGBoost stores `feature_names` and `feature_types` in the model file and (since 3.1) the category encodings themselves, so that a DataFrame with the same column names can be scored without re-encoding. Column *order* must match the training order if names are absent.
- **Per-row weights and offsets.** Every library accepts per-row weights (`sample_weight`, `weights` in YDF), which scale the gradient and hessian of that row. XGBoost (`base_margin`), LightGBM (`init_score`), and CatBoost (`baseline`) also accept a per-row starting prediction, used to boost on top of another model or to encode an exposure offset in a Poisson model; scikit-learn's histogram estimators and YDF have no per-row offset.

Each library wraps $X$ in its own container before training, and the container is where the expensive preprocessing happens:

| Library | Container | What is precomputed inside |
|---|---|---|
| XGBoost | `DMatrix` (and `QuantileDMatrix` for `hist`) | CSR storage, feature types, quantile sketch and binned values for `hist` |
| LightGBM | `Dataset` | per-feature bin boundaries (`max_bin`, default 255), binned uint8/uint16 values, exclusive feature bundles |
| CatBoost | `Pool` | quantization borders per float feature, hashed categorical values, text/embedding features |
| scikit-learn | plain array (binned internally by `_BinMapper`) | 255 bins per feature from quantiles of a subsample |
| YDF | pandas DataFrame or dict | a `DataSpec` protobuf of column types, vocabularies, and statistics |

The binning is the key step: a float column becomes an integer bin index between 0 and 255, and all training happens on those integers. It is done once, before the first tree.

### 3.2 Outputs: Margin, Probability, Leaf Index, Contribution

A boosted model produces one number per row and per output: the **raw margin** $F(x) = b + \sum_m f_m(x)$, where $b$ is the intercept (`base_score` in XGBoost, `init_score`/`boost_from_average` in LightGBM, `scale_and_bias` in CatBoost, `initial_predictions` in YDF) and $f_m$ are the trees with the learning rate already applied to their leaf values. Everything else is a transformation of that margin by the objective's **inverse link**:

| Objective | Link | Prediction from margin $F$ |
|---|---|---|
| squared error | identity | $F$ |
| binary log-loss | logit | $p = \sigma(F) = 1 / (1 + e^{-F})$ |
| multiclass softmax | multinomial logit | $p_k = e^{F_k} / \sum_j e^{F_j}$, with one margin per class |
| Poisson, gamma, Tweedie | log | $\mu = e^{F}$ |
| ranking (pairwise, LambdaMART) | none | $F$ is a score; only its order within a query matters |

The prediction APIs expose four views of the same ensemble. From XGBoost on a 20-tree binary model:

```python
# file: output_kinds.py
import numpy as np, xgboost as xgb
from sklearn.datasets import make_classification

X, y = make_classification(n_samples=2000, n_features=8, random_state=1)
bst = xgb.train({"objective": "binary:logistic", "max_depth": 3, "eta": 0.3,
                 "seed": 0, "tree_method": "hist", "base_score": 0.5},
                xgb.DMatrix(X, y), num_boost_round=20)
d1 = xgb.DMatrix(X[:1])
np.set_printoptions(precision=5, suppress=True)
print("margin       :", bst.predict(d1, output_margin=True))
print("probability  :", bst.predict(d1))
print("pred_leaf    :", bst.predict(d1, pred_leaf=True)[0][:5], "...")
print("pred_contribs:", bst.predict(d1, pred_contribs=True)[0])
print("first 5 trees:", bst.predict(d1, output_margin=True, iteration_range=(0, 5)))
```

```text
margin       : [5.68825]
probability  : [0.99663]
pred_leaf    : [14. 14. 14. 14. 10.] ...
pred_contribs: [0.10044 0.9787  0.47755 3.57316 0.00188 0.01794 0.41273 0.10606 0.01979]
first 5 trees: [2.0741]
```

- **Margin** (`output_margin=True`, `raw_score=True` in LightGBM, `RawFormulaVal` in CatBoost): the untransformed sum. This is what you store if a downstream calibrator or a second model consumes the output, and what you add to when stacking.
- **Transformed prediction**: $\sigma(5.68825) = 0.99663$. For `multi:softprob` the output is one probability per class.
- **Leaf index** (`pred_leaf=True`): which leaf each tree routed the row to. Twenty trees give twenty integers. This is a learned categorical embedding of the row, used for tree-embedding features in downstream linear models and for diagnosing which training rows a prediction "resembles".
- **Contributions** (`pred_contribs=True`, `pred_contrib=True` in LightGBM): one number per feature plus a bias term, summing exactly to the margin ($\sum = 5.688$). These are SHAP values (section 9.2).
- **Prefix of the ensemble** (`iteration_range`): the margin after the first 5 trees is 2.074; the remaining 15 add 3.614. This is how early stopping's `best_iteration` is honoured at prediction time.

**Multiclass is $K$ trees per round.** With `num_class = 3` and 4 boosting rounds, the model holds 12 trees: in each round one tree per class is fit to that class's gradient, and the three margins are passed through softmax together.

```python
# file: multiclass_trees.py
import numpy as np, xgboost as xgb
from sklearn.datasets import make_classification

Xm, ym = make_classification(n_samples=600, n_features=6, n_classes=3, n_informative=4, random_state=2)
bm = xgb.train({"objective": "multi:softprob", "num_class": 3, "max_depth": 2, "eta": 0.3},
               xgb.DMatrix(Xm, ym), num_boost_round=4)
print("trees:", len(bm.get_dump()))
raw = bm.predict(xgb.DMatrix(Xm[:1]), output_margin=True)
np.set_printoptions(precision=5, suppress=True)
print("raw margins:", raw, " softmax:", np.exp(raw) / np.exp(raw).sum())
print("softprob   :", bm.predict(xgb.DMatrix(Xm[:1])))
```

```text
trees: 12
raw margins: [[-0.11566  0.88301 -0.2119 ]]  softmax: [[0.21631 0.58722 0.19647]]
softprob   : [[0.21631 0.58722 0.19647]]
```

### 3.3 Objectives: What the Model Is Asked to Fit

The objective is a per-row loss $\ell(y_i, F_i)$ whose first and second derivatives with respect to the margin, $g_i = \partial \ell / \partial F_i$ and $h_i = \partial^2 \ell / \partial F_i^2$, are all the tree builder ever sees. That is why one solver serves every task. The common objectives and their derivatives:

| Objective | $\ell(y, F)$ | $g = \partial_F \ell$ | $h = \partial_F^2 \ell$ |
|---|---|---|---|
| squared error | $\tfrac12 (y - F)^2$ | $F - y$ | $1$ |
| binary log-loss, $p = \sigma(F)$ | $-[y \log p + (1-y) \log(1-p)]$ | $p - y$ | $p(1-p)$ |
| multiclass log-loss, class $k$ | $-\log p_k$ | $p_k - \mathbb{1}[y = k]$ | $p_k (1 - p_k)$ |
| Poisson, $\mu = e^F$ | $\mu - y F$ | $\mu - y$ | $\mu$ |
| quantile $\tau$ | $(y-F)(\tau - \mathbb{1}[y<F])$ | $\mathbb{1}[y<F] - \tau$ | $0$ (libraries substitute a constant or a smoothed loss) |
| pairwise ranking | $\log(1 + e^{-(F_i - F_j)})$ per pair $i \succ j$ | sum over pairs of $-\sigma(F_j - F_i)$, scaled by $|\Delta \text{NDCG}|$ in LambdaMART | corresponding second derivative |

Two details matter in practice. First, the hessian of log-loss, $p(1-p)$, is at most $0.25$ and goes to zero for confidently predicted rows, so confident rows stop influencing leaf values; this is the mechanism behind several hyperparameters (`min_child_weight` is a bound on the *sum of hessians*, not on the row count). Second, every library exposes a **custom objective** hook that returns $(g, h)$ per row. Supplying log-loss by hand reproduces the built-in objective to floating-point precision, which is the cleanest demonstration that the libraries are nothing more than "a tree builder over $(g, h)$":

```python
# file: custom_objective.py
import numpy as np, xgboost as xgb
from sklearn.datasets import make_classification

X, y = make_classification(n_samples=2000, n_features=8, random_state=1)
dtr = xgb.DMatrix(X, y)

def logistic_obj(preds, dtrain):
    """preds are raw margins; return per-row gradient and hessian of log-loss."""
    lab = dtrain.get_label()
    p = 1.0 / (1.0 + np.exp(-preds))
    return p - lab, p * (1.0 - p)

common = {"max_depth": 3, "eta": 0.3, "seed": 0, "tree_method": "hist"}
builtin = xgb.train({**common, "objective": "binary:logistic", "base_score": 0.5}, dtr, 20)
# with a custom objective base_score is a raw margin, so logit(0.5) = 0
custom = xgb.train({**common, "objective": "reg:squarederror", "base_score": 0.0}, dtr, 20, obj=logistic_obj)
m1 = builtin.predict(dtr, output_margin=True); m2 = custom.predict(dtr, output_margin=True)
print("max |margin difference|:", np.abs(m1 - m2).max())
```

```text
max |margin difference|: 9.536743e-07
```

The one trap in that script is the intercept: `base_score` is interpreted *after* the inverse link for a built-in objective (0.5 means probability 0.5, margin 0) but as a raw margin for a custom one. Getting this wrong shifts every margin by a constant and the two models disagree by up to 1.6 in margin while still ranking rows identically.

---

## 4. Anatomy of a Boosted Ensemble

### 4.1 The Additive Model and One Prediction Walked Through Three Trees

A trained gradient boosted model is

$$F(x) = b + \sum_{m=1}^{M} f_m(x), \qquad f_m(x) = w^{(m)}_{q_m(x)}$$

where $b$ is the intercept, $q_m(x)$ is the leaf that tree $m$ routes $x$ to, and $w^{(m)}$ is tree $m$'s vector of leaf values. The learning rate is not visible in this formula because the libraries store leaf values *after* multiplying by $\eta$; the stored tree is already the shrunken step. Prediction is therefore: walk each tree to a leaf, read the leaf value, add them all up, add the intercept, apply the inverse link.

To make this concrete, train three depth-2 trees on a 400-row synthetic merchant table (4.75% positives) and walk a single row through them. The data generator is shared by several scripts in this chapter:

```python
# file: toy_data.py
"""400 synthetic merchant rows with a 4.75% positive rate; shared by the other scripts."""
import numpy as np, pandas as pd

def make_merchants(n=400, seed=7):
    rng = np.random.default_rng(seed)
    age = rng.integers(1, 1000, n).astype(float)
    ratio = np.clip(rng.normal(0.95, 0.25, n), 0.1, 2.0)
    uploads_7d = rng.poisson(5, n).astype(float)
    verified = rng.integers(0, 2, n).astype(float)
    logit = -2.0 - 0.004 * age - 4.0 * (ratio - 0.95) + 0.15 * uploads_7d - 1.0 * verified
    y = (rng.random(n) < 1 / (1 + np.exp(-logit))).astype(int)
    age[rng.random(n) < 0.05] = np.nan          # young accounts without history
    X = pd.DataFrame({"age": age, "ratio": ratio, "uploads_7d": uploads_7d, "verified": verified})
    return X, y
```

```python
# file: three_tree_walk.py
import numpy as np, xgboost as xgb
from toy_data import make_merchants

X, y = make_merchants()
bst = xgb.train({"objective": "binary:logistic", "max_depth": 2, "eta": 0.3, "reg_lambda": 1.0,
                 "tree_method": "hist", "base_score": 0.5, "seed": 0}, xgb.DMatrix(X, y), 3)
for i, t in enumerate(bst.get_dump(with_stats=True)):
    print(f"--- tree {i} ---\n{t}")
row = X.iloc[[3]]
print("row:", row.to_dict("records")[0])
d1 = xgb.DMatrix(row)
np.set_printoptions(precision=4, suppress=True)
print("pred_leaf    :", bst.predict(d1, pred_leaf=True))
print("margin       :", bst.predict(d1, output_margin=True))
print("probability  :", bst.predict(d1))
print("pred_contribs:", bst.predict(d1, pred_contribs=True))
```

```text
--- tree 0 ---
0:[age<69] yes=1,no=2,missing=2,gain=4.16485596,cover=100
	1:[ratio<0.65686357] yes=3,no=4,missing=4,gain=2.19795942,cover=6.75
		3:leaf=0.0666666701,cover=1.25
		4:leaf=-0.323076963,cover=5.5
	2:[age<990] yes=5,no=6,missing=5,gain=0.232757568,cover=93.25
		5:leaf=-0.558176994,cover=92.25
		6:leaf=-0.150000006,cover=1

--- tree 1 ---
0:[age<93] yes=1,no=2,missing=2,gain=2.68618774,cover=93.0238571
	1:[ratio<0.65686357] yes=3,no=4,missing=4,gain=2.40650606,cover=8.22802162
		3:leaf=0.0762013048,cover=1.71160352
		4:leaf=-0.281712115,cover=6.51641846
	2:[ratio<0.690268338] yes=5,no=6,missing=6,gain=0.672698975,cover=84.7958298
		5:leaf=-0.312928408,cover=15.0643225
		6:leaf=-0.448953748,cover=69.7315063

--- tree 2 ---
0:[age<249] yes=1,no=2,missing=2,gain=2.36087036,cover=80.4266968
	1:[ratio<0.690268338] yes=3,no=4,missing=4,gain=1.68901348,cover=19.4770508
		3:leaf=-0.0445070341,cover=4.0240078
		4:leaf=-0.274154037,cover=15.4530439
	2:[ratio<0.646654487] yes=5,no=6,missing=6,gain=1.40316772,cover=60.949646
		5:leaf=-0.211660162,cover=7.93251467
		6:leaf=-0.398190677,cover=53.017128

row: {'age': 897.0, 'ratio': 0.6383517354285728, 'uploads_7d': 3.0, 'verified': 0.0}
pred_leaf    : [[5. 5. 5.]]
margin       : [-1.0828]
probability  : [0.253]
pred_contribs: [[-0.1004  0.2948  0.      0.     -1.2772]]
```

Read the dump format first. `0:[age<69] yes=1,no=2,missing=2` means node 0 tests `age < 69`; rows for which the test is true go to node 1, false to node 2, and rows with a missing `age` go to node 2 (the learned default direction). `cover` is the sum of hessians of the training rows that reached the node, which for log-loss with the initial $p = 0.5$ is $0.25$ per row, so `cover=100` at the root of tree 0 means 400 rows. `gain` is the loss reduction of the split. Note how the cover at the root shrinks from tree to tree (100, 93.0, 80.4): as rows become confidently classified, $p(1-p)$ shrinks, and they carry less weight in later trees.

Now walk the row (age 897, ratio 0.638):

```text
tree 0:  age < 69 ?    897 -> no  -> node 2
         age < 990 ?   897 -> yes -> node 5   leaf = -0.5582
tree 1:  age < 93 ?    897 -> no  -> node 2
         ratio < 0.690 ? 0.638 -> yes -> node 5   leaf = -0.3129
tree 2:  age < 249 ?   897 -> no  -> node 2
         ratio < 0.647 ? 0.638 -> yes -> node 5   leaf = -0.2117

margin = logit(0.5) + (-0.5582) + (-0.3129) + (-0.2117) = 0 - 1.0828 = -1.0828
p      = sigmoid(-1.0828) = 0.253
```

The three `pred_leaf` indices `[5, 5, 5]` are exactly the nodes reached. The margin is the sum of three stored leaf values plus an intercept of $\text{logit}(0.5) = 0$. The `pred_contribs` row says the same margin split by feature: `age` contributes $-0.1004$, `ratio` $+0.2948$, the two unused features $0$, and the bias term $-1.2772$. The bias is *not* `base_score`: it is the expected model output over the training distribution (the cover-weighted average of all leaves), and the per-feature contributions are deviations from that expectation.

Two more facts about the stored leaves. First, the leaf values are already multiplied by `eta = 0.3`. XGBoost also keeps, for every *internal* node, the unshrunken Newton weight it would have had as a leaf, in a `base_weights` array: the root of tree 0 stores $-1.792 = -181/101$ ($G = 0.5 \times 400 - 19 = 181$ at $p = 0.5$ with 19 positives, $H = 100$, $\lambda = 1$), and the `prune` updater multiplies that by the learning rate when it collapses a split back into a leaf. For leaves, `base_weights` simply repeats the shrunken leaf value. Second, a leaf is a *constant* for every row that reaches it, so the model's output takes at most $\prod_m (\text{leaves in tree } m)$ distinct values (here $4^3 = 64$). In practice with hundreds of trees the output looks continuous, but it is a staircase, which is why calibrators such as isotonic regression fit GBM scores well.

### 4.2 In-Memory Layout: Node Arrays and Oblivious Tables

No library stores trees as linked objects. Every one of them stores a tree as a set of **parallel arrays indexed by node id**, because that is what makes prediction a tight loop over integers with no pointer chasing. The arrays differ in detail, and reading them off disk is the subject of the persistence section, so the shapes are worth seeing side by side.

**XGBoost** (`RegTree`): one entry per node, leaves included, node 0 is the root. Tree 0 above, as stored:

```text
node           0        1        2        3        4        5        6
split_index    0(age)   1(ratio) 0(age)   -        -        -        -
split_cond     69.0     0.6569   990.0    0.0667   -0.3231  -0.5582  -0.15   <- leaves reuse this field for their value
left_child     1        3        5        -1       -1       -1       -1      <- -1 marks a leaf
right_child    2        4        6        -1       -1       -1       -1
default_left   0        0        1        0        0        0        0
base_weight    -1.792   -0.839   -1.851   0.0667   -0.3231  -0.5582  -0.15   <- internal nodes: unshrunk Newton weight; leaves: the stored leaf value
sum_hessian    100      6.75     93.25    1.25     5.5      92.25    1
loss_change    4.165    2.198    0.233    0        0        0        0
```

A leaf is a node whose `left_child` is $-1$; its value lives in the same `split_condition` slot an internal node uses for its threshold. Categorical splits add a CSR-style set of arrays (`categories`, `categories_nodes`, `categories_segments`, `categories_sizes`) holding the category bitsets per splitting node.

**LightGBM** (`Tree`): internal nodes and leaves are *separate* arrays, and a child reference is an internal node index when non-negative and a leaf index encoded as the bitwise complement `~leaf` when negative. The same model trained in LightGBM gives, for tree 0:

```text
split_feature   0        0        1           (internal nodes 0, 1, 2)
threshold       61.5     997      0.9467
decision_type   8        10       2           (bit flags, decoded in 8.3)
left_child      2       -2       -1           -2 = ~1 -> leaf 1 ;  -1 = ~0 -> leaf 0
right_child     1       -3       -4           -3 = ~2 -> leaf 2 ;  -4 = ~3 -> leaf 3
leaf_value      -0.0353  -0.5586  0.12   -0.3882      (leaves 0..3)
leaf_count      13       373      1      13
```

So internal node 0 (`age <= 61.5`) sends true rows to internal node 2 and false rows to internal node 1; node 1 (`age <= 997`) sends true rows to leaf 1 ($-0.5586$) and false rows to leaf 2. This split-and-complement layout lets LightGBM grow a tree leaf-wise by appending to both arrays without renumbering.

**CatBoost** (oblivious, or symmetric, trees): a depth-$d$ tree uses the **same split at every node of a level**, so the tree is fully described by a list of $d$ splits and an array of $2^d$ leaf values. There are no node arrays at all. The leaf index is assembled from the $d$ boolean test results as bits:

```text
tree 0 of the CatBoost model (depth 2):
  split 0:  uploads_7d > 5.5      -> bit 0
  split 1:  age        > 594      -> bit 1
  leaf_values[4] = [-0.5108, -0.5234, -0.5222, -0.5455]

row (uploads_7d = 3, age = 897):  bit0 = 0, bit1 = 1  ->  index = 0 + 2*1 = 2  ->  -0.5222
```

Prediction for a whole tree is $d$ comparisons and one array lookup, branch-free and SIMD-friendly, which is why CatBoost's CPU inference is fast. The cost is expressiveness: an oblivious tree of depth $d$ has $2^d$ leaves but only $d$ distinct splits, so it needs more trees for the same fit. CatBoost also supports non-symmetric trees (`grow_policy = Depthwise | Lossguide`), stored as step nodes with left/right subtree offsets.

**scikit-learn** (`HistGradientBoosting`): a single NumPy structured array per tree with one record per node, dtype `(value, count, feature_idx, num_threshold, missing_go_to_left, left, right, gain, depth, is_leaf, bin_threshold, is_categorical, bitset_idx)`. The `bin_threshold` field is the integer bin edge used during training, `num_threshold` the real-valued threshold used at prediction time.

**YDF**: a protobuf `Node` per node (condition, `na_value` = whether a missing value counts as true, output value, training statistics), serialized depth-first into sharded record files; the in-memory inference engine builds its own flat arrays from them.

### 4.3 Inference Mechanics and Cost

Predicting one row costs one root-to-leaf walk per tree, so roughly $M \times \bar d$ comparisons, each with a data-dependent branch and a cache access to the node arrays. The arithmetic is trivial; the cost is memory and branching. Measured on this sandbox (22 cores, numbers in microseconds per batch, per-row cost in parentheses) for two 500-tree models on 40 features:

```python
# file: latency.py
import time, numpy as np, lightgbm as lgb, xgboost as xgb
from sklearn.datasets import make_classification

X, y = make_classification(n_samples=60_000, n_features=40, n_informative=12, n_redundant=6,
                           weights=[0.95, 0.05], flip_y=0.02, random_state=0)
Xtr, ytr, Xva = X[:40_000], y[:40_000], X[40_000:]

def bench(fn, xb, reps):
    fn(xb); t0 = time.perf_counter()
    for _ in range(reps): fn(xb)
    return (time.perf_counter() - t0) / reps * 1e6

m = lgb.train({"objective": "binary", "verbose": -1, "seed": 0, "num_threads": 4,
               "learning_rate": 0.05, "num_leaves": 31}, lgb.Dataset(Xtr, ytr), 500)
b = xgb.train({"objective": "binary:logistic", "tree_method": "hist", "max_depth": 6,
               "eta": 0.05, "nthread": 4}, xgb.DMatrix(Xtr, ytr), 500)
print(f"{'batch':>6s} | {'LGBM 1 thread':>16s} | {'LGBM 4 threads':>16s} | {'XGB 1 thread':>16s} | {'XGB 4 threads':>16s}")
for bs in [1, 10, 100, 1000, 10000]:
    xb, reps = Xva[:bs], max(5, 2000 // bs)
    l1 = bench(lambda a: m.predict(a, num_threads=1), xb, reps)
    l4 = bench(lambda a: m.predict(a, num_threads=4), xb, reps)
    b.set_param({"nthread": 1}); x1 = bench(lambda a: b.inplace_predict(a), xb, reps)
    b.set_param({"nthread": 4}); x4 = bench(lambda a: b.inplace_predict(a), xb, reps)
    f = lambda t: f"{t:8.0f} ({t / bs:6.2f})"
    print(f"{bs:6d} | {f(l1)} | {f(l4)} | {f(x1)} | {f(x4)}")
```

```text
 batch |    LGBM 1 thread |   LGBM 4 threads |     XGB 1 thread |    XGB 4 threads
     1 |       20 ( 20.39) |       22 ( 21.55) |      124 (123.84) |      148 (147.67)
    10 |      196 ( 19.62) |       83 (  8.33) |      311 ( 31.12) |      299 ( 29.87)
   100 |     1834 ( 18.34) |      713 (  7.13) |      756 (  7.56) |      436 (  4.36)
  1000 |    17990 ( 17.99) |     6060 (  6.06) |     4356 (  4.36) |     2161 (  2.16)
 10000 |   178733 ( 17.87) |    55446 (  5.54) |    41445 (  4.14) |    14604 (  1.46)
```

What the table teaches, beyond the raw numbers (which depend on the machine and are not a benchmark of the libraries):

- **A single-row prediction through 500 trees of 31 leaves takes about 20 µs** of actual tree walking (LightGBM, one thread). That is roughly 2,500 node visits, i.e. 8 ns each, consistent with L1/L2-resident node arrays and a mispredicted branch every few nodes. Budget this before promising a p99.
- **Per-call overhead dominates small batches.** XGBoost's single-row call costs 124 µs, most of it Python-to-C boundary and input validation rather than tree walking; at 10,000 rows the per-row cost falls to 1.5 µs. For an online scorer, this argues for a thin C++ or Go path, or a compiled model (section 8.5), rather than calling the Python `predict` per request.
- **Threads do not help single rows and can hurt.** Fan-out costs more than one row's work. The first time this experiment ran without pinning `num_threads`, LightGBM's single-row latency was 5.7 ms because it spun up all 22 cores; set the thread count explicitly in serving processes.
- **Batching pays, but sublinearly.** Four threads gave 3.2x at 10,000 rows for LightGBM and 2.8x for XGBoost.

Three implementation strategies change these constants. **Row-major walking** (the default) processes one row through all trees, touching every tree's arrays once per row; it is cache-friendly for the row, not for the model. **Row-blocked walking** (XGBoost's CPU predictor takes rows in blocks of 64 and runs every tree over the block) keeps each tree's arrays hot in cache across the block instead of reloading them per row. **Compilation** turns each tree into straight-line code with the thresholds as immediates (Treelite, lleaves, and ONNX Runtime's tree-ensemble kernels), removing the node-array loads entirely; lleaves' benchmark table reports about 5x over LightGBM's native predictor at batch size 1 and 10 to 16x for larger batches. Model size is the other lever: the 500-tree LightGBM model above has 15,500 leaves and serializes to 1.7 MB of text, and a 5,000-tree depth-8 model will not fit in L2 cache, at which point prediction becomes memory-bound.

---

## 5. How Boosting Learns

### 5.1 Functional Gradient Descent: Friedman's Algorithm Traced by Hand

The parameters of the model are the trees: their structure and their leaf values. They cannot be learned jointly (the structure is discrete), so training is a greedy forward stagewise procedure: fix all previous trees, add one new tree that most reduces the training loss, repeat.

Friedman's formulation makes "most reduces the loss" precise by treating the model $F$ as a point in function space and doing gradient descent there. With a training loss $L(F) = \sum_i \ell(y_i, F(x_i))$, the gradient of $L$ with respect to the *value of $F$ at training point $i$* is $g_i = \partial \ell(y_i, F_i) / \partial F_i$. A gradient step would move every $F(x_i)$ by $-\eta g_i$, but that only defines the update at the training points. A tree is fit to the **pseudo-residuals** $r_i = -g_i$ to extend the step to all of feature space, and the tree's output replaces the step:

$$F_m(x) = F_{m-1}(x) + \eta \, h_m(x), \qquad h_m = \arg\min_h \sum_i \big(r_i - h(x_i)\big)^2 .$$

For squared loss $\ell = \tfrac12 (y - F)^2$ the pseudo-residual is the plain residual $y - F$, which recovers the residual-fitting intuition the chapter started with. The original algorithm also fits an optimal step length per leaf by a one-dimensional line search; for squared loss that line search gives the leaf mean, which is what the regression tree already computed, so the two coincide.

**Trace: three rounds of stumps on the 8-row table, $\eta = 0.5$.** The script fits each stump by exhaustive search over the 14 candidate splits, exactly as for the CART tree, but on the residuals:

```python
# file: boosting_by_hand.py
import numpy as np
from sklearn.ensemble import GradientBoostingRegressor

age   = np.array([3, 10, 25, 40, 120, 200, 365, 700], dtype=float)
ratio = np.array([0.30, 0.45, 0.95, 0.35, 1.00, 0.50, 1.05, 0.90])
y     = np.array([9.0, 7.0, 2.0, 6.0, 1.0, 3.0, 1.0, 2.0])
X, names, eta = np.column_stack([age, ratio]), ["age", "ratio"], 0.5

def best_stump(target):
    """Exhaustive search over features and midpoints; returns (feature, thr, left mean, right mean)."""
    best = None
    for j in range(X.shape[1]):
        vals = np.unique(X[:, j])
        for thr in (vals[:-1] + vals[1:]) / 2:
            L = X[:, j] < thr
            sse = ((target[L] - target[L].mean()) ** 2).sum() + ((target[~L] - target[~L].mean()) ** 2).sum()
            if best is None or sse < best[0]:
                best = (sse, j, thr, target[L].mean(), target[~L].mean())
    return best[1:]

np.set_printoptions(precision=4, suppress=True)
F = np.full(8, y.mean())
print("F0 =", F[0])
for m in range(1, 4):
    r = y - F                                   # negative gradient of 1/2 (y - F)^2
    j, thr, wL, wR = best_stump(r)
    F = F + eta * np.where(X[:, j] < thr, wL, wR)
    print(f"round {m}: r = {r}\n         stump {names[j]} < {thr:.3f} ? {wL:.4f} : {wR:.4f}"
          f"\n         F{m} = {F}   loss = {0.5 * ((y - F) ** 2).sum():.4f}")

ref = GradientBoostingRegressor(n_estimators=3, learning_rate=0.5, max_depth=1).fit(X, y)
print("scikit-learn:", ref.predict(X))
```

```text
F0 = 3.875
round 1: r = [ 5.125  3.125 -1.875  2.125 -2.875 -0.875 -2.875 -1.875]
         stump ratio < 0.475 ? 3.4583 : -2.0750
         F1 = [5.6042 5.6042 2.8375 5.6042 2.8375 2.8375 2.8375 2.8375]   loss = 10.9094
round 2: r = [ 3.3958  1.3958 -0.8375  0.3958 -1.8375  0.1625 -1.8375 -0.8375]
         stump age < 17.500 ? 2.3958 : -0.7986
         F2 = [6.8021 6.8021 2.4382 5.2049 2.4382 2.4382 2.4382 2.4382]   loss = 5.1694
round 3: r = [ 2.1979  0.1979 -0.4382  0.7951 -1.4382  0.5618 -1.4382 -0.4382]
         stump ratio < 0.700 ? 0.9382 : -0.9382
         F3 = [7.2712 7.2712 1.9691 5.674  1.9691 2.9073 1.9691 1.9691]   loss = 2.5287
scikit-learn: [7.2712 7.2712 1.9691 5.674  1.9691 2.9073 1.9691 1.9691]
```

Follow row 1 (age 3, ratio 0.30, $y = 9$). It starts at the mean $3.875$ with residual $5.125$. Round 1 finds the same best split as the full tree did, `ratio < 0.475`, with left mean $3.458$; row 1 moves by $0.5 \times 3.458 = 1.729$ to $5.604$. Its residual is now $3.396$, still the largest, and round 2 splits `age < 17.5` to address exactly the young accounts; row 1 moves by $0.5 \times 2.396 = 1.198$ to $6.802$. Round 3 adds $0.469$. After three rounds the training loss has fallen from $32.44$ (predicting the mean) to $2.53$, and every stump has attacked the rows with the largest remaining residuals. That is the whole mechanism: each round's tree is a function of the *current* errors, and shrinkage spreads the correction over several rounds so that no single stump commits the ensemble to a wrong boundary.

Also note what shrinkage costs: with $\eta = 1$ round 1 alone would have reached a loss of $\tfrac12 (4.67 + 2.80) = 3.73$ on these 8 rows, lower than the $10.91$ that $\eta = 0.5$ gets after one round. Shrinkage trades training speed for generalization; it is not free on the training set.

### 5.2 Second-Order Boosting: Leaf Weights and Split Gain from the Taylor Expansion

Friedman's algorithm uses only first derivatives, and for losses other than squared error the "fit a regression tree to $-g$, then line-search" procedure is an approximation of the optimal tree. XGBoost's formulation (Chen and Guestrin, 2016, following Friedman, Hastie, and Tibshirani's LogitBoost) instead expands the loss to **second order** and solves exactly for the best leaf values of any given structure. LightGBM, CatBoost, scikit-learn's histogram estimators, and YDF (with `use_hessian_gain`) all use this formulation. It is the formula behind every modern GBM, so it is derived here in full.

**Objective for the $t$-th tree.** With regularization on the new tree $f_t$,

$$\mathcal{L}^{(t)} = \sum_{i=1}^n \ell\big(y_i,\; F^{(t-1)}_i + f_t(x_i)\big) + \Omega(f_t), \qquad \Omega(f) = \gamma T + \tfrac12 \lambda \sum_{j=1}^{T} w_j^2 ,$$

where $T$ is the number of leaves and $w_j$ the leaf values. $\gamma$ charges a fixed price per leaf, $\lambda$ an L2 price on leaf values.

**Taylor expansion.** Expand $\ell$ around the current margin $F^{(t-1)}_i$ to second order in the small quantity $f_t(x_i)$:

$$\ell\big(y_i, F_i + f_t(x_i)\big) \approx \ell(y_i, F_i) + g_i f_t(x_i) + \tfrac12 h_i f_t(x_i)^2, \qquad g_i = \frac{\partial \ell}{\partial F_i}, \quad h_i = \frac{\partial^2 \ell}{\partial F_i^2}.$$

The first term is a constant (it does not depend on the new tree) and drops out. **Everything the tree builder needs about the loss is the pair $(g_i, h_i)$ per row.**

**Regroup by leaf.** A tree assigns a constant $w_j$ to every row in leaf $j$. Let $I_j$ be the set of rows in leaf $j$, $G_j = \sum_{i \in I_j} g_i$ and $H_j = \sum_{i \in I_j} h_i$. Then

$$\mathcal{L}^{(t)} \approx \sum_{j=1}^{T} \Big[ G_j w_j + \tfrac12 (H_j + \lambda) w_j^2 \Big] + \gamma T .$$

**Optimal leaf value.** Each bracket is a quadratic in $w_j$ alone; setting its derivative to zero,

$$w_j^{*} = -\frac{G_j}{H_j + \lambda}, \qquad \mathcal{L}^{*} = -\tfrac12 \sum_{j=1}^{T} \frac{G_j^2}{H_j + \lambda} + \gamma T .$$

This is a **Newton step** per leaf (gradient over curvature), damped by $\lambda$. The quantity $G_j^2 / (H_j + \lambda)$ is the **structure score** of a leaf: how much loss that leaf removes if given its optimal value. For squared loss $h_i = 1$, so $w^* = -\sum (F_i - y_i) / (n_j + \lambda) = \sum (y_i - F_i) / (n_j + \lambda)$, the mean residual shrunk toward zero. For log-loss $w^* = -\sum (p_i - y_i) / (\sum p_i(1-p_i) + \lambda)$: rows with $p_i$ near 0 or 1 contribute little to the denominator *and* the numerator, so uncertain rows dominate the leaf value.

**Split gain.** Splitting a node with statistics $(G, H)$ into children $(G_L, H_L)$ and $(G_R, H_R)$ changes $\mathcal{L}^*$ by

$$\text{Gain} = \tfrac12 \left[ \frac{G_L^2}{H_L + \lambda} + \frac{G_R^2}{H_R + \lambda} - \frac{(G_L + G_R)^2}{H_L + H_R + \lambda} \right] - \gamma .$$

A split is worth making only if its gain is positive. This single formula replaces the SSE criterion of CART and explains, mechanically, what the regularization hyperparameters do: $\lambda$ inflates every denominator, which hurts small-$H$ leaves most; $\gamma$ is a flat tax per split; `min_child_weight` forbids children with $H$ below a threshold outright.

**Trace: Newton boosting with log-loss on the 8-row table, depth 2, $\lambda = 1$, $\gamma = 0$, $\eta = 1$.**

Initial margin: the base score is the positive rate $p_0 = 3/8 = 0.375$, so $F_0 = \text{logit}(0.375) = -0.5108$ for every row. Gradients and hessians of log-loss at $p = 0.375$:

```text
row      1       2       3       4       5       6       7       8
y        1       1       0       1       0       0       0       0
g=p-y   -0.625  -0.625   0.375  -0.625   0.375   0.375   0.375   0.375
h=p(1-p) 0.2344  0.2344  0.2344  0.2344  0.2344  0.2344  0.2344  0.2344
```

Root: $G = 0$ (the base score already fits the mean), $H = 1.875$, structure score $0$. Candidate splits, with the gain formula applied (six of the fourteen shown):

```text
feature    thr      G_L     H_L      G_R     H_R     gain
age     17.500  -1.2500  0.4687   1.2500  1.4062   0.8566
age     80.000  -1.5000  0.9375   1.5000  0.9375   1.1613
ratio    0.400  -1.2500  0.4687   1.2500  1.4062   0.8566
ratio    0.475  -1.8750  0.7031   1.8750  1.1719   1.8415   <-- best
ratio    0.700  -1.5000  0.9375   1.5000  0.9375   1.1613
ratio    0.925  -1.1250  1.1719   1.1250  0.7031   0.6629
```

Verify the winner by hand: $G_L = 3 \times (-0.625) = -1.875$, $H_L = 3 \times 0.2344 = 0.7031$; $G_R = 5 \times 0.375 = 1.875$, $H_R = 1.1719$.

$$\text{Gain} = \tfrac12 \left[ \frac{1.875^2}{0.7031 + 1} + \frac{1.875^2}{1.1719 + 1} - 0 \right] = \tfrac12 \left[ 2.0643 + 1.6187 \right] = 1.8415 .$$

Leaf values: $w_L = 1.875 / 1.7031 = 1.1009$ and $w_R = -1.875 / 2.1719 = -0.8633$.

Now try to grow the left child (rows 1, 2, 4; $G = -1.875$, $H = 0.7031$). Its structure score is $1.875^2 / 1.7031 = 2.0643$. The best candidate, `age < 6.5`, gives children $(G, H) = (-0.625, 0.2344)$ and $(-1.25, 0.4687)$ with scores $0.3906 / 1.2344 = 0.3164$ and $1.5625 / 1.4687 = 1.0638$:

$$\text{Gain} = \tfrac12 [0.3164 + 1.0638 - 2.0643] = -0.3420 < 0 .$$

Every candidate in both children has negative gain, so the tree stops as a stump. This is $\lambda$ at work: the three left rows all have the same $g$, so splitting them cannot reduce loss, and the regularization term, which charges $\tfrac12 \lambda w^2$ per leaf, makes two small leaves strictly worse than one. With $\lambda = 0$ the gain would be exactly $0$.

After tree 1 ($\eta = 1$): margins $0.5901$ for rows 1, 2, 4 and $-1.3741$ for the rest; probabilities $0.6434$ and $0.2020$; log-loss down from $5.2925$ to $2.4510$.

Round 2 recomputes $(g, h)$ at the new probabilities, and now the hessians differ between the groups:

```text
row      1       2       3       4       5       6       7       8
p        0.6434  0.6434  0.2020  0.6434  0.2020  0.2020  0.2020  0.2020
g       -0.3566 -0.3566  0.2020 -0.3566  0.2020  0.2020  0.2020  0.2020
h        0.2294  0.2294  0.1612  0.2294  0.1612  0.1612  0.1612  0.1612
```

The same split wins with gain $0.6206$ (smaller, because the gradients have shrunk), leaf values $w_L = 1.0698 / 1.6883 = 0.6337$ and $w_R = -1.0098 / 1.8058 = -0.5592$, and again no child split is profitable. Margins become $1.2238$ and $-1.9333$, probabilities $0.7727$ and $0.1264$, log-loss $1.4491$. XGBoost, run with the same settings, produces exactly these trees:

```python
# file: newton_check.py
import numpy as np, xgboost as xgb

age   = np.array([3, 10, 25, 40, 120, 200, 365, 700], dtype=float)
ratio = np.array([0.30, 0.45, 0.95, 0.35, 1.00, 0.50, 1.05, 0.90])
fraud = np.array([1, 1, 0, 1, 0, 0, 0, 0])
d = xgb.DMatrix(np.column_stack([age, ratio]), label=fraud, feature_names=["age", "ratio"])
bst = xgb.train({"objective": "binary:logistic", "max_depth": 2, "eta": 1.0, "reg_lambda": 1.0,
                 "gamma": 0.0, "min_child_weight": 0.0, "tree_method": "exact",
                 "base_score": fraud.mean()}, d, num_boost_round=2)
for i, t in enumerate(bst.get_dump(with_stats=True)):
    print(f"--- tree {i} ---\n{t}")
np.set_printoptions(precision=4, suppress=True)
print("margins:", bst.predict(d, output_margin=True))
print("probabilities:", bst.predict(d))
```

```text
--- tree 0 ---
0:[ratio<0.474999994] yes=1,no=2,missing=1,gain=3.68292522,cover=1.875
	1:leaf=1.10091746,cover=0.703125
	2:leaf=-0.863309324,cover=1.171875

--- tree 1 ---
0:[ratio<0.474999994] yes=1,no=2,missing=1,gain=1.24110579,cover=1.49415994
	1:leaf=0.633671761,cover=0.688321233
	2:leaf=-0.559165657,cover=0.805838704

margins: [ 1.2238  1.2238 -1.9333  1.2238 -1.9333 -1.9333 -1.9333 -1.9333]
probabilities: [0.7727 0.7727 0.1264 0.7727 0.1264 0.1264 0.1264 0.1264]
```

Two conventions to notice in the dump. `cover` is $H$ of the node ($1.875$ at the root, $0.7031$ in the left leaf), not a row count. And XGBoost's reported `gain` is $3.6829 = 2 \times 1.8415$: the library computes the bracket without the $\tfrac12$ factor and compares *that* against $\gamma$ (`min_split_loss`), so an XGBoost $\gamma$ is on a scale twice the one in the formula above. LightGBM and scikit-learn also report gains without the $\tfrac12$. The leaf values match the hand computation to four decimals.

### 5.3 Split Finding: Exact Scans, Histograms, and Quantile Sketches

The gain formula needs, for each candidate split of a node, the sums $(G_L, H_L)$ and $(G_R, H_R)$. How the candidates are enumerated and how the sums are obtained is where the libraries spend their engineering, and where training complexity is decided.

**Exact greedy (XGBoost `tree_method=exact`, scikit-learn's classic `GradientBoostingClassifier`).** For each feature, sort the node's rows by that feature's value and scan left to right, accumulating $G_L$ and $H_L$; $G_R = G - G_L$ and $H_R = H - H_L$ come for free. Every distinct value is a candidate threshold. The scan is $O(n)$ per feature per node after an $O(n \log n)$ sort, which XGBoost does once per feature in a compressed column (CSC) block before training. The cost per tree is about $O(n \cdot d \cdot \text{depth})$ plus the sorting, and the algorithm cannot be distributed or run out of core without approximation.

**Histogram-based (LightGBM, XGBoost `hist`, scikit-learn `HistGradientBoosting`, CatBoost, YDF).** Before training, each feature is **binned**: its range is cut into at most `max_bin` intervals (255 by default) at quantiles of the training distribution, and every value is replaced by its bin index, a `uint8`. Training then works on integers. To find the best split of a node:

1. Build a **gradient histogram** per feature: for each bin $k$, $G_k = \sum_{i \in \text{node},\, \text{bin}(x_{ij}) = k} g_i$ and $H_k$ likewise. One pass over the node's rows, $O(n_{\text{node}} \cdot d)$ additions.
2. Scan the bins in order, accumulating $G_L, H_L$ and evaluating the gain at each bin boundary. $O(\text{bins} \cdot d)$, independent of $n$.

```text
feature "ratio" at the root, 4 bins for illustration:

bin        0: [0, 0.40)   1: [0.40, 0.70)   2: [0.70, 0.95)   3: [0.95, inf)
rows       1, 4           2, 6              8                 3, 5, 7
G_k       -1.250          -0.250            0.375             1.125
H_k        0.469           0.469            0.234             0.703

scan      split after bin 0: G_L=-1.250 H_L=0.469 | G_R= 1.250 H_R=1.406  -> gain 0.8566
          split after bin 1: G_L=-1.500 H_L=0.938 | G_R= 1.500 H_R=0.938  -> gain 1.1613
          split after bin 2: G_L=-1.125 H_L=1.172 | G_R= 1.125 H_R=0.703  -> gain 0.6629
```

(The gains agree with the exact table in 5.2 for the thresholds that coincide with bin edges. The exact best split, `ratio < 0.475`, is not available at this coarse binning; with 255 bins on real data the loss of resolution is negligible, and the binning even acts as a mild regularizer.)

Two refinements make this fast enough to dominate. **Histogram subtraction**: a node's histogram equals its parent's minus its sibling's, so only the smaller child is scanned and the larger is obtained by subtraction, halving the work at every level. **Sparsity**: a histogram over a sparse feature needs only its non-zero entries. XGBoost's `hist` builds the bins once globally from the whole training set; its `approx` method re-sketches candidates per tree using the hessians as weights, which is the original paper's **weighted quantile sketch** and matters when hessians vary a lot (rare in practice).

**Why quantile binning is the right discretization.** Candidate thresholds only need to separate rows into groups; placing them at quantiles puts the same number of rows in every bin, so a heavy-tailed feature such as transaction amount gets fine resolution where the data is dense and coarse resolution in the tail, exactly where distinguishing values would overfit anyway.

**Categorical splits in the histogram world.** The histogram over a categorical feature has one bin per category. LightGBM sorts the bins by $G_k / (H_k + \text{cat\_smooth})$ and scans that order, which by Fisher's result contains the optimal subset split, then regularizes it (`cat_l2`, `min_data_per_group`, `max_cat_threshold`).

**Missing values.** The histogram has an extra bin for "missing". The scan runs twice, once counting that bin on the left and once on the right, and the better direction becomes the node's default.

### 5.4 Regularization During Training

Each knob below acts at a specific point in the algorithm, which is the way to remember what it does:

| Knob (XGBoost name) | Where it acts | Mechanism |
|---|---|---|
| `eta` (learning rate) | after each tree | multiplies every leaf value by $\eta$; smaller steps, more trees, better generalization |
| `max_depth`, `max_leaves` | tree growth | caps the interaction order and the number of regions per tree |
| `min_child_weight` | split acceptance | rejects a split whose child has $H < $ threshold; for log-loss, "enough *uncertain* rows", since confident rows have $h \approx 0$ |
| `gamma` | split acceptance | flat cost per split subtracted from the gain; also the pruning threshold |
| `lambda` (L2) | leaf value and gain | $w^* = -G / (H + \lambda)$: shrinks leaves toward zero, most for small-$H$ leaves |
| `alpha` (L1) | leaf value | soft-thresholds $G$ before the division: $w^* = -\text{sign}(G)\max(0, |G| - \alpha) / (H + \lambda)$ |
| `max_delta_step` | leaf value | clips $|w^*|$; stabilizes extreme leaves in highly imbalanced log-loss problems |
| `subsample` | rows per tree | each tree sees a random fraction of rows (Friedman's stochastic gradient boosting); decorrelates trees and speeds up histograms |
| `colsample_bytree / bylevel / bynode` | features per tree / level / split | each split search sees a random feature subset; the random-forest idea applied to boosting |
| `max_bin` | binning | fewer bins, coarser thresholds, mild regularization and faster training |
| early stopping | number of trees | stop when a validation metric has not improved for $k$ rounds; the single most important control |

Everything in the table except early stopping and `eta` is a change to the gain formula or to what rows and features the formula sees. Early stopping is different in kind: it chooses $M$, the dimension of the ensemble, by validation, and it is the reason `n_estimators` is rarely tuned directly.

### 5.5 The End-to-End Training Loop, Complexity, and Parallelism

```mermaid
flowchart TD
    A["bin features: quantile sketch, max_bin bins per feature, store uint8 bin indices"] --> B["init margin F0 = link(mean of y), or base_margin"]
    B --> C{"round m at most M and not early-stopped?"}
    C -- yes --> D["compute g_i, h_i from (y_i, F_i) under the objective"]
    D --> E["sample rows (subsample / GOSS) and features (colsample)"]
    E --> F["grow tree: for the next node to expand, build gradient histograms, scan bins, pick max-gain split; stop at depth, leaves, min_child_weight, or gain below gamma"]
    F --> G["set leaf values w_j = -eta * G_j / (H_j + lambda)"]
    G --> H["F_i += f_m(x_i) for every training row; evaluate validation metric"]
    H --> C
    C -- no --> I["model = intercept + list of trees + objective"]
```

**Which node to expand next** is the one structural choice the flowchart hides. **Depth-wise** growth (XGBoost default) expands every node of the current level before moving to the next, producing balanced trees of exactly `max_depth`. **Leaf-wise** or best-first growth (LightGBM, scikit-learn, XGBoost `grow_policy=lossguide`, YDF `BEST_FIRST_GLOBAL`) keeps a priority queue of all current leaves keyed by their best split gain and always expands the most profitable one, producing unbalanced trees with a leaf budget (`num_leaves`). For a fixed number of leaves, leaf-wise reaches lower training loss, because it spends leaves where the gain is; it also overfits more easily on small data, which is why LightGBM's tuning guide pairs `num_leaves` with `min_data_in_leaf` and a `max_depth` cap. **Symmetric** growth (CatBoost) chooses one split per level for all nodes of that level, picking the split that maximizes the summed gain across the level.

**Complexity.** Per boosting round, with $n$ rows, $d$ features, $B$ bins and a tree of $L$ leaves grown to depth $D$: computing $(g, h)$ is $O(n)$; histogram construction is $O(n \cdot d)$ per level with subtraction, so $O(n \cdot d \cdot D)$ per tree; split search is $O(d \cdot B)$ per node, so $O(L \cdot d \cdot B)$; updating the margins is $O(n \cdot D)$. For $M$ rounds the total is about $O(M \cdot n \cdot d \cdot D)$, linear in rows and features. The binned matrix costs $n \cdot d$ bytes (uint8), so a $10^7 \times 500$ table is 5 GB of training state; XGBoost's external-memory mode and LightGBM's `two_round` loading exist for when that does not fit.

**Parallelism.** Inside one machine, the histogram build and the per-feature scan parallelize over features (and over rows for the build), which is what `nthread` controls. Across machines there are two schemes. **Feature-parallel** gives each worker a subset of features and the full set of rows; workers find their local best split and exchange only the winner, which is cheap but does not scale with $n$. **Data-parallel** gives each worker a subset of rows; workers build local histograms and combine them with an all-reduce (or LightGBM's reduce-scatter trick, where each worker becomes responsible for merging a subset of features), at a communication cost of $O(d \cdot B)$ per node, independent of $n$. XGBoost's Dask and Spark integrations and LightGBM's `tree_learner=data` do this. **GPU** training keeps the binned matrix in device memory and builds histograms with atomic adds; as a rule of thumb rather than a benchmark, it is several times faster than a multicore CPU for large $n$ and shallow trees, with reported speedups ranging from a few times to about 20x.

---

## 6. Hyperparameters

### 6.1 The Map: Capacity, Learning, Regularization, Sampling, Categoricals

Every GBM hyperparameter acts on one mechanism of the training loop, and the libraries mostly expose the same knobs under different names and defaults. The table is the Rosetta stone; the mechanism column is the thing to remember.

| Mechanism | XGBoost (default) | LightGBM (default) | CatBoost (default) | scikit-learn HGB (default) | YDF (default) |
|---|---|---|---|---|---|
| number of trees | `num_boost_round` / `n_estimators` (100 in the sklearn API) | `num_iterations` (100) | `iterations` (1000) | `max_iter` (100) | `num_trees` (300) |
| learning rate | `eta` / `learning_rate` (0.3) | `learning_rate` (0.1) | `learning_rate` (auto-selected from dataset size and iterations) | `learning_rate` (0.1) | `shrinkage` (0.1) |
| depth cap | `max_depth` (6) | `max_depth` (-1, none) | `depth` (6) | `max_depth` (None) | `max_depth` (6) |
| leaf budget | `max_leaves` (0, with `grow_policy=lossguide`) | `num_leaves` (31) | $2^{\text{depth}}$ (symmetric) | `max_leaf_nodes` (31) | `max_num_nodes` (31, with `BEST_FIRST_GLOBAL`) |
| growth policy | `grow_policy` (`depthwise`) | leaf-wise, always | `grow_policy` (`SymmetricTree`) | leaf-wise (best-first) | `growing_strategy` (`LOCAL` = depth-wise) |
| leaf size floor | `min_child_weight` (1, hessian sum) | `min_data_in_leaf` (20) and `min_sum_hessian_in_leaf` (1e-3) | `min_data_in_leaf` (1, non-symmetric only) | `min_samples_leaf` (20) | `min_examples` (5) |
| gain floor | `gamma` (0) | `min_gain_to_split` (0) | – | – | – |
| L2 on leaves | `lambda` (1) | `lambda_l2` (0) | `l2_leaf_reg` (3) | `l2_regularization` (0) | `l2_regularization` (0) |
| L1 on leaves | `alpha` (0) | `lambda_l1` (0) | – | – | `l1_regularization` (0) |
| row sampling | `subsample` (1), `sampling_method` (`uniform` or `gradient_based`) | `bagging_fraction` (1) with `bagging_freq` (0); `data_sample_strategy` (`bagging` or `goss`) | `bootstrap_type` (`MVS` on CPU), `subsample` | – | `subsample` (1), `sampling_method` (`RANDOM`, `GOSS`) |
| column sampling | `colsample_bytree` / `bylevel` / `bynode` (1) | `feature_fraction` (1), `feature_fraction_bynode` (1) | `rsm` (1) | `max_features` (1.0, per split) | `num_candidate_attributes_ratio` (-1 = all) |
| bins | `max_bin` (256) | `max_bin` (255) | `border_count` (254 on CPU) | `max_bins` (255) | exact numerical splits unless `discretize_numerical_columns` (false) |
| categorical handling | `enable_categorical`, `max_cat_to_onehot`, `max_cat_threshold` | `categorical_feature`, `max_cat_to_onehot` (4), `cat_smooth` (10), `cat_l2` (10), `min_data_per_group` (100) | `cat_features`, `one_hot_max_size`, CTR settings | `categorical_features` | `categorical_algorithm` (`CART`, `ONE_HOT`, `RANDOM`) |
| early stopping | `early_stopping_rounds` | `early_stopping_round` | `od_type`, `od_wait`, `use_best_model` | `early_stopping` (auto above 10,000 rows), `n_iter_no_change` | `early_stopping` (`LOSS_INCREASE`), `validation_ratio` (0.1), `early_stopping_num_trees_look_ahead` (30) |
| class weighting | `scale_pos_weight` (1) | `scale_pos_weight`, `is_unbalance` | `scale_pos_weight`, `auto_class_weights` | `class_weight` | – |
| second-order gain | always | always | always | always | `use_hessian_gain` (false) |

Three things hide in the defaults. XGBoost's `eta = 0.3` and `lambda = 1` are aggressive and regularized respectively, while LightGBM's `learning_rate = 0.1` and `lambda_l2 = 0` are gentler and unregularized; a model moved between the two with "the same" parameters is not the same model. LightGBM's `min_data_in_leaf = 20` is a row count while XGBoost's `min_child_weight = 1` is a hessian sum, which for log-loss can be anywhere from 4 rows (at $p = 0.5$) to hundreds of confidently classified rows. And YDF's `early_stopping` is on by default with a 10% validation split carved out of the training data, so a YDF model trained "on all the data" uses 90% of it unless `validation_ratio = 0`.

### 6.2 Interactions

Hyperparameters are not independent, and the interactions follow from the mechanics. Measured on a 60,000-row synthetic binary problem (40 features, 5% positives), with LightGBM and early stopping on a held-out 20,000 rows:

```python
# file: hyperparams.py
import lightgbm as lgb
from sklearn.datasets import make_classification
from sklearn.metrics import log_loss

X, y = make_classification(n_samples=60_000, n_features=40, n_informative=12, n_redundant=6,
                           weights=[0.95, 0.05], flip_y=0.02, random_state=0)
Xtr, ytr, Xva, yva = X[:40_000], y[:40_000], X[40_000:], y[40_000:]
dtr, dva = lgb.Dataset(Xtr, ytr), lgb.Dataset(Xva, yva)
base = {"objective": "binary", "verbose": -1, "seed": 0, "num_threads": 4}

def fit(**extra):
    m = lgb.train({**base, **extra}, dtr, num_boost_round=5000, valid_sets=[dva],
                  callbacks=[lgb.early_stopping(50, verbose=False)])
    return m.best_iteration, m.best_score["valid_0"]["binary_logloss"], \
        log_loss(ytr, m.predict(Xtr, num_iteration=m.best_iteration))

print("learning_rate  best_iter  valid_logloss  train_logloss")
for lr in [0.3, 0.1, 0.03, 0.01]:
    it, va, tr = fit(learning_rate=lr, num_leaves=31)
    print(f"{lr:13.2f} {it:10d} {va:14.4f} {tr:14.4f}")

print("\nnum_leaves  min_data_in_leaf  best_iter  valid_logloss  train_logloss")
for nl in [7, 31, 255]:
    for mdl in [20, 200]:
        it, va, tr = fit(learning_rate=0.05, num_leaves=nl, min_data_in_leaf=mdl)
        print(f"{nl:10d} {mdl:17d} {it:10d} {va:14.4f} {tr:14.4f}")

print("\nregularisation (lr 0.05, 31 leaves)      best_iter  valid_logloss")
for label, extra in [("none", {}), ("bagging_fraction 0.7, freq 1", {"bagging_fraction": 0.7, "bagging_freq": 1}),
                     ("feature_fraction 0.5", {"feature_fraction": 0.5}), ("lambda_l2 10", {"lambda_l2": 10.0}),
                     ("min_gain_to_split 1", {"min_gain_to_split": 1.0})]:
    it, va, _ = fit(learning_rate=0.05, num_leaves=31, **extra)
    print(f"{label:40s} {it:10d} {va:14.4f}")
```

```text
learning_rate  best_iter  valid_logloss  train_logloss
         0.30         21         0.1104         0.0642
         0.10        146         0.0935         0.0347
         0.03        679         0.0916         0.0252
         0.01       1606         0.0930         0.0340

num_leaves  min_data_in_leaf  best_iter  valid_logloss  train_logloss
         7                20       1934         0.0977         0.0347
         7               200       1596         0.0985         0.0463
        31                20        280         0.0928         0.0365
        31               200        302         0.0926         0.0398
       255                20         75         0.0941         0.0155
       255               200        117         0.0920         0.0312

regularisation (lr 0.05, 31 leaves)      best_iter  valid_logloss
none                                            280         0.0928
bagging_fraction 0.7, freq 1                    327         0.0920
feature_fraction 0.5                            426         0.0947
lambda_l2 10                                    536         0.0914
min_gain_to_split 1                             250         0.0930
```

**Learning rate and number of trees trade off almost one-for-one.** Halving $\eta$ roughly doubles the number of trees early stopping selects (21, 146, 679, 1606) because each tree contributes half the step. Validation loss improves from 0.3 to 0.03 and then stops improving (0.01 is slightly worse here, within noise, and costs 2.4x the trees). The rule "lower $\eta$ is always better" holds only until the ensemble is long enough; after that it costs training and inference time for nothing. Choose the smallest $\eta$ whose tree count you can afford to serve.

**Leaves and the leaf-size floor shape the same capacity.** With 7 leaves the trees are too weak and need 1,900 of them to reach a worse optimum; with 255 leaves each tree nearly memorizes (train loss 0.0155) and early stopping cuts the ensemble at 75 trees. Raising `min_data_in_leaf` to 200 does little at 31 leaves but rescues the 255-leaf setting (0.0941 to 0.0920), because it forbids the tiny leaves that leaf-wise growth would otherwise create deep in the tree. The LightGBM tuning guide's advice is exactly this: tune `num_leaves` and `min_data_in_leaf` together, and set `num_leaves` well below $2^{\text{max\_depth}}$.

**Depth-wise and leaf-wise at equal leaf budget are different models.** Trained with XGBoost `hist` for 300 rounds at $\eta = 0.1$, `max_depth = 4` (16 leaves, depth-wise) reached validation log-loss 0.1002 while `max_leaves = 16` with `grow_policy = lossguide` reached 0.0967: the leaf-wise tree spends its 16 leaves where the gain is instead of on a balanced grid. The flip side is deeper, narrower trees that overfit sooner on small data.

**Regularization moves the early-stopping point.** Every regularizer that weakens individual trees (`lambda_l2`, row subsampling) lets early stopping run longer (280 to 536 trees for `lambda_l2 = 10`) and ends at a slightly better optimum; `feature_fraction = 0.5` hurt here because only 12 of 40 features are informative and a split search that sees half the features often sees none of the good ones. `min_gain_to_split` is mostly a speed knob. None of these effects is large on this synthetic problem, which is itself the lesson: on reasonable data the big levers are the learning-rate/tree-count pair and the tree capacity pair, and the regularizers are second-order corrections.

### 6.3 Tuning in Practice

1. **Fix the validation protocol first.** A temporal split for anything that will be used on future data (the row's timestamp decides the fold, never a random shuffle), with the same label-maturity and point-in-time feature rules as production. A GBM tuned on a leaky split is confidently wrong.
2. **Always use early stopping** on that validation set, with the metric you will be judged on, and set `n_estimators` to a large ceiling. Record `best_iteration` and slice the model to it at prediction time (the native XGBoost `predict` uses *all* trees unless given `iteration_range`; the scikit-learn wrappers use the best iteration automatically).
3. **Order of knobs.** Learning rate 0.05 to 0.1 for exploration; then `num_leaves` (or `max_depth`) with `min_data_in_leaf` (or `min_child_weight`); then `lambda`, row subsampling (0.7 to 0.9 with `bagging_freq = 1` in LightGBM), and column subsampling; then lower the learning rate for the final fit. Treat `gamma`, `alpha`, `max_bin`, and the categorical smoothing parameters as last-resort knobs.
4. **Search method.** Random search or Bayesian optimization (Optuna is the common choice; both LightGBM's and XGBoost's documentation point to it) over log-uniform ranges beats grid search, because the loss surface is smooth in $\log \eta$ and $\log \lambda$ and only two or three dimensions matter. Thirty to fifty trials usually saturate.
5. **Failure signatures.** Train loss far below validation loss with early stopping at a few dozen trees: trees too big or leaf floor too low. Validation loss that keeps improving at the tree ceiling: raise the ceiling or the learning rate. Validation metric noisy from trial to trial: the validation set is too small for the positive rate (a 5% positive rate on 20,000 rows is 1,000 positives; the log-loss standard error is visible in the third decimal of the tables above). Metric collapsing after a retrain on new data with the same parameters: look for a feature whose null rate or distribution changed before touching hyperparameters.
6. **Class imbalance.** `scale_pos_weight` multiplies the gradient and hessian of positives, which improves ranking metrics and destroys calibration; prefer leaving it at 1 and setting thresholds on calibrated scores, or recalibrate afterwards.

---

## 7. Variants and Implementations

### 7.1 Lineage: AdaBoost, Friedman's GBM, and Random Forests as the Contrast

```mermaid
flowchart TD
    A["AdaBoost (Freund & Schapire 1997): reweight misclassified rows, add weak classifiers with weighted votes"] --> B["Boosting as gradient descent in function space (Mason et al. 1999; Friedman 2001): any differentiable loss, fit trees to pseudo-residuals, line search per leaf"]
    B --> C["Stochastic gradient boosting (Friedman 2002): row subsampling per tree"]
    C --> D["Second-order boosting with regularized objective (Chen & Guestrin 2016, XGBoost): Newton leaf values, gain formula, sparsity-aware splits, quantile sketch"]
    D --> E["LightGBM (Ke et al. 2017): histograms, leaf-wise growth, GOSS, EFB, native categoricals"]
    D --> F["CatBoost (Prokhorenkova et al. 2018): ordered target statistics, ordered boosting, oblivious trees"]
    E --> G["scikit-learn HistGradientBoosting (2019): LightGBM's design in a scikit-learn API"]
    D --> H["YDF / TensorFlow Decision Forests (Google, KDD 2023): C++ library, protobuf models, TF and Go serving"]
    RF["Random forests (Breiman 2001): bootstrap + random feature subsets, deep trees averaged"] -. "same model class, opposite training" .-> D
```

AdaBoost trained classifiers on a reweighted dataset: rows the current ensemble misclassified got higher weight, and the next weak learner was fit to the reweighted sample. Friedman (and independently Mason, Baxter, Bartlett, and Frean) showed that this is gradient descent on the exponential loss in function space, and that replacing the exponential loss with any differentiable loss gives a general algorithm, with regression trees as the natural weak learner because they fit pseudo-residuals directly. Friedman's 2002 addition of row subsampling per tree ("stochastic gradient boosting") gave both a speedup and a regularizer. Every later system is an engineering of that algorithm: second-order leaf values and an explicit regularized objective (XGBoost), histogram-based split finding at scale (LightGBM, then everyone), and specific answers to categorical features (CatBoost, LightGBM).

Random forests sit beside this lineage, not in it. They too sum trees, and Breiman's two randomizations (bootstrap rows, random feature subsets per split) are now standard boosting knobs (`subsample`, `colsample_bynode`), but the trees are trained independently and averaged, which is why both XGBoost (`num_parallel_tree`, `eta = 1`) and LightGBM (`boosting = rf`) can train a random forest with the same code path.

### 7.2 XGBoost

XGBoost's contributions, beyond popularizing the second-order formulation:

- **Three tree methods.** `exact` scans sorted feature values (pre-sorted CSC blocks); `approx` re-sketches split candidates per tree using a **weighted quantile sketch** with hessians as weights (the original paper's algorithm); `hist` bins once globally with user weights, like LightGBM, and is the default. `hist` supports `grow_policy = lossguide` with `max_leaves` for leaf-wise growth, categorical splits, external memory, distributed training, and GPU (`device = "cuda"`).
- **Sparsity-aware split finding.** Missing values and explicit sparse zeros are handled by learning a default direction per node; the paper reports a 50x speedup over a naive implementation on sparse data.
- **Categorical splits** since 1.5 (one-hot style) and 1.6 (partition-based): one-hot style (one category vs. the rest) below `max_cat_to_onehot`, partition-based (sorted by gradient statistics, Fisher's result) above it, with `max_cat_threshold` capping the partition size. Since 3.1 the category encodings are stored in the model.
- **Systems work.** Cache-aware prefetching of gradient statistics during the scan, block compression and sharding for out-of-core training, and a thread-safe, in-place prediction path (`inplace_predict`) that skips `DMatrix` construction.
- **Extras.** A linear booster (`gblinear`, coordinate descent on a linear model with the same objective interface, deprecated since 3.3), DART dropout (the separate `dart` booster is now an alias; the dropout parameters apply to `gbtree`), boosted random forests (`num_parallel_tree`), vector leaves for multi-output (`multi_strategy = multi_output_tree`), custom objectives and metrics, monotonic and interaction constraints, and the JSON/UBJSON model format.

### 7.3 LightGBM

LightGBM's paper set out to make boosting fast on large $n$ and large $d$ without losing accuracy, with two sampling ideas and two structural choices:

- **Histograms and leaf-wise growth**: histogram subtraction, `uint8` bins, and a best-first leaf queue under a `num_leaves` budget. These are now the default design everywhere, but LightGBM made them the default first.
- **GOSS (Gradient-based One-Side Sampling).** Rows with large gradients are the under-fit ones and matter most for the gain estimate. GOSS keeps the top $a \times 100\%$ rows by $|g_i|$, samples $b \times 100\%$ of the remaining rows uniformly, and multiplies the sampled small-gradient rows' $g$ and $h$ by $(1 - a) / b$ when building histograms, so that the histogram remains an unbiased estimate of the full one. With $a = 0.2$, $b = 0.1$ (the defaults `top_rate`, `other_rate`) each tree sees 30% of the rows. Enabled with `data_sample_strategy = goss`. XGBoost's `sampling_method = gradient_based` is a related idea with a different rule: it samples rows with probability proportional to $\sqrt{g^2 + \lambda h^2}$, which is CatBoost's default `MVS` bootstrap as well. The paper proves the gain estimate's error shrinks with $n$ and reports that GOSS plus EFB speed up training by up to 20x with almost no accuracy loss.
- **EFB (Exclusive Feature Bundling).** In sparse, high-dimensional data (one-hot encodings, bag-of-words) many features are never non-zero on the same row. Such mutually exclusive features can share one histogram: offset the bins of the second feature by the number of bins of the first, and a single `uint8` column encodes both without collision. Finding the optimal bundling is graph colouring (NP-hard); a greedy pass with a small tolerance for conflicts is used. Histogram cost drops from $O(n \cdot d)$ to $O(n \cdot \text{bundles})$. Enabled by default (`enable_bundle`).
- **Native categorical splits** via the sorted-histogram partition with regularizers (`cat_smooth`, `cat_l2`, `min_data_per_group`, `max_cat_threshold`) and one-vs-rest below `max_cat_to_onehot`.
- **Distributed learning** with feature-, data-, and voting-parallel tree learners using collective communication (all-reduce, reduce-scatter), GPU training, and the text model format with its compile-friendly layout (lleaves).

### 7.4 CatBoost

CatBoost (Yandex) attacks two sources of **target leakage** that the other libraries accept, and pairs them with a different tree shape:

- **Ordered target statistics.** The natural encoding of a category is the mean target of rows that carry it (a target statistic). Computed on the full training set it leaks the row's own label into its feature (a category seen once gets its own label as the encoding). CatBoost instead draws a random permutation $\sigma$ of the rows and encodes row $i$ using only the rows that precede it in $\sigma$:

$$\hat x_i = \frac{\sum_{j:\, \sigma(j) < \sigma(i)} \mathbb{1}[x_j = x_i]\, y_j + a\, p}{\sum_{j:\, \sigma(j) < \sigma(i)} \mathbb{1}[x_j = x_i] + a}$$

with prior $p$ and strength $a$. From the CatBoost documentation's example, with $a = 1$ and $p = 0.05$, four rows of category "rock" in permutation order with labels $0, 1, 1, 0$ get the encodings $0.05 / 1 = 0.05$, then $(0 + 0.05)/2 = 0.025$, then $(1 + 0.05)/3 = 0.35$, then $(2 + 0.05)/4 = 0.5125$. Each row's encoding depends only on its predecessors, so it behaves like an online estimate and cannot use its own label. Several permutations are used across iterations to reduce the variance this introduces. CatBoost also builds **feature combinations** greedily (category pairs and triples with their own statistics), which is how it captures interactions among categoricals without deep trees.

- **Ordered boosting.** A subtler leak: the gradient $g_i$ for row $i$ is computed from a model that was itself trained on row $i$, so the gradient is biased toward the row's own label (the paper calls this prediction shift). Ordered boosting maintains, along a permutation, a sequence of models where the model used to compute row $i$'s gradient was trained only on rows preceding $i$. The exact scheme needs $n$ models; the implementation keeps $O(\log n)$ supporting models per permutation and shares tree structure across them. It is the default `boosting_type` on GPU for datasets of up to 50,000 rows (except multiclass), while on CPU the default is `Plain`, the classic algorithm; `Ordered` is the setting to try on small, noisy data, where its variance reduction is most visible.
- **Oblivious (symmetric) trees**: one split per level, $2^d$ leaves indexed by bits, which regularizes (each split must be good for the whole level) and makes CPU inference very fast. Non-symmetric `Depthwise` and `Lossguide` policies are available.
- Practicalities: automatic learning-rate selection, built-in overfitting detector, GPU training that is competitive on large data, text and embedding features, and the FlatBuffers `.cbm` format with C++/Python/CoreML/ONNX exporters.

### 7.5 scikit-learn HistGradientBoosting and YDF

**scikit-learn** has two implementations. `GradientBoostingClassifier` / `Regressor` is Friedman's original algorithm on exact splits, fine below ten thousand rows and slow above. `HistGradientBoostingClassifier` / `Regressor` (0.21, 2019) is an explicit re-implementation of LightGBM's design: 255 quantile bins, gradient histograms with subtraction, leaf-wise growth under `max_leaf_nodes`, Newton leaf values with `l2_regularization`, native missing values (default direction learned per split, or the larger child if never missing), native categoricals via the sorted-histogram partition, sample weights, monotonic and interaction constraints, and early stopping on by default above 10,000 rows. It lacks $\gamma$, L1, row subsampling, GPU, and a model format (pickle only); per-split column subsampling arrived in 1.4 as `max_features`, and it is the right choice when the model must live inside a scikit-learn `Pipeline` with its transformers, cross-validation, and calibration wrappers.

**YDF (Yggdrasil Decision Forests)** is Google's open-source C++ decision-forest library (Guillame-Bert et al., KDD 2023) and the engine under TensorFlow Decision Forests; the same code trains random forests, gradient boosted trees, CART, and isolation forests. What is different about it from the learner's point of view:

- Training is driven by a **DataSpec** that it infers from the DataFrame: column types (numerical, categorical with a vocabulary, categorical-set, boolean), so string columns need no encoding and missing values need no sentinel.
- Growth is depth-wise (`LOCAL`) by default with `max_depth = 6`, or best-first global with a node budget; `use_hessian_gain` switches from first-order gains with Newton leaf values to the full second-order gain; `sampling_method` offers random subsampling, GOSS, and SelGB; `split_axis` offers **oblique splits** (`SPARSE_OBLIQUE`: linear combinations of a few features at a node), which the other libraries do not have.
- Early stopping is on by default with a 10% validation split (`validation_ratio`), evaluated every few trees with a look-ahead.
- The model is a directory of protocol buffers read by a C++ inference engine, a Go library, the TF-DF SavedModel wrapper, and the Python package, with `model.benchmark()`, `model.analyze()` (variable importance, partial dependence), and `model.describe()` built in.

Where it fits: when the serving stack is C++ or Go, when models must be TensorFlow SavedModels, or when the organization already standardizes on it; its accuracy and speed are in the same band as the other histogram-based libraries.

### 7.6 Other Variants: DART, Linear Leaves, Multi-Output, Ranking, Quantiles

- **DART (Dropouts meet Multiple Additive Regression Trees).** In a long boosted ensemble with a small learning rate, late trees matter little and early trees dominate (over-specialization). DART borrows dropout: in round $m$ a random subset $K$ of existing trees is dropped, the new tree is fit to the gradient of the ensemble *without* them, and then both the dropped trees and the new tree are rescaled so that the ensemble's output does not overshoot (in XGBoost's `tree` normalization with $k$ dropped trees, the new tree is scaled by $\eta / k$ and then the dropped trees and the new tree together by $k / (k + \eta)$, which is the paper's $k/(k+1)$ when $\eta = 1$). It regularizes well on some problems, costs training time (no prediction buffer can be reused), and makes early stopping noisy. Available in XGBoost (`rate_drop`, `skip_drop`, `sample_type`, `normalize_type` on the default tree booster), LightGBM (`boosting = dart`), and YDF (`dart_dropout`).
- **Linear trees** (LightGBM `linear_tree`; XGBoost's deprecated `gblinear` is a different thing, a linear model without trees). A leaf holds a small linear model over the numerical features on its path instead of a constant, so the ensemble can extrapolate within a leaf and needs fewer trees for smooth targets. Memory and training cost rise, and the leaf models need their own L2 (`linear_lambda`).
- **Multi-output.** Classic multiclass trains $K$ trees per round, one per class gradient. XGBoost 2.0 added **vector leaves** (`multi_strategy = multi_output_tree`): one tree per round whose leaves hold a $K$-vector, sharing structure across outputs; LightGBM and CatBoost (`MultiClass`, `MultiRMSE`) have their own multi-target objectives. Vector leaves cut model size and inference cost by $K$ and can help when outputs are correlated.
- **Learning to rank: LambdaMART.** Ranking metrics such as NDCG are not differentiable, so Burges's LambdaRank defines per-row pseudo-gradients from pairs: for a pair $(i, j)$ in the same query where $i$ should rank above $j$, $\lambda_{ij} = -\sigma / (1 + e^{\sigma (s_i - s_j)}) \cdot |\Delta \text{NDCG}_{ij}|$, and row $i$'s pseudo-gradient is the sum of its pairwise terms. Plugging these $\lambda_i$ and the matching second derivatives into the tree builder as $(g_i, h_i)$ gives LambdaMART, which won the 2010 Yahoo! Learning to Rank challenge and is `rank:ndcg` in XGBoost and `lambdarank` in LightGBM; CatBoost's counterparts are its own pairwise objectives (`PairLogit`, `YetiRank`). The only change to the training machinery is that $(g, h)$ are computed per query group rather than per row.
- **Quantile and distributional regression.** The pinball loss has zero second derivative, so the libraries either substitute a constant hessian and re-estimate each leaf's value as the empirical quantile of the residuals in it (LightGBM's `quantile`, scikit-learn's `quantile`) or use vector leaves to fit several quantiles at once (XGBoost's `reg:quantileerror`). Prediction intervals come from fitting the 5th and 95th percentiles. Beyond quantiles, NGBoost and CatBoost's `RMSEWithUncertainty` boost the parameters of a full predictive distribution.
- **Extremely randomized splits** (LightGBM `extra_trees`): evaluate one random threshold per feature instead of all bins; faster and more regularized, in the spirit of ExtraTrees.
- **Continued training.** All libraries accept an existing model as the starting point and append trees (`xgb_model=`, `init_model=`); combined with `base_margin` this is also how a GBM is stacked on top of another model's margin.

---

## 8. Persistence: What Gets Written to Disk

### 8.1 What a Model File Must Contain, and What It Must Not

A boosted model is fully determined by five things, and a model file is exactly a serialization of them:

```mermaid
flowchart LR
    subgraph file["model file"]
        T["trees: per tree, the node arrays (split feature, threshold or category set, children, default direction, leaf values)"]
        I["intercept: base_score / initial prediction, one per output"]
        O["objective and link: how to turn the margin into a prediction; num_class"]
        FN["feature schema: names, types, categorical vocabularies, bin borders if splits are on bins"]
        P["provenance: library version, training parameters (informational)"]
    end
    file --> S["any process with a compatible reader: Python, C++, Go, Java, ONNX Runtime"]
```

What a model file deliberately does **not** contain: the training data, the gradient histograms, the validation history, the Python callbacks or custom objective functions (they are code, not data), and the optimizer state. XGBoost's documentation draws a sharp line between **model** (trees + objective, stable and backward compatible across versions) and **memory snapshot** (everything needed to resume training, produced by `pickle`, unstable across versions). The line generalizes to every library: a pickled estimator is a snapshot of a Python object graph tied to one library version and one Python version, while the library's native format is a contract.

The sizes for the 3-tree depth-2 model from the prediction walk, saved every way the five libraries allow:

```python
# file: save_models.py
import json, os, pickle
import xgboost as xgb, lightgbm as lgb, ydf
from catboost import CatBoostClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from toy_data import make_merchants

X, y = make_merchants()
os.makedirs("models", exist_ok=True)

bst = xgb.train({"objective": "binary:logistic", "max_depth": 2, "eta": 0.3, "reg_lambda": 1.0,
                 "tree_method": "hist", "base_score": 0.5, "seed": 0}, xgb.DMatrix(X, y), 3)
bst.save_model("models/xgb.json"); bst.save_model("models/xgb.ubj")
pickle.dump(bst, open("models/xgb.pkl", "wb"))

booster = lgb.train({"objective": "binary", "num_leaves": 4, "max_depth": 2, "learning_rate": 0.3,
                     "min_data_in_leaf": 1, "lambda_l2": 1.0, "verbose": -1, "seed": 0,
                     "boost_from_average": False}, lgb.Dataset(X, y), 3)
booster.save_model("models/lgb.txt")

cb = CatBoostClassifier(iterations=3, depth=2, learning_rate=0.3, l2_leaf_reg=1.0, verbose=0,
                        random_seed=0, boosting_type="Plain", bootstrap_type="No").fit(X, y)
cb.save_model("models/cb.cbm"); cb.save_model("models/cb.json", format="json")

hgb = HistGradientBoostingClassifier(max_iter=3, max_depth=2, learning_rate=0.3, l2_regularization=1.0,
                                     min_samples_leaf=1, early_stopping=False, random_state=0).fit(X, y)
pickle.dump(hgb, open("models/hgb.pkl", "wb"))

train_df = X.assign(y=y)
ydf_model = ydf.GradientBoostedTreesLearner(label="y", num_trees=3, max_depth=3, shrinkage=0.3,
                                            l2_regularization=1.0, validation_ratio=0.0, min_examples=1,
                                            random_seed=0).train(train_df, verbose=0)
ydf_model.save("models/ydf_model")

for root, _, files in os.walk("models"):
    for f in sorted(files):
        p = os.path.join(root, f); print(f"{os.path.getsize(p):6d} bytes  {p}")

tree0 = json.load(open("models/xgb.json"))["learner"]["gradient_booster"]["model"]["trees"][0]
print({k: tree0[k] for k in ["split_indices", "split_conditions", "left_children", "right_children",
                              "default_left", "base_weights", "sum_hessian", "loss_changes"]})
print(open("models/xgb.ubj", "rb").read(48))
print(open("models/lgb.txt").read().split("Tree=1")[0][-760:])
cbj = json.load(open("models/cb.json"))
print(json.dumps(cbj["oblivious_trees"][0])); print(cbj["features_info"]["float_features"][0]); print(cbj["scale_and_bias"])
print(open("models/cb.cbm", "rb").read(8))
print(hgb._predictors[0][0].nodes.dtype.names); print(hgb._baseline_prediction)
print(ydf_model.get_tree(0).pretty(ydf_model.data_spec()))
```

```text
  7008 bytes  models/cb.cbm
 17375 bytes  models/cb.json
  8651 bytes  models/hgb.pkl
  4530 bytes  models/lgb.txt
  2818 bytes  models/xgb.json
 13034 bytes  models/xgb.pkl
  3627 bytes  models/xgb.ubj
   242 bytes  models/ydf_model/data_spec.pb
     0 bytes  models/ydf_model/done
   152 bytes  models/ydf_model/gradient_boosted_trees_header.pb
   291 bytes  models/ydf_model/header.pb
  1287 bytes  models/ydf_model/nodes-00000-of-00001
```

(The rest of the output is quoted in the subsections below. YDF's `header.pb` carries a training timestamp and a map of variable importances whose serialization order varies, so its size differs by a byte between runs.) Three trees of seven nodes are a few hundred bytes of real information; everything above that is schema, provenance, and parameters. For a production model of 1,000 trees with 63 leaves each, expect roughly 125,000 nodes; at the 57 bytes per node measured for LightGBM's text format in this chapter that is about 7 MB of text, and roughly half that in a binary format.

### 8.2 XGBoost JSON and UBJSON

Since 1.0 XGBoost's model format is a JSON document; since 2.1 the default on-disk encoding is **UBJSON** (Universal Binary JSON), the same document with binary scalars; the old proprietary binary format was removed in 3.1. The file extension selects the encoding: `.json` or `.ubj`. The document for the 3-tree model, with the tree arrays collapsed:

```text
{
  "learner": {
    "attributes": {},
    "feature_names": ["age", "ratio", "uploads_7d", "verified"],
    "feature_types": ["float", "float", "float", "float"],
    "gradient_booster": {
      "name": "gbtree",
      "model": {
        "gbtree_model_param": {"num_parallel_tree": "1", "num_trees": "3"},
        "iteration_indptr": [0, 1, 2, 3],          <- tree ids per boosting round (K per round for multiclass)
        "tree_info": [0, 0, 0],                    <- class/output id of each tree
        "cats": {"enc": [], "feature_segments": [], "sorted_idx": []},   <- categorical vocabularies (3.1+)
        "trees": [ {...}, {...}, {...} ]
      }
    },
    "learner_model_param": {"base_score": "[5E-1]", "boost_from_average": "0",
                            "num_class": "0", "num_feature": "4", "num_target": "1"},
    "objective": {"name": "binary:logistic", "reg_loss_param": {"scale_pos_weight": "1"}}
  },
  "version": [3, 4, 1]
}
```

and tree 0 in full, which is the node table shown earlier serialized column by column:

```text
"split_indices":    [0, 1, 0, 0, 0, 0, 0]
"split_conditions": [69.0, 0.6568636, 990.0, 0.06666667, -0.32307696, -0.558177, -0.15]
"left_children":    [1, 3, 5, -1, -1, -1, -1]
"right_children":   [2, 4, 6, -1, -1, -1, -1]
"parents":          [2147483647, 0, 0, 1, 1, 2, 2]        <- root's parent is INT_MAX
"default_left":     [0, 0, 1, 0, 0, 0, 0]
"split_type":       [0, 0, 0, 0, 0, 0, 0]                 <- 0 numerical, 1 categorical
"categories": [], "categories_nodes": [], "categories_segments": [], "categories_sizes": []
"base_weights":     [-1.7920792, -0.83870965, -1.8514589, 0.06666667, -0.32307696, -0.558177, -0.15]
"sum_hessian":      [100.0, 6.75, 93.25, 1.25, 5.5, 92.25, 1.0]
"loss_changes":     [4.164856, 2.1979594, 0.23275757, 0.0, 0.0, 0.0, 0.0]
"tree_param":       {"num_deleted": "0", "num_feature": "4", "num_nodes": "7", "size_leaf_vector": "1"}
```

Reading a prediction out of the raw arrays, for the traced row (age 897, ratio 0.638): node 0 has `split_indices[0] = 0` (age), `split_conditions[0] = 69`; $897 < 69$ is false so go to `right_children[0] = 2`; node 2 tests age $< 990$, true, go to `left_children[2] = 5`; `left_children[5] = -1` so node 5 is a leaf and its value is `split_conditions[5] = -0.558177`. Had `age` been missing, `default_left[0] = 0` sends it right at the root and `default_left[2] = 1` sends it left at node 2, reaching the same leaf.

Three details of the schema matter in practice:

- **Scalars are strings.** `base_score`, `num_trees`, and the parameters are stored as strings (`"[5E-1]"`), a choice made to keep the schema locale- and precision-stable. `base_score` is a list because since 3.1 the intercept is vector-valued (one per target or class).
- **Everything needed to reproduce `predict` is there, and nothing else.** `sum_hessian` and `loss_changes` are the `cover` and `gain` statistics used for feature importance and SHAP; they are not needed for prediction. Training parameters (`eta`, `max_depth`, ...) are *not* in the model; `booster.save_config()` exports them separately as a second JSON document.
- **The categorical encoding is in the model.** With the `cats` block, a model trained on a pandas DataFrame with `category` columns can re-code the same string categories at prediction time.

UBJSON is the same tree of keys and values with type-tagged binary scalars. The first 48 bytes of `xgb.ubj`:

```text
offset  bytes                                        meaning
0       7b                                           '{'  object start
1       4c 00 00 00 00 00 00 00 07                   'L' int64 key length = 7
10      6c 65 61 72 6e 65 72                         "learner"
17      7b                                           '{'  nested object
18      4c 00 00 00 00 00 00 00 0a  "attributes" 7b 7d   key, empty object
...
```

Every key is a length-prefixed string and every number is a fixed-width binary value (`d` float32, `D` float64, `l` int32, `L` int64), with arrays carrying a type and count header. For the toy model UBJSON is *larger* than JSON (3,627 vs 2,818 bytes) because an 8-byte length prefix per key costs more than the digits it saves; for a real model the float arrays dominate, and UBJSON is both smaller and much faster to parse because no decimal conversion happens. The pickle (13,034 bytes) is the UBJSON document wrapped in Python object state and is the format to avoid for anything that outlives one library version.

### 8.3 LightGBM Text Model

LightGBM writes a plain-text file with a header, one block per tree, and a trailer of parameters. The header and tree 0 of the toy model:

```text
tree
version=v4
num_class=1
num_tree_per_iteration=1
label_index=0
max_feature_idx=3
objective=binary sigmoid:1
feature_names=age ratio uploads_7d verified
feature_infos=[4:999] [0.13714039612586537:1.584232392532972] [0:12] [0:1]
tree_sizes=500 555 556

Tree=0
num_leaves=4
num_cat=0
split_feature=0 0 1
split_gain=4.50774 2.91903 2.37647
threshold=61.500000000000007 997.00000000000011 0.94669561015268633
decision_type=8 10 2
left_child=2 -2 -1
right_child=1 -3 -4
leaf_value=-0.035294117647058823 -0.55862068965517242 0.12 -0.38823529411764696
leaf_weight=3.2499999999999991 93.25 0.249999999999999 3.25
leaf_count=13 373 1 13
internal_value=-0.537624 -0.555556 -0.24
internal_weight=100 93.5 6.5
internal_count=400 374 26
is_linear=0
shrinkage=0.3
```

Each `Tree=` block is the split-and-complement layout written out as space-separated arrays. The parts that need decoding:

- **`feature_infos`** records the observed range of every feature at training time (`[4:999]` for age). It is informational; LightGBM does not clip inputs.
- **`threshold`** values are the midpoints LightGBM chose, printed with 17 significant digits so that they round-trip exactly; the test at a node is `value <= threshold`.
- **`decision_type`** is a bit field per internal node: bit 0 (value 1) marks a categorical split, bit 1 (value 2) says missing values go left, and bits 2–3 hold the missing-value type (`0` none, `1` zero-as-missing, `2` NaN). So `8 = 0b1000` means "NaN is missing, default right", `10 = 0b1010` means "NaN is missing, default left", and `2 = 0b0010` means "no missing values were seen, default-left bit set"; with missing type `0` the default-left bit is inert, because a NaN is converted to $0$ and takes the ordinary `<=` test.
- **`left_child` / `right_child`**: non-negative entries index internal nodes, negative entries index leaves as `~leaf`, i.e. $-2 \to$ leaf 1, $-3 \to$ leaf 2.
- **`leaf_value`** is the leaf output with the learning rate already applied; **`leaf_weight`** is the leaf's hessian sum and **`leaf_count`** its row count. `internal_value` is the (shrunken) value the internal node would output as a leaf, used for `pred_contrib`.
- **`shrinkage`** is recorded per tree because it can change across iterations (continued training, DART).

Walking the same row through tree 0: node 0 `age <= 61.5` is false, `right_child[0] = 1`; node 1 `age <= 997` is true, `left_child[1] = -2`, so leaf 1, value $-0.5586$. The three leaf values for the row sum to the raw score $-1.1518$; `sigmoid:1` in the objective line says a sigmoid turns it into $0.2402$. (The tree differs from XGBoost's because of different histogram bin edges and because `boost_from_average=False` was set so that the intercept is zero, like XGBoost's `base_score=0.5`.)

The trailer repeats every training parameter inside `[name: value]` brackets, plus `feature_importances` (split counts). The whole file loads with `lgb.Booster(model_file=...)` and is also what lleaves compiles and what onnxmltools parses. Categorical splits add a `cat_boundaries` / `cat_threshold` pair of arrays holding bitsets of category ids per split. LightGBM also offers `model_to_string` and a JSON `dump_model()` with the same content in a nested form; the JSON dump is for inspection, not for reloading.

### 8.4 CatBoost, scikit-learn, and YDF Files

**CatBoost `.cbm`.** A FlatBuffers binary. The file starts with the magic `CBM1`, followed by a FlatBuffer of type `TModelCore` whose `ModelTrees` table holds, for the whole ensemble, flat arrays: `TreeSplits` (indices into a global list of split conditions), `TreeSizes` (the depth of each oblivious tree), `LeafValues` and `LeafWeights` (all leaves of all trees, $2^{d}$ per tree), the quantization `FloatFeatures` with their `Borders`, the categorical feature descriptors and their target-statistic (`Ctr`) tables, and `Scale` and `Bias`. The JSON export (`format="json"`) is the readable twin:

```text
"oblivious_trees": [
  {"splits": [{"float_feature_index": 2, "border": 5.5,  "split_index": 4, "split_type": "FloatFeature"},
              {"float_feature_index": 0, "border": 594,  "split_index": 0, "split_type": "FloatFeature"}],
   "leaf_values":  [-0.5108, -0.5234, -0.5222, -0.5455],
   "leaf_weights": [144, 90, 104, 62]},
  ...
]
"features_info": {"float_features": [
  {"feature_id": "age", "feature_index": 0, "flat_feature_index": 0,
   "borders": [594, 685], "has_nans": true, "nan_value_treatment": "AsFalse"}, ...]}
"scale_and_bias": [1, [0]]
```

Two things differ from the node-array formats. The model stores the **quantization borders** per feature (`age` was cut at 594 and 685), and a split refers to a border rather than carrying its own threshold; and NaN handling is per feature (`AsFalse`: a missing value makes every comparison on that feature false), not per node. Prediction is "for each tree, evaluate its $d$ border tests, assemble the bits, look up the leaf", then `scale * sum + bias`. CatBoost can also export the model as standalone C++ or Python source that applies it without the library, as CoreML, and as ONNX.

**scikit-learn `HistGradientBoosting`.** scikit-learn has no native model format; the estimator is persisted by `pickle` or `joblib` (8,651 bytes here) and is tied to the scikit-learn version that wrote it (loading across major versions warns and may fail). Inside the pickle, `_predictors` is a list of lists (one per iteration, one per class) of `TreePredictor` objects, each wrapping one structured NumPy array of nodes with the record dtype shown earlier, plus `_baseline_prediction` (the intercept, $-2.998 = \text{logit}(0.0475)$ here) and the `_BinMapper` with the bin edges. The documented route to a portable artifact is `skl2onnx`; the documented route to safety is to never unpickle a file from an untrusted source, since unpickling executes code.

**YDF.** A directory, not a file:

```text
header.pb                           AbstractModel header: model type, task, label, input features (protobuf)
data_spec.pb                        column names, types, vocabularies and statistics of the training data
gradient_boosted_trees_header.pb    num_trees, loss, initial_predictions, num_trees_per_iter, validation loss
nodes-00000-of-00001                the trees: Node protobufs, depth-first, in sharded record files
done                                empty marker written last, so a partially written model is detectable
```

Every piece is a protocol buffer message, so the model can be read by the C++ and Go serving libraries, by TensorFlow Decision Forests inside a TensorFlow SavedModel, and by any language with the generated proto classes. A `Node` carries its condition (attribute id and a `oneof` of condition kinds: threshold, category set, boolean, oblique projection), an `na_value` bit for how missing values evaluate, and for a leaf the output value plus the training distribution. YDF's tree printer renders tree 0 of the toy model with its "greater-or-equal, positive branch first" convention:

```text
'age' >= 61.5 [score=0.0034179 missing=True]
    ├─(pos)─ 'age' >= 997 [score=0.0025117 missing=False]
    │        ├─(pos)─ value=0.27338 sd=0.00015121
    │        └─(neg)─ value=-0.11274 sd=0.16918
    └─(neg)─ 'age' >= 59 [score=0.044502 missing=True]
             ├─(pos)─ value=0.52408 sd=0.00015121
             └─(neg)─ value=0.55517 sd=0.40612
```

`missing=True` on the root means a missing `age` takes the positive branch.

### 8.5 Portable and Serving Formats: ONNX, PMML, Compiled Trees

The native formats above are each readable by one library (and by tools written against that library's format). Three kinds of portable representation exist.

**ONNX** has a tree-ensemble operator family in the `ai.onnx.ml` domain: `TreeEnsembleClassifier` and `TreeEnsembleRegressor` (and a unified `TreeEnsemble` op in recent opsets). onnxmltools converts XGBoost, LightGBM, and CatBoost models; skl2onnx converts scikit-learn; the result runs in ONNX Runtime from C++, C#, Java, or Python with no boosting library installed.

```python
# file: onnx_export.py
import numpy as np, lightgbm as lgb, onnx, onnxmltools, onnxruntime as ort
from onnxmltools.convert.common.data_types import FloatTensorType
from toy_data import make_merchants

X, y = make_merchants()
booster = lgb.train({"objective": "binary", "num_leaves": 4, "max_depth": 2, "learning_rate": 0.3,
                     "min_data_in_leaf": 1, "lambda_l2": 1.0, "verbose": -1, "seed": 0,
                     "boost_from_average": False}, lgb.Dataset(X, y), 3)
model = onnxmltools.convert_lightgbm(booster, initial_types=[("input", FloatTensorType([None, 4]))],
                                     target_opset=15)
onnxmltools.utils.save_model(model, "models/lgb.onnx")
g = onnx.load("models/lgb.onnx").graph
print([(n.op_type, n.domain) for n in g.node])
ens = [n for n in g.node if n.op_type == "TreeEnsembleClassifier"][0]
print([a.name for a in ens.attribute])
sess = ort.InferenceSession("models/lgb.onnx", providers=["CPUExecutionProvider"])
row = X.iloc[[3]].to_numpy(dtype=np.float32)
print("onnxruntime:", sess.run(None, {"input": row})[1], " lightgbm:", booster.predict(X.iloc[[3]]))
```

```text
[('TreeEnsembleClassifier', 'ai.onnx.ml'), ('Identity', ''), ('Identity', ''), ('Cast', ''), ('ZipMap', 'ai.onnx.ml')]
['class_ids', 'class_nodeids', 'class_treeids', 'class_weights', 'classlabels_int64s', 'nodes_falsenodeids', 'nodes_featureids', 'nodes_hitrates', 'nodes_missing_value_tracks_true', 'nodes_modes', 'nodes_nodeids', 'nodes_treeids', 'nodes_truenodeids', 'nodes_values', 'post_transform']
onnxruntime: [{0: 0.7598461508750916, 1: 0.24015384912490845}]  lightgbm: [0.24015384]
```

The operator's attributes are once again parallel node arrays, flattened across all trees: `nodes_treeids` and `nodes_nodeids` identify a node, `nodes_featureids` and `nodes_values` are the split, `nodes_modes` the comparison (`BRANCH_LEQ` for LightGBM's `<=`), `nodes_truenodeids` and `nodes_falsenodeids` the children, `nodes_missing_value_tracks_true` the default direction, and `class_weights` the leaf values with `post_transform` naming the inverse link. The 1,626-byte ONNX file predicts $0.24015$ for the row, identical to LightGBM. Two caveats: the ONNX ML operators compute in float32 by default, so predictions can differ from the library in the last digits, and the converters lag the libraries (categorical splits and newer objectives are the usual gaps), so pin `target_opset` and the converter version in the export job and re-run the golden-prediction check after any upgrade.

**PMML** (Predictive Model Markup Language) is the older XML interchange format, with a `MiningModel` of `TreeModel` segments; sklearn2pmml and JPMML convert and evaluate it, mostly in JVM shops. It is verbose (tens of MB for a real ensemble) and rarely chosen for new systems.

**Compiled trees.** Treelite reads XGBoost, LightGBM, and scikit-learn models into its own in-memory representation and ships a reference runtime (GTIL); its C code generator (one function per tree, thresholds as constants) was split into the companion TL2cgen package in Treelite 4. lleaves compiles LightGBM models to machine code via LLVM. The compiled artifact is a shared library with no dependency on the training framework, and it is how low-latency scorers typically embed a GBM in a C++ or Go service.

**Versioning and compatibility in practice.** Native model formats are forward compatible within a library (an older model loads in a newer library) but not the reverse. A serving fleet should pin the reader version and run a golden-prediction check at deploy time: score a fixed batch of rows with the training-side library and with the serving-side reader, and compare margins to a tolerance, because format conversions, float32 truncation, and categorical re-encoding are each capable of silently changing a few predictions.

---

## 9. Interpretability

### 9.1 Feature Importance and Its Biases

Every library prints a per-feature importance after training, and every definition of it has a bias worth knowing.

- **Split count** (`weight` in XGBoost, LightGBM's default `importance_type="split"`): how many splits use the feature. Favours high-cardinality numeric features, which offer many candidate thresholds and get picked often for small gains.
- **Gain** (`gain` / `total_gain`): the sum of the gain of every split that uses the feature. Favours whatever was split on first, near the root, where gains are largest; correlated features share the credit arbitrarily, since once one is used the other brings no gain.
- **Cover** (`cover` / `total_cover`): the sum of hessians of the rows affected by the feature's splits. Favours features used near the root, regardless of how much they helped.
- **Permutation importance**: shuffle one feature in the validation set and measure the metric drop. Model-agnostic, defined on held-out data, and the only one of the four that measures what the feature contributes to *predictions* rather than to *training*. It overstates correlated features (shuffling one creates unrealistic rows) and costs one prediction pass per feature.

All of these describe the model, not the world: a feature can be important to a model because it leaks the label or proxies a confounder. For enforcement decisions and appeals what is needed is a per-prediction attribution that is consistent across models, and that is what SHAP provides.

### 9.2 SHAP and TreeSHAP Worked by Hand

**Shapley values** come from cooperative game theory: for a game that assigns a payout $v(S)$ to every coalition $S$ of players, player $i$'s Shapley value is its average marginal contribution over all orderings in which the coalition could be assembled,

$$\phi_i = \sum_{S \subseteq N \setminus \{i\}} \frac{|S|!\,(|N| - |S| - 1)!}{|N|!} \big[ v(S \cup \{i\}) - v(S) \big] .$$

It is the unique attribution satisfying efficiency ($\sum_i \phi_i = v(N) - v(\emptyset)$), symmetry, dummy, and additivity. **SHAP** applies it to a model with the features as players and $v(S) = E[f(x) \mid x_S]$, the expected model output when only the features in $S$ are set to their values in the row being explained. The contributions for a row then sum to its margin minus the average margin, which is exactly what `pred_contribs` returned in the prediction walk.

Computing $v(S)$ exactly is the hard part. For trees, Lundberg's **TreeSHAP** (2018, 2020) defines $E[f(x) \mid x_S]$ by walking the tree: at a split on a feature in $S$ follow the row's branch; at a split on a feature not in $S$ follow *both* branches and average their outputs weighted by the training cover of each child. This is the `tree_path_dependent` convention and uses the `sum_hessian` / `leaf_count` statistics stored in the model, which is why they are in the file. Computed naively it is exponential in the number of features; TreeSHAP's algorithm tracks, for each path, how many feature subsets would take it and computes all $\phi_i$ in polynomial time (XGBoost uses the Quadrature-TreeSHAP variant of Wettenstein, Mitchell, and Yu since 3.3; LightGBM 4.7, used here, still runs the classic algorithm, and has merged the same variant on its development branch).

**Worked example.** A single depth-2 tree over `age` and `ratio`, with leaf values (margins) and training covers:

```text
                      ratio < 0.6 ?            cover 100
                   yes /          \ no
           age < 30 ?              age < 100 ?
          cover 40                  cover 60
        yes /   \ no              yes /   \ no
        1.2      0.4             -0.3     -1.0
      cover 25  cover 15       cover 20  cover 40
```

Explain the row $x = (\text{age} = 10, \text{ratio} = 0.4)$, which lands in the leaf with value $1.2$. First the four coalition values:

- $v(\emptyset)$: no feature known, so average everything by cover: left subtree $= (25 \times 1.2 + 15 \times 0.4)/40 = 0.9$; right subtree $= (20 \times (-0.3) + 40 \times (-1.0))/60 = -0.7667$; root $= (40 \times 0.9 + 60 \times (-0.7667))/100 = -0.1$.
- $v(\{\text{age}\})$: at the root `ratio` is unknown, take both branches; in the left subtree `age < 30` is true, output $1.2$; in the right subtree `age < 100` is true, output $-0.3$; weighted: $(40 \times 1.2 + 60 \times (-0.3))/100 = 0.3$.
- $v(\{\text{ratio}\})$: `ratio < 0.6` is true, go left; `age` unknown, average the left leaves by cover: $0.9$.
- $v(\{\text{age}, \text{ratio}\})$: the row's own leaf, $1.2$.

With two players each ordering has weight $\tfrac12$:

$$\phi_{\text{age}} = \tfrac12 \big[ v(\{\text{age}\}) - v(\emptyset) \big] + \tfrac12 \big[ v(\{\text{age},\text{ratio}\}) - v(\{\text{ratio}\}) \big] = \tfrac12 (0.3 + 0.1) + \tfrac12 (1.2 - 0.9) = 0.35$$

$$\phi_{\text{ratio}} = \tfrac12 \big[ v(\{\text{ratio}\}) - v(\emptyset) \big] + \tfrac12 \big[ v(\{\text{age},\text{ratio}\}) - v(\{\text{age}\}) \big] = \tfrac12 (0.9 + 0.1) + \tfrac12 (1.2 - 0.3) = 0.95$$

Check efficiency: $-0.1 + 0.35 + 0.95 = 1.2$, the leaf value. The script computes the same thing by brute force, then builds the identical tree as an XGBoost model and asks the library:

```python
# file: shap_by_hand.py
import itertools, json, math, os, tempfile
import numpy as np, xgboost as xgb, shap

# A depth-2 tree: root tests ratio < 0.6; left child tests age < 30; right child tests age < 100.
# Leaves hold margins; cover is the number of training rows that reached each node.
split = {0: ("ratio", 0.6), 1: ("age", 30.0), 2: ("age", 100.0)}
children = {0: (1, 2), 1: (3, 4), 2: (5, 6)}
leaf = {3: 1.2, 4: 0.4, 5: -0.3, 6: -1.0}
cover = {0: 100, 1: 40, 2: 60, 3: 25, 4: 15, 5: 20, 6: 40}
feat = {"age": 0, "ratio": 1}

def expect(node, x, S):
    """Expected tree output when only the features in S are known; unknown features
    follow both branches, weighted by training cover (the 'tree_path_dependent' convention)."""
    if node in leaf:
        return leaf[node]
    f, thr = split[node]; l, r = children[node]
    if f in S:
        return expect(l if x[feat[f]] < thr else r, x, S)
    return (cover[l] * expect(l, x, S) + cover[r] * expect(r, x, S)) / (cover[l] + cover[r])

def shapley(x):
    n, phi = len(feat), {}
    for f in feat:
        others = [g for g in feat if g != f]
        phi[f] = sum(math.factorial(len(S)) * math.factorial(n - len(S) - 1) / math.factorial(n)
                     * (expect(0, x, set(S) | {f}) - expect(0, x, set(S)))
                     for k in range(n) for S in itertools.combinations(others, k))
    return phi

x = np.array([10.0, 0.4])
for S in [set(), {"age"}, {"ratio"}, {"age", "ratio"}]:
    print(f"E[f | {sorted(S)}] = {expect(0, x, S):.4f}")
print("phi:", shapley(x), " base:", expect(0, x, set()))

# The same tree as an XGBoost model, to compare with the library's TreeSHAP.
model = {"learner": {"attributes": {}, "feature_names": ["age", "ratio"], "feature_types": ["float", "float"],
  "gradient_booster": {"name": "gbtree", "model": {"gbtree_model_param": {"num_parallel_tree": "1", "num_trees": "1"},
    "iteration_indptr": [0, 1], "tree_info": [0], "trees": [{
      "id": 0, "tree_param": {"num_deleted": "0", "num_feature": "2", "num_nodes": "7", "size_leaf_vector": "1"},
      "split_indices": [1, 0, 0, 0, 0, 0, 0], "split_conditions": [0.6, 30.0, 100.0, 1.2, 0.4, -0.3, -1.0],
      "left_children": [1, 3, 5, -1, -1, -1, -1], "right_children": [2, 4, 6, -1, -1, -1, -1],
      "parents": [2147483647, 0, 0, 1, 1, 2, 2], "default_left": [1, 1, 1, 0, 0, 0, 0],
      "base_weights": [0.0, 0.0, 0.0, 1.2, 0.4, -0.3, -1.0], "sum_hessian": [100.0, 40.0, 60.0, 25.0, 15.0, 20.0, 40.0],
      "loss_changes": [0.0] * 7, "split_type": [0] * 7,
      "categories": [], "categories_nodes": [], "categories_segments": [], "categories_sizes": []}]}},
  "learner_model_param": {"base_score": "0", "boost_from_average": "0", "num_class": "0", "num_feature": "2", "num_target": "1"},
  "objective": {"name": "reg:squarederror", "reg_loss_param": {"scale_pos_weight": "1"}}}, "version": [3, 4, 1]}
path = os.path.join(tempfile.mkdtemp(), "tree.json"); json.dump(model, open(path, "w"))
bst = xgb.Booster(model_file=path)
d = xgb.DMatrix(x.reshape(1, -1), feature_names=["age", "ratio"])
print("xgboost pred_contribs [age, ratio, bias]:", bst.predict(d, pred_contribs=True))
print("shap.TreeExplainer:", shap.TreeExplainer(bst).shap_values(x.reshape(1, -1)))
```

```text
E[f | []] = -0.1000
E[f | ['age']] = 0.3000
E[f | ['ratio']] = 0.9000
E[f | ['age', 'ratio']] = 1.2000
phi: {'age': 0.35, 'ratio': 0.95}  base: -0.1
xgboost pred_contribs [age, ratio, bias]: [[ 0.35000002  0.95000005 -0.09999999]]
shap.TreeExplainer: [[0.35000002 0.95000005]]
```

For an ensemble, SHAP values are additive across trees, so the attribution of a 500-tree model is the sum of 500 single-tree attributions. The values are on the **margin scale** (log-odds for a classifier), which is the scale on which the model is additive; converting to probability contributions requires a further approximation. Used per row, SHAP values give the "top reasons" shown to a reviewer or returned in an appeal; aggregated over a dataset (mean absolute value per feature) they give a global importance that does not have the split-count and gain biases of 9.1; plotted against the feature value they show the shape of the model's response, which is where you spot a feature that the model uses in a non-monotone way it should not.

The main limitation of the path-dependent convention is that it averages over the training distribution *as encoded by the tree's covers*, so correlated features receive attributions that depend on which of them the trees happened to split on. The `interventional` alternative (`feature_perturbation="interventional"` with a background dataset) breaks the dependence by replacing unknown features with background values, at a cost proportional to the background size.

### 9.3 Monotonic and Interaction Constraints

A **monotonic constraint** declares that the margin must be non-decreasing (or non-increasing) in a feature. XGBoost, LightGBM, CatBoost, scikit-learn, and YDF all support it, and the implementation is a change to split search: when a split on a constrained feature is evaluated, the two children's Newton weights are computed and the split is rejected if they violate the declared direction ($w_L \le w_R$ for increasing); once accepted, each child inherits a bound from the split (in XGBoost the midpoint of the two child weights: an upper bound for the left child and a lower bound for the right child under an increasing constraint), and every leaf value deeper in the subtree is clipped to its inherited $[L, U]$ interval, so that no deeper split can reverse the order. The cost is a small loss of fit, usually a fraction of a percent of the metric.

```python
# file: monotone.py
import numpy as np, pandas as pd, xgboost as xgb
from toy_data import make_merchants

X, y = make_merchants()
d = xgb.DMatrix(X, y)
free = xgb.train({"objective": "binary:logistic", "max_depth": 3, "eta": 0.1, "seed": 0}, d, 100)
# risk must not increase with age (-1) and must not decrease with uploads_7d (+1)
mono = xgb.train({"objective": "binary:logistic", "max_depth": 3, "eta": 0.1, "seed": 0,
                  "monotone_constraints": "(-1,0,1,0)"}, d, 100)
grid = pd.DataFrame([X.iloc[0]] * 60)          # one merchant, age swept from 1 to 999
grid["age"] = np.linspace(1, 999, 60)
for name, m in [("unconstrained", free), ("constrained", mono)]:
    margin = m.predict(xgb.DMatrix(grid), output_margin=True)
    print(f"{name:14s} non-increasing in age: {bool(np.all(np.diff(margin) <= 1e-9))}")
```

```text
unconstrained  non-increasing in age: False
constrained    non-increasing in age: True
```

The unconstrained model, fit on 400 rows, has pockets where risk *rises* with account age because of noise; the constrained one does not. Why that matters beyond aesthetics: a non-monotone pocket is an explanation that will not survive an appeal ("your risk went up because your account got older") and is an exploitable hole for an adversary who can probe the model. Constraints also make extrapolation safer, because a tree cannot invent a reversal beyond the training range.

**Interaction constraints** (XGBoost `interaction_constraints`, LightGBM `interaction_constraints`) declare which features may appear together on a root-to-leaf path. With groups `[[0, 1], [2, 3]]`, a path that has split on feature 0 may only split on 0 or 1 below. This caps the interaction order by feature group rather than by depth, is a way to encode "the price features and the identity features must not interact", and produces models whose SHAP attributions are cleaner because fewer paths mix groups.

---

## 10. Where GBMs Win and Lose

### 10.1 Strengths and the Benchmark Evidence

The mechanisms of the first half of the chapter predict where boosted trees are strong, and the benchmark literature confirms it:

- **Heterogeneous tabular features** with mixed scales, skewed distributions, and informative missingness. Trees use only orderings, so no preprocessing is needed, and the missing-value default directions turn absence into signal.
- **Threshold-and-interaction signal** of moderate order: a depth-6 tree expresses interactions of up to 6 features, and a few hundred trees cover many such interactions. This is the typical shape of risk, fraud, credit, churn, and click data.
- **Medium data**: from a few thousand to tens of millions of rows. Below that the trees overfit; above that the training cost is linear but the model stops improving much while neural approaches keep scaling.
- **Robustness to tuning**: the defaults of the major libraries are close to optimal on most problems; early stopping plus a small sweep over learning rate, leaves, and regularization recovers most of the gain.
- **Operational simplicity**: deterministic CPU training in minutes, millisecond-scale inference, a model file that is a list of thresholds, per-prediction attributions, and monotonic constraints.

Grinsztajn, Oyallon, and Varoquaux (2022) benchmarked tree ensembles against deep tabular architectures on 45 datasets with careful hyperparameter search and found tree-based models still state of the art on medium-sized data (around 10,000 rows), attributing the gap to three properties: neural networks are biased toward smooth functions while tabular targets are irregular; uninformative features hurt MLPs more than trees; and tabular columns have a meaningful orientation (each is its own quantity), which trees, being *not* rotation-invariant, exploit, while rotation-invariant learners such as MLPs cannot (randomly rotating the feature space reverses the ranking of the model families). McElfresh et al. (2023) extended the comparison to 176 datasets and 19 algorithms and found that on many datasets the difference is negligible or smaller than the effect of light GBM tuning, that GBDTs win more often as datasets grow, and that neural networks pull ahead on datasets with regular, less heavy-tailed feature distributions. In practice: start with a GBM on tabular data, and consider a neural model when the inputs include text, images, sequences, or embeddings, when the data is very large and clean, or when multi-task or representation sharing across problems is the point.

### 10.2 Weaknesses

- **No extrapolation.** A tree's output is constant outside the training range of each feature. A merchant uploading 100x the largest velocity ever seen scores the same as one at the largest seen. Linear models and neural networks extrapolate (not necessarily correctly, but monotonically). Linear leaves (section 7.6) and monotonic constraints are partial remedies.
- **Raw unstructured inputs.** Trees on pixels, tokens, or waveform samples are hopeless; the per-feature threshold is the wrong inductive bias. The practical pattern is to compute embeddings or scalar similarities with a neural model and feed those as features, or stack a neural score as a feature.
- **Very high-cardinality categoricals and sparse one-hot spaces.** Native categorical splits and target statistics help, but a feature with $10^6$ values (user id, raw URL) either overfits or is ignored; it needs hashing, target encoding with care, or an embedding.
- **Incremental and online learning.** Boosting is a forward-stagewise procedure over a fixed training set; adding trees on new data (`xgb_model=` / `init_model=`) continues the sequence but cannot revise earlier trees, and the margins of the old trees drift relative to the new data distribution. Production practice is periodic full retraining, not online updates.
- **Extreme scale.** Linear cost in $n \times d$ is excellent until the binned matrix stops fitting one machine's memory (very roughly $10^{10}$ to $10^{11}$ cells); distributed training exists in every library but communication of $d \times B$ histograms per node and the sequential nature of boosting (each tree depends on the previous) limit the speedup. At that scale, subsampling, feature selection, or a neural model trained with SGD on streaming batches is more natural.
- **Smooth targets.** A function that is genuinely smooth in a few features (physics, pricing curves) is approximated by a staircase; a small MLP or a spline model gets lower error with fewer parameters.
- **Discontinuous outputs under small input changes.** A row that moves across a threshold jumps between leaves. For ranking or scoring this is harmless; for systems that act on score *changes* it needs smoothing or hysteresis.

### 10.3 Production Considerations

```mermaid
flowchart LR
    L["labels + point-in-time features"] --> T["train with early stopping on a temporal validation split"]
    T --> C["calibrate (isotonic / Platt) on a held-out slice"]
    C --> G["golden-prediction check: training library vs. serving reader"]
    G --> R["registry: model file + feature schema + calibrator + thresholds, versioned together"]
    R --> S["serving: batch scorer or online service (compiled or native reader)"]
    S --> M["monitor: feature distributions, score distribution, leaf-hit distribution, label-lagged metrics"]
    M --> T
```

- **Training/serving skew is the top failure mode.** The model file carries feature *names*, not feature *definitions*. A feature computed differently at serving time (a different window, a different null convention, a different unit) silently moves rows across thresholds. Defences: generate training and serving features from the same code path or feature store, store the feature schema with the model, and compare the serving feature distributions against the training ones per feature.
- **Missing values deserve their own check.** A feature that was never missing during training has a default direction the model never validated. If a serving pipeline starts emitting nulls for it (an upstream outage), every row takes that path. Monitor the null rate per feature and alert on changes.
- **Drift and retraining.** Scores drift because the world changes (abuse patterns adapt, product mix shifts) and because the thresholds in the trees are frozen at training-time quantiles. Monitor the score distribution and the *leaf-hit distribution* (which leaves rows land in): a leaf that captured 1% of training rows and now captures 20% of traffic is an early warning that precedes any label-based metric. Retrain on a cadence set by measured decay, with the same early-stopping and calibration procedure, and compare the challenger against the champion on the same temporal holdout.
- **Latency budget.** From the latency measurements: tens of microseconds per row for the tree walk, plus per-call overhead that dominates single-row Python calls. For an online path, use the C++ or Go reader, a compiled model, or ONNX Runtime, pin the thread count, and keep the model small enough to stay in cache (depth and tree count are the levers; `early_stopping` usually gives the smallest adequate model).
- **Calibration.** A GBM's output is a staircase on the margin scale and is typically miscalibrated after early stopping and under class reweighting; fit a calibrator on held-out data and version it with the model. Thresholds for actions are set on calibrated scores, and they live in configuration, not in the model.
- **Reproducibility.** Histogram-based training is deterministic for a fixed thread count and seed on CPU (LightGBM additionally has a `deterministic` flag, off by default, because its parallel reductions can differ across thread counts); multi-threaded floating-point reductions and GPU training can differ in the last bits and occasionally in a split choice. Record library version, seed, thread count, and the binned data's bin edges (which depend on the training sample) if bitwise reproducibility is required.
- **Simplified vs. production implementation.** The 40-line `boosting_by_hand.py` is the full algorithm in spirit; what the libraries add is quantile binning, histogram subtraction, sparsity handling, categorical partitioning, default directions, second-order leaf values, regularized gains, subsampling, multi-threaded and distributed histogram construction, early stopping, and a stable file format. None of those changes the mathematics of the training derivation; all of them change what runs in a reasonable time on a real table.

---

## Key Takeaways

- A gradient boosted model is an intercept plus a sum of shallow regression trees, each fit to the gradient (and curvature) of the loss at the current prediction; the learning rate shrinks every tree so that many small corrections replace a few large ones.
- A single CART tree is grown greedily, one best split at a time, with the SSE criterion for regression; it is piecewise constant, invariant to monotone feature transformations, and never extrapolates.
- In second-order boosting every objective reduces to per-row $(g_i, h_i)$; the optimal leaf value is $w^* = -G/(H + \lambda)$ and a split is worth $\tfrac12 [G_L^2/(H_L+\lambda) + G_R^2/(H_R+\lambda) - G^2/(H+\lambda)] - \gamma$. This formula is where `lambda`, `gamma`, and `min_child_weight` act.
- Modern libraries bin features into at most 255 quantile bins and find splits by scanning gradient histograms; histogram subtraction, sparsity, and feature- or data-parallel histogram merging are what make training linear in rows and features.
- The input contract is a numeric matrix with declared categoricals and first-class missing values; the outputs are a raw margin, its inverse-link transform, per-tree leaf indices, and per-feature SHAP contributions that sum to the margin.
- Hyperparameters form four groups: learning rate with tree count (pick by early stopping), tree capacity (depth or leaves plus minimum hessian), regularization (`lambda`, `gamma`, `alpha`), and sampling (rows, columns, GOSS). Leaf-wise growth needs a leaf budget and a leaf-size floor.
- XGBoost, LightGBM, CatBoost, scikit-learn, and YDF share the algorithm and differ in growth policy (depth-wise, leaf-wise, symmetric), categorical handling (partition splits vs. ordered target statistics), sampling tricks (GOSS, EFB), and ecosystem.
- A model file is parallel node arrays per tree plus intercept, objective, and feature schema: XGBoost JSON/UBJSON, LightGBM text, CatBoost FlatBuffers, YDF protobuf shards; pickle is a snapshot, not a format. ONNX and compiled trees decouple serving from the training library.
- TreeSHAP attributions are exact Shapley values of the tree game with cover-weighted expectations; they are additive across trees, live on the margin scale, and are the right tool for per-prediction explanations. Monotonic constraints change split acceptance and remove non-monotone pockets.
- GBMs win on medium-sized heterogeneous tabular data with threshold-shaped signal and lose on raw unstructured inputs, extrapolation, online learning, and extreme scale; in production the risks are training/serving skew, silent missing-value paths, drift of frozen thresholds, and per-call inference overhead.

## References

- Friedman, J. H. "Greedy Function Approximation: A Gradient Boosting Machine." *Annals of Statistics* 29(5), 2001. https://projecteuclid.org/journals/annals-of-statistics/volume-29/issue-5/Greedy-function-approximation-A-gradient-boosting-machine/10.1214/aos/1013203451.full
- Mason, L., Baxter, J., Bartlett, P., Frean, M. "Boosting Algorithms as Gradient Descent." *NIPS* 1999. https://proceedings.neurips.cc/paper/1999/hash/96a93ba89a5b5c6c226e49b88973f46e-Abstract.html
- Chen, T., Guestrin, C. "XGBoost: A Scalable Tree Boosting System." *KDD* 2016. https://arxiv.org/abs/1603.02754
- Ke, G. et al. "LightGBM: A Highly Efficient Gradient Boosting Decision Tree." *NeurIPS* 2017. https://proceedings.neurips.cc/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html
- Prokhorenkova, L. et al. "CatBoost: Unbiased Boosting with Categorical Features." *NeurIPS* 2018. https://arxiv.org/abs/1706.09516
- Rashmi, K. V., Gilad-Bachrach, R. "DART: Dropouts meet Multiple Additive Regression Trees." *AISTATS* 2015. https://arxiv.org/abs/1505.01866
- Lundberg, S. M. et al. "From Local Explanations to Global Understanding with Explainable AI for Trees." *Nature Machine Intelligence* 2, 2020. https://doi.org/10.1038/s42256-019-0138-9
- Grinsztajn, L., Oyallon, E., Varoquaux, G. "Why Do Tree-Based Models Still Outperform Deep Learning on Typical Tabular Data?" *NeurIPS Datasets and Benchmarks* 2022. https://arxiv.org/abs/2207.08815
- McElfresh, D. et al. "When Do Neural Nets Outperform Boosted Trees on Tabular Data?" *NeurIPS Datasets and Benchmarks* 2023. https://arxiv.org/abs/2305.02997
- Burges, C. J. C. "From RankNet to LambdaRank to LambdaMART: An Overview." Microsoft Research Technical Report MSR-TR-2010-82, 2010. https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/MSR-TR-2010-82.pdf
- Guillame-Bert, M., Bruch, S., Stotz, R., Pfeifer, J. "Yggdrasil Decision Forests: A Fast and Extensible Decision Forests Library." *KDD* 2023. https://doi.org/10.1145/3580305.3599933
- Cho, H., Li, M. "Treelite: Toolbox for Decision Tree Deployment." *SysML* 2018. https://mlsys.org/Conferences/doc/2018/196.pdf
- XGBoost documentation: "Introduction to Boosted Trees" (`doc/tutorials/model.rst`), "Introduction to Model IO" (`doc/tutorials/saving_model.rst`), "Tree Methods" (`doc/treemethod.rst`), "XGBoost Parameters" (`doc/parameter.rst`), "Categorical Data", "DART", "Prediction", "Intercept", "Monotonic Constraints", "Feature Interaction Constraints". https://github.com/dmlc/xgboost/tree/master/doc
- XGBoost source: `src/tree/param.h` (`NeedPrune`), `src/tree/driver.h` (split acceptance). https://github.com/dmlc/xgboost
- LightGBM documentation: "Features" (`docs/Features.rst`), "Parameters" (`docs/Parameters.rst`), "Parameters Tuning" (`docs/Parameters-Tuning.rst`). https://github.com/microsoft/LightGBM/tree/master/docs
- LightGBM source: `include/LightGBM/tree.h` (`decision_type` bit masks, `~leaf` child encoding). https://github.com/microsoft/LightGBM
- CatBoost documentation: "How training is performed", "Transforming categorical features to numerical features", "Choosing the tree structure", "Categorical features", "save_model". https://github.com/catboost/catboost/tree/master/catboost/docs/en
- CatBoost source: `catboost/libs/model/flatbuffers/model.fbs` (the `.cbm` schema). https://github.com/catboost/catboost
- scikit-learn documentation: "Ensembles: Gradient-boosted trees" (`doc/modules/ensemble.rst`), "Decision Trees" (`doc/modules/tree.rst`). https://github.com/scikit-learn/scikit-learn/tree/main/doc/modules
- scikit-learn source: `sklearn/ensemble/_hist_gradient_boosting/common.pyx` (`PREDICTOR_RECORD_DTYPE`). https://github.com/scikit-learn/scikit-learn
- YDF documentation and source: README, `documentation/public/docs/hyperparameters.md`, `model/decision_tree/decision_tree.proto`, `model/gradient_boosted_trees/gradient_boosted_trees.proto`. https://github.com/google/yggdrasil-decision-forests
- SHAP library README and documentation. https://github.com/shap/shap
- lleaves README (LLVM compiler for LightGBM models, benchmark table). https://github.com/siboehm/lleaves
- ONNXMLTools README (converters for XGBoost, LightGBM, CatBoost). https://github.com/onnx/onnxmltools
