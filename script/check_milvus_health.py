from pymilvus import connections
from dotenv import load_dotenv
import os
import logging

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

try:
    connections.connect(
        alias="default",
        host=os.getenv("MILVUS_HOST"),
        port=os.getenv("MILVUS_PORT")
    )
    logger.info("Milvus is healthy")
except Exception as e:
    logger.error(f"Milvus is NOT healthy: {e}")
    exit(1)