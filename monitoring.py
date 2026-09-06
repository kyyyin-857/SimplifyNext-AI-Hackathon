import time
import logging

# Configure OpenTelemetry/CloudWatch compatible logger
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("PantryPal")

def log_agent_turn(prompt: str, response: str, latency: float):
    """
    Logs agent interactions with timing metrics for OpenTelemetry/CloudWatch ingestion.
    """
    logger.info(f"[PROMPT]: {prompt}")
    logger.info(f"[LATENCY]: {latency:.2f}s")
    logger.info(f"[RESPONSE]: {response[:100]}...")
