# Data Preparation Project

A project for bulk importing JSONL files into MongoDB and managing Milvus vector database.

## Features

- **PyMongo-based**: Works without MongoDB replica set
- **Batch Processing**: Efficient batch insertion in units of 1,000
- **Progress Display**: Real-time progress bar using tqdm
- **Logging**: File and console logging support
- **Error Handling**: Automatically falls back to individual inserts when batch fails
- **Milvus Integration**: Docker Compose setup for Milvus vector database
- **Health Checks**: Script to verify Milvus connection status

## Setup Instructions

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

Required packages:
- `python-dotenv`: Environment variable management
- `pymongo`: MongoDB driver
- `tqdm`: Progress bar display
- `pymilvus`: Milvus Python client

### 2. Environment Variables

Create a `.env` file in the project root and set the following variables:

```
# MongoDB
DATABASE_URL="mongodb://localhost:27017/mydb"

# Milvus
MILVUS_HOST="localhost"
MILVUS_PORT="19530"
```

Or if using MongoDB Atlas:

```
DATABASE_URL="mongodb+srv://username:password@cluster.mongodb.net/dbname"
```

### 3. Milvus Setup

#### Start Milvus with Docker Compose

Navigate to the Milvus directory and start the services:

```bash
cd database/milvus
docker-compose up -d
```

This will start the following services:
- **etcd**: Metadata storage (port 2379)
- **minio**: Object storage (ports 9000, 9001)
- **milvus**: Vector database (ports 19530, 9091)
- **attu**: Milvus management UI (port 3000)

#### Check Milvus Health

Run the health check script to verify Milvus is running correctly:

```bash
python script/check_milvus_health.py
```

The script will:
- Connect to Milvus using the configured host and port
- Log the connection status
- Exit with code 0 if healthy, 1 if unhealthy

#### Access Milvus Management UI

Open your browser and navigate to:
```
http://localhost:3000
```

#### Stop Milvus Services

To stop all Milvus services:

```bash
cd database/milvus
docker-compose down
```

To stop and remove volumes (⚠️ this will delete all data):

```bash
cd database/milvus
docker-compose down -v
```

### 4. Import Data

```bash
python import_data.py
```

The script performs the following:
1. Reads the `data/refined_data.jsonl` file
2. Calculates the total number of lines in the file
3. Connects to MongoDB
4. Inserts data in batches with tqdm progress display
5. Saves logs to the `import.log` file

## Script Description

### `script/import_data.py`

A script that reads JSONL files and performs batch insertion into MongoDB.

**Key Features:**
- **Batch Size**: Adjustable via the `BATCH_SIZE` variable (default: 1,000)
- **Progress Display**: Uses tqdm to show real-time progress, insertion count, and error count
- **Logging**: 
  - Real-time log output to console
  - All logs saved to `import.log` file
- **Error Handling**: 
  - Automatically falls back to individual inserts when batch insertion fails
  - Tracks and logs insertion failures for each item

**Output Example:**
```
Data processing: 45%|████████████          | 742,755/1,650,567 [05:23<06:34, inserted=742,755, errors=0]
```

**Final Statistics:**
```
============================================================
Complete: Total 1,650,567 processed
Success: 1,650,567 inserted
Failed: 0
Success Rate: 100.00%
============================================================
```

## Configuration

### Adjusting Batch Size

You can adjust the batch size by modifying the `BATCH_SIZE` variable in the `script/import_data.py` file:

```python
BATCH_SIZE = 1000  # Default: 1,000
```

Larger batch sizes provide faster insertion speeds but increase memory usage.

### `script/check_milvus_health.py`

A script to check the health status of the Milvus connection.

**Usage:**
```bash
python script/check_milvus_health.py
```

**What it does:**
- Connects to Milvus using environment variables (`MILVUS_HOST`, `MILVUS_PORT`)
- Logs connection status
- Exits with appropriate exit codes (0 for success, 1 for failure)

**Output Example:**
```
2024-01-01 12:00:00,000 - INFO - Milvus is healthy
```

## Project Structure

```
data-preparation/
├── data/
│   └── refined_data.jsonl
├── database/
│   └── milvus/
│       ├── docker-compose.yaml
│       └── volumes/
├── script/
│   ├── import_data.py
│   └── check_milvus_health.py
├── requirements.txt
├── README.md
└── .env
```

## Notes

- MongoDB replica set is not required (uses PyMongo's `insert_many`)
- Optimized for large-scale data processing
- All operations are logged to the `import.log` file
- Milvus services run in Docker containers and require Docker and Docker Compose
- Milvus data is persisted in `database/milvus/volumes/` directory