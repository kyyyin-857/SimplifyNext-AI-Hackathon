# SimplifyNext AI Hackathon
agent_v2.py (AI Orchestration & Tool Engine): Configures the reasoning agent powered by Amazon Bedrock (Claude 3.5 Sonnet) and Strands. Registers tool functions for inventory querying, meal planning, DynamoDB state management, user dietary memory, and autonomous grocery cart fulfillment.

app.py (Interactive Streamlit Dashboard): Serves as the primary user interface. Implements a responsive 3-column dashboard that provides real-time pantry inventory visibility, an interactive chat interface with the AI assistant, and a live cart preview with one-click supermarket checkout.

grocery_api.py (Supermarket Fulfillment Client): Simulates an online grocery store integration (FairPrice / RedMart). Implements catalog search, budget-aware cart staging, checkout processing, and persistence of confirmed orders to AWS DynamoDB.

monitoring_api.py (Telemetry & Observability): Tracks agent performance, system latency, and interaction telemetry across prompt turns, logging operational metrics for debugging and system evaluation.
