"""
JSONL 파일을 MongoDB에 batch insert하는 스크립트
PyMongo를 사용하여 replica set 없이도 동작하도록 함
"""
import json
import os
import logging
from typing import Any
from pymongo import MongoClient
from bson import ObjectId
from datetime import datetime
from dotenv import load_dotenv
from tqdm import tqdm

# .env 파일 로드
load_dotenv()

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('import.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

BATCH_SIZE = 1000


def count_lines(file_path: str) -> int:
    """JSONL 파일의 총 라인 수를 계산"""
    logger.info(f"파일 라인 수 계산 중: {file_path}")
    with open(file_path, 'r', encoding='utf-8') as f:
        count = sum(1 for _ in f)
    logger.info(f"총 {count:,}개 라인 발견")
    return count


def load_jsonl(file_path: str):
    """JSONL 파일을 한 줄씩 읽어서 generator로 반환"""
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def transform_data(data: dict[str, Any]) -> dict[str, Any]:
    """JSONL 데이터를 MongoDB Book 문서 형식으로 변환"""
    now = datetime.utcnow()
    return {
        '_id': ObjectId(),  # MongoDB가 자동 생성하도록 할 수도 있음
        'title': data.get('title', ''),
        'author': data.get('author', ''),
        'year': data.get('year'),
        'pages': data.get('pages'),
        'category': data.get('category', []),
        'description': data.get('description', ''),
        'summary': data.get('summary', ''),
        'embedding_text': data.get('embedding_text', ''),
        'createdAt': now,
        'updatedAt': now,
    }


def batch_insert(collection, batch: list[dict[str, Any]]):
    """배치 단위로 데이터 삽입 (PyMongo 사용, replica set 불필요)"""
    try:
        # bulk insert 사용 (replica set 불필요)
        result = collection.insert_many(batch, ordered=False)
        return len(result.inserted_ids), 0
    except Exception as e:
        # 일부 실패 시 개별 삽입으로 fallback
        logger.warning(f"Batch insert error: {e}, 개별 삽입으로 전환")
        success_count = 0
        error_count = 0
        for item in batch:
            try:
                collection.insert_one(item)
                success_count += 1
            except Exception as item_error:
                error_count += 1
                logger.error(f"Failed to insert item: {item.get('title', 'unknown')}, error: {item_error}")
        return success_count, error_count


def main():
    """메인 함수"""
    jsonl_path = os.path.join('data', 'refined_data.jsonl')
    
    if not os.path.exists(jsonl_path):
        logger.error(f"파일을 찾을 수 없습니다: {jsonl_path}")
        return
    
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        logger.error("DATABASE_URL 환경 변수가 설정되지 않았습니다.")
        return
    
    # 총 라인 수 계산
    total_lines = count_lines(jsonl_path)
    
    # PyMongo 클라이언트 생성
    logger.info("MongoDB 연결 중...")
    client = MongoClient(database_url)
    
    try:
        # 데이터베이스와 컬렉션 가져오기
        # DATABASE_URL에서 데이터베이스 이름 추출
        db_name = database_url.split('/')[-1].split('?')[0]
        db = client[db_name]
        collection = db['Book']
        
        logger.info(f"데이터베이스: {db_name}, 컬렉션: Book")
        logger.info(f"배치 크기: {BATCH_SIZE:,}개")
        logger.info(f"데이터 import 시작: {jsonl_path}")
        
        batch: list[dict[str, Any]] = []
        total_inserted = 0
        total_errors = 0
        
        # tqdm으로 진행률 표시
        with tqdm(total=total_lines, desc="데이터 처리", unit="개", ncols=100) as pbar:
            for data in load_jsonl(jsonl_path):
                try:
                    transformed = transform_data(data)
                    batch.append(transformed)
                    
                    # 배치 크기에 도달하면 삽입
                    if len(batch) >= BATCH_SIZE:
                        inserted, errors = batch_insert(collection, batch)
                        total_inserted += inserted
                        total_errors += errors
                        
                        # 진행률 업데이트
                        pbar.update(BATCH_SIZE)
                        pbar.set_postfix({
                            '삽입': f"{total_inserted:,}",
                            '오류': f"{total_errors:,}",
                            '배치': len(batch)
                        })
                        
                        batch = []
                except Exception as e:
                    logger.error(f"데이터 변환 오류: {e}")
                    total_errors += 1
                    pbar.update(1)
            
            # 남은 데이터 삽입
            if batch:
                inserted, errors = batch_insert(collection, batch)
                total_inserted += inserted
                total_errors += errors
                pbar.update(len(batch))
                pbar.set_postfix({
                    '삽입': f"{total_inserted:,}",
                    '오류': f"{total_errors:,}"
                })
        
        logger.info(f"\n{'='*60}")
        logger.info(f"완료: 총 {total_lines:,}개 처리")
        logger.info(f"성공: {total_inserted:,}개 삽입")
        logger.info(f"실패: {total_errors:,}개")
        logger.info(f"성공률: {(total_inserted/total_lines*100):.2f}%")
        logger.info(f"{'='*60}")
        
    except Exception as e:
        logger.error(f"치명적 오류 발생: {e}", exc_info=True)
        raise
    finally:
        client.close()
        logger.info("MongoDB 연결 종료")


if __name__ == '__main__':
    main()
