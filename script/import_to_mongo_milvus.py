import json
import logging
import os
from datetime import datetime
from typing import Any

from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.collection import Collection as MongoCollection
from pymilvus import (
    Collection,
    CollectionSchema,
    DataType,
    FieldSchema,
    connections,
    utility,
)
from sentence_transformers import SentenceTransformer
from tqdm import tqdm

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

DEFAULT_JSONL_PATH = os.path.join("data", "refined_data.jsonl")
DEFAULT_MILVUS_COLLECTION = "book_embeddings"
DEFAULT_MONGO_COLLECTION = "book_records"
DEFAULT_BATCH_SIZE = 64
DEFAULT_LIMIT = 10_000
DEFAULT_MODEL_NAME = "sentence-transformers/all-mpnet-base-v2"  # 768-dim


def load_jsonl_stream(file_path: str, limit: int):
    """Yield JSON objects from JSONL without loading the full file."""
    count = 0
    with open(file_path, "r", encoding="utf-8") as file:
        for line in file:
            if count >= limit:
                break
            line = line.strip()
            if not line:
                continue
            yield json.loads(line)
            count += 1


def get_mongo_client() -> MongoClient:
    mongo_uri = os.getenv("MONGODB_URI") or os.getenv("DATABASE_URL")
    if not mongo_uri:
        raise ValueError("MONGODB_URI (or DATABASE_URL) is not set in .env")
    client = MongoClient(mongo_uri)
    client.admin.command("ping")
    logger.info("MongoDB connection check passed")
    return client


def get_mongo_database_name(mongo_uri: str) -> str:
    # mongodb://.../<db_name>?...
    db_name = mongo_uri.rsplit("/", maxsplit=1)[-1].split("?", maxsplit=1)[0]
    if not db_name:
        raise ValueError("Database name is missing in MONGODB_URI")
    return db_name


def connect_milvus() -> None:
    milvus_host = os.getenv("MILVUS_HOST")
    milvus_port = os.getenv("MILVUS_PORT")
    if not milvus_host or not milvus_port:
        raise ValueError("MILVUS_HOST and MILVUS_PORT must be set in .env")

    connections.connect(alias="default", host=milvus_host, port=milvus_port)
    utility.list_collections()
    logger.info("Milvus connection check passed")


def get_or_create_milvus_collection(collection_name: str, vector_dim: int) -> Collection:
    if utility.has_collection(collection_name):
        collection = Collection(name=collection_name)
        schema_dim = next(
            (
                field.params.get("dim")
                for field in collection.schema.fields
                if field.name == "embedding"
            ),
            None,
        )
        if schema_dim != vector_dim:
            raise ValueError(
                f"Existing Milvus collection dim is {schema_dim}, but embedding dim is {vector_dim}."
            )
        return collection

    fields = [
        FieldSchema(
            name="mongo_id",
            dtype=DataType.VARCHAR,
            is_primary=True,
            auto_id=False,
            max_length=24,
        ),
        FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=vector_dim),
    ]
    schema = CollectionSchema(fields=fields, description="Book embedding vectors")
    collection = Collection(name=collection_name, schema=schema)
    collection.create_index(
        field_name="embedding",
        index_params={
            "metric_type": "COSINE",
            "index_type": "IVF_FLAT",
            "params": {"nlist": 1024},
        },
    )
    logger.info("Created Milvus collection '%s' with dim=%s", collection_name, vector_dim)
    return collection


def prepare_mongo_document(raw: dict[str, Any]) -> dict[str, Any]:
    now = datetime.utcnow()
    return {
        "title": raw.get("title", ""),
        "author": raw.get("author", ""),
        "year": raw.get("year"),
        "pages": raw.get("pages"),
        "category": raw.get("category", []),
        "description": raw.get("description", ""),
        "summary": raw.get("summary", ""),
        "embedding_text": raw.get("embedding_text", ""),
        "createdAt": now,
        "updatedAt": now,
    }


