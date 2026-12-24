# Real-Time Systems

## 1. What "Real-Time" Actually Means

### 1.1 Motivation - A Sold-Out Product

On Monday 17:00, an online shop lists a popular pair of sneakers. Everything is in stock, and the product page shows it as available. An hour later the warehouse sells its last unit.

The batch job that syncs warehouse stock to the storefront doesn't run again until Wednesday 12:00. As a result, the product page keeps accepting orders that can never be fulfilled for 42 hours. The expected cost of such a stale product page can be modeled as

$$
\mathbb E[\text{cost}] = \lambda \cdot p \cdot c \cdot T
$$
where 
- $\lambda$ is the number of visits per hour on the product page.
- $T$ is the staleness window in hours. Consequently, $\lambda \cdot T$ is the total number of visits received by the stale product page.
- $p$ is the probability that a visitor places an order. 
- $c$ is the cost of one unfulfillable order (refund, support, lost customer trust). 

**Real-time processing attacks the staleness window $T$**. In the example above, reducing the staleness window from 42 hours to 20 minutes reduces the expected cost by 126 times.

### 1.2 Hard, Soft, Near, and Request-Time

A **hard real-time system** treats a missed deadline as a failure. An airbag opening 50 ms too late has failed.

A **soft real-time system** is one whose value degrades as latency grows. The storefront from the example is a soft real-time system whose value degradation is linear in the staleness window $T$. 

Soft real-time systems can contain near-real-time (NRT) and/or request-time processing. **NRT processing**:
- Is used when there is no user directly waiting for a response. The task is allowed some time to complete. 
- This enables computationally expensive operations such as running LLM-based classifiers, performing graph-based fraud detection, calling slow external services, or in general running multiple models before making a decision.
- The goal is to minimize the time between a change occurring and the resulting decision taking effect.  
![NRT processing visual example](../../../assets/infrastructure/01_real_time_systems/nrt_example.png)

**Request-time processing**:
- Is used when the check is directly on the **critical path** of the request. 
- We operate under a tight latency budget, which means that we cannot use expensive operations. 
- For example, when a user opens a product page, we cannot query the warehouse system and run LLM-based classifiers to determine whether the product can still be sold.
- Instead, request-time processing could be used for immediately retrieving the status of a product through a serving store (lookup). This trades speed for accuracy: A product that sold out 15 seconds ago may not have yet been updated in the serving store. 
![Request-time processing visual example](../../../assets/infrastructure/01_real_time_systems/request_time_example.png)


NRT and request-time processing are complementary. The NRT pipeline executes **asynchronous**, expensive operations and then updates the serving store. The serving store is **synchronous** and provides fast lookups to the request-time pipeline. 
![NRT + Request-time](../../../assets/infrastructure/01_real_time_systems/nrt_request_time_together.png)

**The key architectural principle**: perform expensive computation and decision-making asynchronously, materialize the results, and apply those results as cheaply as possible at request time.

## 2. Kafka and Google Cloud Pub/Sub

Real-time processing is typically **triggered by an event**: A seller changes the price of a product, the warehouse sells the last unit of a product, or a payment is flagged as suspicious. 

### 2.1 Append-Only Partitioned Logs

Events of interest need to go from a producer to a consumer (downstream task/system). Events are written to an **event log**. Placing an event log between the consumers and the producers has many benefits:
- A slow consumer cannot be overwhelmed by a fast producer.
- Consumers can process events asynchronously. 
- Reliability: When a consumer crashes or otherwise fails to process an event, it can always go back to the event log to retrieve the event once again.

An event log is **append-only**. The retention time of records is a deliberate choice. It should definitely be long enough so that we can guarantee that all consumers have processed the events they depend on. For example, Google Cloud Pub/Sub has a default retention of 7 days and a maximum retention of 31 days.

### 2.2 Kafka: An explicit distributed event log

