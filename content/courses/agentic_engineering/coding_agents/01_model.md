# The Model

## Table of Contents

- [1. Model Input](#1-model-input)
  - [1.1 Conceptual Level](#11-conceptual-level)
  - [1.2 API Level](#12-api-level)
  - [1.3 Neural Network Level](#13-neural-network-level)
- [2. Model Output](#2-model-output)
- [3. Model Architecture](#3-model-architecture)
  - [3.1 Input Layer](#31-input-layer)
  - [3.2 Hidden Layers](#32-hidden-layers)
  - [3.3 Output Layer](#33-output-layer)
- [4. The KV Cache](#4-the-kv-cache)


Each coding agent consists of 4 main components: A model, a harness, a context window and the tools. 

![The Architecture of a Coding Agent](../../../../assets/agentic_engineering/coding_agents/01_model/coding_agent_architecture.png)

The model is the **reasoning and decision-making component of an agentic system**. It receives a representation of the current state of the task and predicts what should happen next. 

![The Architecture of a Coding Agent](../../../../assets/agentic_engineering/coding_agents/01_model/llm_input.png)

## 1. Model Input

The input to a model can be interpreted on three levels of abstraction:
1. **Conceptual**: Inputs are instructions, knowledge and current state. 
2. **API level**: Inputs are structured messages, tool schemas and multimodal content
3. **Neural network level**: Inputs is raw text converted to token IDs and subsequently embeddings. 

The model itself is **stateless across inference calls**. This means at each iteration of an agentic loop, we must include previous context again. The model doesn't simply memorize it. Suppose we have established the architecture of our GitHub repo in the context $C_i$ of iteration $i$. If the context $C_{i+1}$ does not contain the architecture again, the model does not know it anymore. The model produces an output $R_i$ purely on the current context $C_i$:
$$
R_i = P_\theta(\cdot | C_i)  
$$

### 1.1 Conceptual Level

During each iteration of the agentic loop, the model receives context that can include
- **System instructions**: The model's role, behavioral constraints and operating instructions.
- **User instructions**: The task the user wants to accomplish.
- **Conversation history**: Previous user and agent messages.
- **Tool definitions**: Description and parameter schemas for each available tool.
- **Tool results**: Previously retrieved files, terminal outputs, test results and errors.

### 1.2 API Level

The input consists of structured data, commonly serialized as JSON over HTTPS. The information contained in inference requests is split into two categories:
- **Context data**: Information the model actually processes such as system instructions, conversation history, tool definitions and tool results.
- **Inference configuration**: Parameters that control how the model generates its response, including temperature, token-budgets and tool-calling behavior. 

![LLM request categories](../../../../assets/agentic_engineering/coding_agents/01_model/llm_inference_request_categories.png)

The top-level components of an inference request are:
- **`systemInstruction`**: An array containing global instructions for the model. These typically remain the same over multiple inference calls or iterations.
- **`contents`**: An array containing conversation history and tool interactions including the outputs.
    - `role`: Identifies the origin of the message. 
        - `role=user` means the message comes from the user or from the harness. 
        - `role=model` are previously generated model responses
    - `parts`: Contains the actual messages. A part can be a `text`, `functionCall`, `functionResponse`, `fileData` and more.
- **`tools`**: An array containing the definitions of available tools. Each definition contains a name, the parameters, and a description.
- **`toolConfig`**: Controls how the model is allowed to select tools. This part can potentially restrict the model to a subset of operations. For example, read-only operations. 
- **`generationConfig`**: Controls token generation and reasoning:
    - `temperature`: Controls token sampling randomness.
    - `topK`: Restricts sampling to the K highest-scoring tokens.
    - `topP`: Restricts sampling to tokens that make up cumulative probability mass $P$.
    - `thinkingLevel`: The amount of effort the model invests into reasoning (LOW/MEDIUM/HIGH/X-HIGH/MAX).
    - `candidateCount`: Number of generated response candidates. 
    - `responseSchema`: A schema describing the required output structure. Used for structured output.
- **`safetySettings`**: Provider-side content filtering. 
- **`cachedContent`**: A reference to cached context. Some models support a content cache to avoid repeatedly transmitting large quantities of identical information. 


```json
{
  "systemInstruction": {
    "parts": [
      {
        "text": "You are an autonomous software engineering agent."
      },
      {
        "text": "Inspect relevant files before modifying them. Make minimal changes. Run tests after every implementation."
      },
      {
        "text": "Repository instructions: Use Python 3.12, pytest, type annotations and PEP 8."
      }
    ]
  },
  "contents": [
    {
      "role": "user",
      "parts": [
        {
          "text": "Fix the failing authentication tests in my repository."
        }
      ]
    },
    {
      "role": "model",
      "parts": [
        {
          "text": "I will inspect the repository structure."
        },
        {
          "functionCall": {
            "name": "list_files",
            "args": {
              "path": ".",
              "max_depth": 3
            }
          },
          "thoughtSignature": "BASE64_SIGNATURE_FROM_MODEL_RESPONSE"
        }
      ]
    },
    {
      "role": "user",
      "parts": [
        {
          "functionResponse": {
            "name": "list_files",
            "response": {
              "status": "success",
              "files": [
                "pyproject.toml",
                "src/auth.py",
                "src/database.py",
                "tests/test_auth.py",
                "README.md"
              ]
            }
          }
        }
      ]
    },
    {
      "role": "model",
      "parts": [
        {
          "functionCall": {
            "name": "read_file",
            "args": {
              "path": "src/auth.py"
            }
          },
          "thoughtSignature": "BASE64_SIGNATURE_FROM_MODEL_RESPONSE"
        }
      ]
    },
    {
      "role": "user",
      "parts": [
        {
          "functionResponse": {
            "name": "read_file",
            "response": {
              "status": "success",
              "path": "src/auth.py",
              "content": "def authenticate(user, password):\n    return user.password != password\n"
            }
          }
        }
      ]
    }
  ],
  "tools": [
    {
      "functionDeclarations": [
        {
          "name": "list_files",
          "description": "List files in a repository directory.",
          "parameters": {
            "type": "OBJECT",
            "properties": {
              "path": {
                "type": "STRING",
                "description": "Directory relative to repository root."
              },
              "max_depth": {
                "type": "INTEGER",
                "description": "Maximum traversal depth.",
                "minimum": 1,
                "maximum": 10
              }
            },
            "required": ["path"]
          }
        },
        {
          "name": "read_file",
          "description": "Read a file from the repository.",
          "parameters": {
            "type": "OBJECT",
            "properties": {
              "path": {
                "type": "STRING",
                "description": "File path relative to repository root."
              },
              "start_line": {
                "type": "INTEGER",
                "description": "First line to read, inclusive.",
                "minimum": 1
              },
              "end_line": {
                "type": "INTEGER",
                "description": "Last line to read, inclusive."
              }
            },
            "required": ["path"]
          }
        },
        {
          "name": "edit_file",
          "description": "Replace an exact text segment in a file.",
          "parameters": {
            "type": "OBJECT",
            "properties": {
              "path": {
                "type": "STRING"
              },
              "old_text": {
                "type": "STRING"
              },
              "new_text": {
                "type": "STRING"
              }
            },
            "required": [
              "path",
              "old_text",
              "new_text"
            ]
          }
        },
        {
          "name": "run_command",
          "description": "Execute a shell command in the repository.",
          "parameters": {
            "type": "OBJECT",
            "properties": {
              "command": {
                "type": "STRING"
              },
              "working_directory": {
                "type": "STRING"
              },
              "timeout_seconds": {
                "type": "INTEGER",
                "minimum": 1,
                "maximum": 300
              }
            },
            "required": ["command"]
          }
        }
      ]
    }
  ],
  "toolConfig": {
    "functionCallingConfig": {
      "mode": "AUTO"
    }
  },
  "generationConfig": {
    "temperature": 1.0,
    "topP": 0.95,
    "maxOutputTokens": 16384,
    "candidateCount": 1,
    "thinkingConfig": {
      "thinkingLevel": "HIGH",
      "includeThoughts": false
    }
  },
  "safetySettings": [
    {
      "category": "HARM_CATEGORY_HARASSMENT",
      "threshold": "BLOCK_MEDIUM_AND_ABOVE"
    },
    {
      "category": "HARM_CATEGORY_HATE_SPEECH",
      "threshold": "BLOCK_MEDIUM_AND_ABOVE"
    },
    {
      "category": "HARM_CATEGORY_DANGEROUS_CONTENT",
      "threshold": "BLOCK_MEDIUM_AND_ABOVE"
    },
    {
      "category": "HARM_CATEGORY_SEXUALLY_EXPLICIT",
      "threshold": "BLOCK_MEDIUM_AND_ABOVE"
    }
  ]
}
```

### 1.3 Neural Network Level

The input undergoes three main transformations. The first transformation is called **serialization**. It turns the structured context coming from an inference request into a linear sequence that can be tokenized. Specifically, the context data is organized into text through a *chat template*. Each model has a specific chat template it uses.

```py
def serialize(messages: List[Message]) -> str:
  result = "<|begin_of_text|>"
  
  for msg in messages:
    result += f"<|{message.role}|>\n"
    result += message.content
    result += "<|end_of_turn|>\n"

  result += "<|assistant|>\n"

  return result
```

![LLM Serialization Example](../../../../assets/agentic_engineering/coding_agents/01_model/llm_serialization.png)

The second transformation is **tokenization**, turning the serialized message into a sequence of integer token IDs:
$$
T = (t_1, \dots, t_n), \quad t_i \in \{0, \cdots V-1\}
$$

where $V$ is the vocabulary size.

The last transformation turns the token sequence into a matrix of **token embeddings** through a learned embedding matrix $E \in \mathbb R^{V \times d}$. A token with integer id $t_i$ has its corresponding embedding in the $i$-th row of $E$:
$$
x_i = E[i]
$$
The entire token sequence is then the matrix 

$$
X=
\begin{bmatrix}
x_1^\top\\
x_2^\top\\
\vdots\\
x_n^\top
\end{bmatrix}
\in\mathbb{R}^{n\times d}
$$

where $n$ is the number of input tokens. 

## 2. Model Output

We distinguish the output over two abstraction levels. The **neural network-level output** is a set of tokens that are generated over multiple **autoregressive generation steps**. Given the initial tokens $n$
$$
t_1, \dots, t_n
$$
the neural network produces $m$ additional tokens
$$
t_{n+1}, \dots, t_{n+m}.
$$

At each autoregressive generation step, the model produces a vector of logits over the entire vocabulary:
$$
z \in \mathbb R^V
$$

The logit vector is used to assign a probability to each token using softmax:

$$
P(t = i | T) = \frac{\exp(z_i)}{\sum_{j=1}^V \exp(z_j)}
$$

The softmax function may be modified depending on the temperature.

The models are called autoregressive because previously generated tokens are appended to the sequence and subsequently used for future generation:
$$
t_{n+1}\sim P_\theta(\cdot\mid t_1,\ldots,t_n)
$$

$$
t_{n+2}\sim P_\theta(\cdot\mid t_1,\ldots,t_{n+1})
$$

An LLM terminates generation by producing a special **end-of-sequence (EOS)** or **end-of-turn (EOT)** token. These tokens are recognized by the inference infrastructure and exit the autoregressive generation loop.

![LLM EOS Example](../../../../assets/agentic_engineering/coding_agents/01_model/llm_eos.png)

The inference infrastructure can also terminate generation if:
- maximum number of output tokens is reached
- a configured stop sequenc is seen. I.e., a predetermined sequence of tokens that lead to a stop. E.g., seeing the token ID subsequence `[101, 4, 278, 4011]` must lead to a generation termination.
- a tool-call boundary is seen. These are typically special control tokens that signal a tool call. 
- the client or infrastructure cancels the generation.

The generated token IDs $t_{n+1}, \dots, t_{n+m}$ are **detokenized** into text and control symbols. Suppose the model produces the token IDs `[791, 4320, 374, 220, 19, 13, 128004]`. Detokenization produces `The answer is 4.<|end_of_turn|>`. 

**Deserialization** interprets the detokenized text and reconstructs structured output objects. The most important output categories/types are:
- **text**: Natural language, source code, explanations.
- **tool calls**: Structured requests to execute a function.
- **reasoning items**: Intermediate reasoning tokens before producing the final answer or tool calls. These may support planning, evaluating alternatives, or in general multip-step problem solving. 

All three types can appear in a single inference response. Consider the following raw detokenized output from the neural network:
```
<|reasoning_start|>
I need to identify why the tests are failing.
Before modifying the implementation, I should inspect
the test file to understand the expected behavior.
I can use the read_file tool for this.
<|reasoning_end|>

<|message_start|>
I'll first inspect the failing tests.
<|message_end|>

<|tool_call_start|>
{"name":"read_file","arguments":{"path":"tests/test_main.py"}}
<|tool_call_end|>
<|end_of_turn|>
```
The model first reasons about what it must do. It then constructs a message that can be provided directly to the user, as well as an actual tool call. The raw detokenized output is deserialized into three output objects. 

![LLM Output Deserialization](../../../../assets/agentic_engineering/coding_agents/01_model/llm_output_deserialization.png)

The response is then something like 

```json
{
  "id": "resp_abc123",
  "object": "response",
  "created_at": 1796229420,
  "status": "completed",
  "model": "gpt-5",
  "error": null,
  "incomplete_details": null,
  "instructions": "You are a coding agent.",
  "max_output_tokens": 8192,

  "output": [
    {
      "id": "rs_001",
      "type": "reasoning",
      "summary": [
        {
          "type": "summary_text",
          "text": "I need to identify why the tests are failing. Before modifying the implementation, I should inspect the test file to understand the expected behavior. I can use the read_file tool for this."
        }
      ]
    },
    {
      "id": "msg_001",
      "type": "message",
      "status": "completed",
      "role": "assistant",
      "content": [
        {
          "type": "output_text",
          "text": "I'll first inspect the failing tests.",
          "annotations": []
        }
      ]
    },
    {
      "id": "fc_001",
      "type": "function_call",
      "status": "to_do",
      "call_id": "call_001",
      "name": "read_file",
      "arguments": "{\"path\":\"tests/test_main.py\"}"
    }
  ],

  "reasoning": {
    "effort": "medium",
    "summary": "auto"
  },
  "parallel_tool_calls": true,
  "tool_choice": "auto",
  "tools": [
    {
      "type": "function",
      "name": "read_file",
      "description": "Read the contents of a file.",
      "parameters": {
        "type": "object",
        "properties": {
          "path": {
            "type": "string"
          }
        },
        "required": ["path"],
        "additionalProperties": false
      },
      "strict": true
    }
  ],

  "usage": {
    "input_tokens": 850,
    "input_tokens_details": {
      "cached_tokens": 0
    },
    "output_tokens": 340,
    "output_tokens_details": {
      "reasoning_tokens": 280
    },
    "total_tokens": 1190
  },

  "temperature": 1.0,
  "top_p": 1.0,
  "previous_response_id": null,
  "background": false,
  "store": true,
  "metadata": {},
  "service_tier": "default",
  "text": {
    "format": {
      "type": "text"
    }
  },
  "truncation": "disabled"
}
```

The exact responses vary by provider, but conceptually they look like this.

## 3. Model Architecture

Most modern coding models are based on the **autoregressive decoder-only Transformer architecture**, or an extension thereof.
Exact architectures of frontier models are proprietary information, but the following is a good foundational mental model:

![LLM Architecture](../../../../assets/agentic_engineering/coding_agents/01_model/llm_architecture.png)

### 3.1 Input Layer

As explained earlier, the input layer of the LLM converts a sequence of tokens $(t_1, \dots, t_n)$ into an embedding matrix $X \in \mathbb R^{n \times d}$. One row for each input token. 

### 3.2 Hidden Layers
We denote $X = H^{(0)}$. More generally, we denote $H^{(l)} \mathbb \in R^{n \times d_{\text{model}}}$ the input to layer $l+1$. The $i$-th row of $H^{(l)}$ is the representation/embedding $h_i^{(l)}$ of the $i$-th token $t_i$ after layer $l$ has completed.
$$
H^{(l)}=
\begin{bmatrix}
- & h_1^{(l)} & -\\
- & h_2^{(l)} & -\\
&\vdots&\\
- & h_n^{(l)} & -
\end{bmatrix}
$$

Each layer produces a new $H$:
$$
H^{(0)}\rightarrow H^{(1)}\rightarrow\cdots
\rightarrow H^{(L)}
$$

In each layer we normalize at two points:
- **Before self-attention**: This prevents excessively large query and key magnitudes from producing extreme attention logits. Extreme attention logits saturate softmax, meaning that one or a few token positions receive all the attention. Furthermore, the derivative of softmax is
  $$
  \frac{\partial p_i}{\partial z_j}=
  \begin{cases}
  p_i(1-p_i)& i=j\\
  -p_ip_j&i\neq j
  \end{cases}
  $$
  When softmax saturates, probabilities approach either 0 and 1. Consequently, both derivatives above approach zero, which leads to vanishing gradients during backpropagation.
- **Before FFN/MoE**: Provides consistently scaled inputs to the linear transformations and activation functions. 

**Layer normalization**, which is very common normalization technique in neural networks, normalizes each token representation $h_j$:
$$
\operatorname{LayerNorm}(H^{(l)})=
\begin{bmatrix}
\operatorname{LayerNorm}(h_1^{(l)})\\
\vdots\\
\operatorname{LayerNorm}(h_n^{(l)})
\end{bmatrix}
$$

For each row $h_j^{(l)}$ in $H^{(l)}$ we compute the mean of all embedding dimensions
$$
\mu = \frac{1}{d} \sum_{k=1}^d h_{j,k}^{(l)}
$$
and the variance

$$
\sigma^2=\frac{1}{d}\sum_{k=1}^d(h_{j,k}^{(l)}-\mu)^2
$$

to normalize every component 

$$
\hat h_{j,k}^{(l)} = \frac{h_{j,k}^{(l)} - \mu}{\sqrt{\sigma^2 + \epsilon}}, \qquad k = 1, \dots, d
$$

Finally, we compute

$$
\operatorname{LayerNorm}(h) = \gamma \odot \hat h^{(l)}_j + \beta
$$

where $\gamma, \beta \in \mathbb R^d$ are learnable parameter vectors. 

Another common normalization technique is **Root Mean Square (RMS) normalization**. It computes 

$$
\operatorname{RMS}(h_j^{(l)})=
\sqrt{\frac{1}{d}\sum_{k=1}^d (h_{j,k}^{(l)})^2+\epsilon}
$$

and then divides each component by it


$$
\hat h_{j,k}^{(l)} = \frac{h_{j,k}^{(l)}}{\operatorname{RMS}(h_{j}^{(l)})} 
$$

Finally, we compute 

$$
\boxed{
\operatorname{RMSNorm}(h)=
\gamma\odot \hat h_{j}^{(l)}
}
$$

After the first normalization comes the **causal self-attention** sub-layer. In step 1, it computes query, key, and value matrices

$$
\boxed{
Q^{(l)}=H^{(l)}W_Q^{(l)},\qquad K^{(l)}=H^{(l)}W_K^{(l)},\qquad V^{(l)}=H^{(l)}W_V^{(l)}
}
$$

where $W_Q, W_K \in \mathbb R^{d_{\text{model}} \times d_k}$ and $W_V \in \mathbb R^{d_{\text{model}} \times d_v}$ are learnable projection matrices. 

![Key Query and Value Matrix Computation](../../../../assets/agentic_engineering/coding_agents/01_model/llm_query_key_value_matrices.png)

The $i$-th row of each matrix represents the token $t_i$. More specifically,
- $q_i = h_iW_Q$ represents what the receiving token $t_i$ is looking for.
- $k_i = h_iW_K$ determines how relevant the supplying token $t_i$ is to the query.
- $v_i = h_iW_V$ is the information actually transferred from the supplying token $t_i$ to the receiving token $t_j$.

In order to determine how relevant every token $j$ is to every token $i$ we compute their query-key dot product:
$$
s_{ij} = \frac{q_i k^\top_j}{\sqrt{d_k}}
$$

We perform this as a single matrix multiplication

$$
\frac{\underbrace{Q}_{n\times d_k}
\underbrace{K^\top}_{d_k\times n}}{\sqrt{d_k}}
=
\underbrace{S}_{n\times n}
$$

![Key Query Multiplication](../../../../assets/agentic_engineering/coding_agents/01_model/llm_key_query_mult.png)

Currently, we allow every token to attend to every other token. However, we do not want a token to attend to a later token.

![Causal Self-Attention Visualization](../../../../assets/agentic_engineering/coding_agents/01_model/llm_causal_self_attention_visualization.png)

Thus, we use a causal mask $M \in \mathbb R^{n \times}$ defines as

$$
\boxed{
M_{ij}=
\begin{cases}
0 & j\leq i\\
-\infty & j>i
\end{cases}
}
$$

We compute 

$$
S' = S + M
$$

This forces every score $s_{ij}$ of a token $i$ attending to a future token $j$ to negative infinity. As a result, every corresponding softmax score $\alpha_{ij}$ is forced to 0 ($\exp(- \infty) = 0$), and Consequently an earlier token's contribution to a later token is always a zero vector. 

The softmax matrix is 
$$
A = \operatorname{softmax}(S')
$$

with

$$
\alpha_{ij}=
\frac{\exp(S'_{ij})}
{\sum_{r=1}^{n}\exp(S'_{ir})}
$$

Next, we multiply the attention matrix by the value matrix:
$$
\underbrace{A}_{n\times n}
\underbrace{V}_{n\times d_v}
=
\underbrace{Z}_{n\times d_v}
$$

The contribution to a token $t_i$ are the value vectors of all tokens weighted by their attention score:

$$
\boxed{
z_i=\sum_{j=1}^{i}\alpha_{ij}v_j
}
$$

The output of the causal self-attention sub-layer is finally given by 
$$
\boxed{\tilde H^{(l)}=H^{(l)}+ZW_O}
$$

where
$$
W_O\in\mathbb R^{d_v\times d_{\text{model}}}
$$

In practice, we use **multi-head attention** where each head computes a slice $Z_i$ of Z. Given $k$ heads we have

$$
\boxed{
\tilde H^{(l)} = \operatorname{MHA}(H)=
(Z_1\Vert\cdots\Vert Z_k)W_O
}
$$

![Multi-head Causal Self-attention](../../../../assets/agentic_engineering/coding_agents/01_model/llm_multihead_causal_attention.png)

The output of the causal self-attention sub-layer is again normalized. This can be a simple feed-forward network such as

$$
\operatorname{FFN}(h)=
W_2\sigma(W_1h+b_1)+b_2
$$

Frontier models may instead use a **Mixture-of-Experts (MOE)** architecture. 
![Mixture of Experts Visualization](../../../../assets/agentic_engineering/coding_agents/01_model/llm_moe.png)

Instead of using a single FFN, we use multiple FFNs called **experts**, and a learnable **router** that determines which experts process each token. The fundamental idea is to increase the model's parameter count (increase expressiveness) without increasing the computational cost per token.

The output $H^{(l)}$ of the FFN/MoE sub-layer is the input to the next layer $l+1$.

### 3.3 Output Layer

After passing through $L$ transformer layers, we compute logits for each token:
$$
\underbrace{z}_{V\times 1}=
\underbrace{W_{\text{out}}}_{V\times d}
\underbrace{h_n^{(L)}}_{d\times 1}
+\underbrace{b}_{V\times 1}
$$

The last token's representation is projected onto the vocabulary space. Softmax then gives a probability distribution over all possible next tokens:

$$
\boxed{
p_j=\frac{\exp(z_j)}
{\sum_{k=1}^{V}\exp(z_k)}
}
$$

![LLM Output Layer](../../../../assets/agentic_engineering/coding_agents/01_model/llm_output_layer.png)

The next token is then sampled from this distribution in some fashion.

## 4. The KV Cache

A key-value (KV) cache is used to speed up inference of LLMs. The fundamental insight is that previous tokens cannot attend to newly generated tokens. I.e., newly generated tokens do not influence the key and value representations of the previous tokens. As a result, the key and value representations never change over the generation steps. Thus, once computed we can cache them instead of recomputing them in each generation step. Suppose our input sequence consists of 4 tokens $(t_1, t_2, t_3, t_4)$. During the **prefill phase**, a single forward pass through all $L$ transformer layers computes all the key and value representations for every layer (and every head). We cache those:

$$
K_{\text{cache}}^{(l)}=
\begin{bmatrix}
k_1^{(l)}\\k_2^{(l)}\\k_3^{(l)}\\k_4^{(l)}
\end{bmatrix}
,\qquad
V_{\text{cache}}^{(l)}=
\begin{bmatrix}
v_1^{(l)}\\v_2^{(l)}\\v_3^{(l)}\\v_4^{(l)}
\end{bmatrix}
$$

We generate the next token $t_5$. In the next generation step, we must only compute the query, key and value vectors for the new token:
$$
q_5^{(l)},\quad k_5^{(l)},\quad v_5^{(l)}
$$

The previous key and value tokens are cached. The previous query vectors are not required, because ultimately we only care about the attention score of the last token during autoregressive decoding.