def process_batch(
    mongo_collection: MongoCollection,
    milvus_collection: Collection,
    model: SentenceTransformer,
    records: list[dict[str, Any]],
) -> int:
    mongo_docs = [prepare_mongo_document(item) for item in records]
    mongo_result = mongo_collection.insert_many(mongo_docs, ordered=True)
    mongo_ids = [str(_id) for _id in mongo_result.inserted_ids]

    embedding_texts = [doc.get("embedding_text", "") for doc in mongo_docs]
    vectors = model.encode(
        embedding_texts,
        batch_size=min(64, len(embedding_texts)),
        convert_to_numpy=True,
        show_progress_bar=False,
        normalize_embeddings=True,
    )
    vector_list = vectors.tolist()

    milvus_collection.insert([mongo_ids, vector_list])
    return len(mongo_ids)


def main() -> None:
    jsonl_path = os.getenv("REFINED_DATA_JSONL_PATH", DEFAULT_JSONL_PATH)
    if not os.path.exists(jsonl_path):
        raise FileNotFoundError(f"JSONL file not found: {jsonl_path}")

    process_limit = int(os.getenv("PROCESS_LIMIT", str(DEFAULT_LIMIT)))
    batch_size = int(os.getenv("INGEST_BATCH_SIZE", str(DEFAULT_BATCH_SIZE)))
    model_name = os.getenv("EMBEDDING_MODEL_NAME", DEFAULT_MODEL_NAME)
    milvus_collection_name = os.getenv("MILVUS_COLLECTION_NAME", DEFAULT_MILVUS_COLLECTION)
    mongo_collection_name = os.getenv("MONGO_COLLECTION_NAME", DEFAULT_MONGO_COLLECTION)

    logger.info("Loading embedding model: %s", model_name)
    model = SentenceTransformer(model_name)
    vector_dim = model.get_sentence_embedding_dimension()
    if vector_dim is None:
        raise ValueError("Failed to infer embedding dimension from model")
    logger.info("Embedding dimension: %s", vector_dim)

    connect_milvus()
    milvus_collection = get_or_create_milvus_collection(milvus_collection_name, vector_dim)

    mongo_uri = os.getenv("MONGODB_URI") or os.getenv("DATABASE_URL")
    if not mongo_uri:
        raise ValueError("MONGODB_URI (or DATABASE_URL) is not set in .env")
    mongo_client = get_mongo_client()
    db_name = get_mongo_database_name(mongo_uri)
    mongo_collection = mongo_client[db_name][mongo_collection_name]

    logger.info(
        "Start ingest: file=%s limit=%s batch_size=%s mongo_collection=%s milvus_collection=%s",
        jsonl_path,
        process_limit,
        batch_size,
        mongo_collection_name,
        milvus_collection_name,
    )

    processed = 0
    current_batch: list[dict[str, Any]] = []

    try:
        with tqdm(total=process_limit, desc="Ingest", unit="records", ncols=100) as pbar:
            for item in load_jsonl_stream(jsonl_path, process_limit):
                current_batch.append(item)
                if len(current_batch) >= batch_size:
                    inserted = process_batch(mongo_collection, milvus_collection, model, current_batch)
                    processed += inserted
                    pbar.update(inserted)
                    pbar.set_postfix({"processed": f"{processed:,}"})
                    current_batch = []

            if current_batch:
                inserted = process_batch(mongo_collection, milvus_collection, model, current_batch)
                processed += inserted
                pbar.update(inserted)
                pbar.set_postfix({"processed": f"{processed:,}"})

        milvus_collection.flush()
        logger.info("Completed ingest. Total processed: %s", f"{processed:,}")
    finally:
        mongo_client.close()
        connections.disconnect("default")
        logger.info("MongoDB and Milvus connections closed")


if __name__ == "__main__":
    main()