A **Kafka cluster** (the entire Kafka deployment) is split into multiple named event logs, called **topics**. A topic is a logical stream of events. For example, one topic could be order events and another topic recommendation events. Event logs (topics) are split into **partitions (shards)**. In other words, the events are distributed across multiple machines. A single partition holds multiple records that could look something like
```json
{
  "topic": "shop_events",
  "partition": 0,
  "offset": 42,
  "key": "product_A",
  "value": {
    "event_type": "STOCK_CHANGED",
    "product_id": "product_A"
  }
}
```

A **broker** is a Kafka server that physically stores partition data and handles producer and consumer requests. A Kafka cluster typically consists of multiple brokers. A single broker can contain data from different topics and partitions.

![Kafka Brokers Visualization](../../../assets/infrastructure/01_real_time_systems/kafka_broker.png)

Kafka also replicates the same partition of a topic over multiple brokers. Each partition has a single leader and possibly multiple followers. If the leader goes down, one of the followers is promoted to be the new leader. Followers can handle consumer read traffic under certain configurations, but they never receive direct producer writes. Only the leader receives producer writes, which it then forwards to the followers.

![Kafka Leader Follower Visualization](../../../assets/infrastructure/01_real_time_systems/kafka_leader_follower.png)

As a result each broker typically has some leader partitions that are written to by the producer and some follower partitions that are updated but mostly idle.  
![Kafka Leader Follower Visualization 2](../../../assets/infrastructure/01_real_time_systems/kafka_leader_follower_2.png)

**Partitioning provides scalability. Replication provides fault tolerance.** 

In a single shard each record/event has an **offset**. We are guaranteed time ordering: A record at offset 41 was appended before the record at offset 42. This is not true across shards: A record with offset 41 from shard $S_1$ was not necessarily recorded before a record with offset 42 in shard $S_2$.
Offsets typically start at 0 for each shard and increment each time a new event arrives. The notion of offsets allows each consumer group to independently track its own progress through the partition without modifying the underlying records. One consumer might be at offset 2, while another consumer is at offset 5.
![Kafka Offset Visualization](../../../assets/infrastructure/01_real_time_systems/kafka_offset.png)

Furthermore, it allows us to have a persisted starting point where consumers can resume after a restart or a partition reassignment. This is done via a **committed offset**. All events prior to the commited offset have been processed by all consumers.
![Kafka Offset Visualization](../../../assets/infrastructure/01_real_time_systems/kafka_offset_2.png)

Which shard an incoming event is placed in is determined by a **partition key** $k$.
$$
p = \operatorname{hash}(k) \mod P
$$
We can ensure that certain type of events end up in the same shard, if that is desirable. For example, if we want all events for the same account to be in the same shard, then we can make the `account_id` the partition key.

![Kafka from producer to consumer Visualization](../../../assets/infrastructure/01_real_time_systems/consumer_producer.png)

### 2.3 Google Cloud Pub/Sub

Google Cloud Pub/Sub is an alternative to Kafka for creating real-time systems. It is a distributed, **fully managed, asynchronous messaging system** built around the publish-subscribe paradigm:
- **Publishers**: Applications that produce events.
- **Subscribers**: Applications that receive and process events.

Whereas Kafka exposes consumer-managed cursors to navigate the event logs, **Pub/Sub manages individual message delivery state on the server side**. 

![High-Level Pub/Sub Architecture](../../../assets/infrastructure/01_real_time_systems/pubsub_architecture.png)

Pub/Sub also uses the notion of **topics**. A topic is a named resource representing a stream of related messages. 

For example:
|Topic|	Purpose|
|-|-|
|order-events|	Orders placed and cancelled|
|catalog-events	    |Product creation and modification|
|inventory-events	|Stock level changes|
|payment-events	|Payment authorizations and failures|
|notification-events|	Emails and push notifications to send|

A publisher explicitly selects a topic when publishing a message:
```json
{
    "messageId": "8312749812",
    "publishTime": "2026-11-30T20:00:00Z",
    "orderingKey": "product_123",
    "attributes": {
        "event_type": "STOCK_CHANGED"
    },
    "data": "<serialized event payload>"
}
```

