# Data Preparation Project

A project for bulk importing JSONL files into MongoDB.

## Features

- **PyMongo-based**: Works without MongoDB replica set
- **Batch Processing**: Efficient batch insertion in units of 1,000
- **Progress Display**: Real-time progress bar using tqdm
- **Logging**: File and console logging support
- **Error Handling**: Automatically falls back to individual inserts when batch fails

## Setup Instructions

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

Required packages:
- `python-dotenv`: Environment variable management
- `pymongo`: MongoDB driver
- `tqdm`: Progress bar display

### 2. Environment Variables

Create a `.env` file in the project root and set `DATABASE_URL`:

```
DATABASE_URL="mongodb://localhost:27017/mydb"
```

Or if using MongoDB Atlas:

```
DATABASE_URL="mongodb+srv://username:password@cluster.mongodb.net/dbname"
```

### 3. Import Data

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

### `import_data.py`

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

You can adjust the batch size by modifying the `BATCH_SIZE` variable in the `import_data.py` file:

```python
BATCH_SIZE = 1000  # Default: 1,000
```

Larger batch sizes provide faster insertion speeds but increase memory usage.

## Notes

- MongoDB replica set is not required (uses PyMongo's `insert_many`)
- Optimized for large-scale data processing
- All operations are logged to the `import.log` file