A **subscription** is a persistent, named resource that represents an application's interest in receiving messages from a particular topic. A topic can have multiple subscriptions, but each subscription belongs to exactly one topic. A subscription can be seen as **one logical consumer application**. For example, if two separate downstream systems both want to subscribe to the topic `order_events`, each of them get their own subscription. This allows independent processing and scaling (fan-out) per downstream system. Furthermore, subscribers may consume from multiple subscriptions. 

As mentioned earlier, the message delivery state is handled on the server side. This requires the server to know which messages were successfully received and processed by the subscribers. Subscribers communicate their progress by **acknowledging individual messages**:
```py
def callback(message):
    try:
        process_event(message.data)
        message.ack()
    except Exception:
        message.nack()
```
![Pub/Sub Delivery State Lifecycle](../../../assets/infrastructure/01_real_time_systems/pubsub_delivery_lifecycle.png)

When a message times out or the server receives an explicit NACK, the server can retry the message. This is how Pub/Sub handles failure recovery without consumer efforts.

There are two main types of subscriptions. The first one is called a **pull subscription (StreamingPull)**. Subscribers initiate a long-lived, bidirectional gRPC stream to Pub/Sub. Once the stream is established Pub/Sub continuously sends messages as they become available to the subscriber.   
![Pub/Sub Pull Subscription](../../../assets/infrastructure/01_real_time_systems/pubsub_pull_subscription.png)

The other type is called a **push subscription**. The subscriber exposes a standard HTTP endpoint and whenever Pub/Sub wants to deliver a message, it initiates an HTTP POST request to that endpoint. 
![Pub/Sub Push Subscription](../../../assets/infrastructure/01_real_time_systems/pubsub_push_subscription.png)

### 2.4 Delivery Semantics 

Actually processing the record of an event and persisting the information that the record has been processed are two separate operations:

```py
# Kafka Handler
def handle_event_kafka(event: Event):
    process(event) # Do something with the event
    commit(event.ID) # Tell Kafka to commit the record

# Pub/Sub Handler
def handle_event_pubsub(message: Message):
    process(message)
    message.ack()
```

These two operations not being atomic means that we can end up in a state where a process completes, but the system crashes before the record is committed/acknowledged. Kafka resumes from the latest committed offset. 

![Kafka Delivery Semantics](../../../assets/infrastructure/01_real_time_systems/kafka_delivery_semantics.png)

Similarly, in Pub/Sub, the subscription does not know whether the subscriber has actually processed the event it does not receive an acknowledgement. Both examples can lead to situations where the same event is processed more than once. Depending on the operation this can be problematic.


**At-most-once delivery** is useful when occasional data loss is acceptable and processing duplicate events is undesirable. At-most-once delivery is achieved by committing first and only then processing the event. In this order, it is impossible that an uncommitted event has already been processed. 

```py
def at_most_once(event: Event):
    commit(event.ID)
    process(event)
```

**At-least-once delivery** is useful when data loss is unacceptable and duplicate processing can be tolerated or handled explicitly. It is achieved by processing the event before committing.
```py
def at_least_once(event: Event):
    process(event)
    commit(event.ID)
```

**Exactly-once-delivery** is not achievable over an unreliable network. A sender that does not get an acknowledgement does not know whether the receiver actually processed the event. Retransmitting the event could mean duplicate processing. Not retransmitting could mean a lost event. While exactly-once-delivery is not achievable, an **exactly-once effect** often is. The central idea is that a record may be delivered multiple times, but its observable consequences are as if the record had only been processed once. A way to achieve this on the consumer-side is by having an **idempotent consumer**. An idempotent consumer carries out an idempotent operation. I.e., an operation whose output is the same regardless of how often it was performed. For example, overriding a DB entry with a static value. Whether we set the column `STOCK_STATUS` to `sold_out` a single time or fifty times does not change the outcome. Thus, combining an idempotent consumer with at-least-once delivery give us an exactly-once effect. 


![Exactly Once Effect](../../../assets/infrastructure/01_real_time_systems/exactly_once_effect.png)

Duplicates can also arise from the




### 2.5 Getting Events out of Databases

