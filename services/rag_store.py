# services/rag_store.py
import json
import logging
import httpx
from services.mcp_postgres import get_pool
 
logger = logging.getLogger(__name__)
 
EMBED_MODEL = "nomic-embed-text"
OLLAMA_URL = "http://localhost:11434/api/embeddings"
 
 
async def setup_pgvector():
    """Создаёт таблицу и индекс если не существуют."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id          SERIAL PRIMARY KEY,
                content     TEXT NOT NULL,
                source      TEXT DEFAULT '',
                embedding   vector(768),
                created_at  TIMESTAMPTZ DEFAULT NOW()
            )
        """)
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS documents_embedding_idx
            ON documents USING ivfflat (embedding vector_cosine_ops)
            WITH (lists = 50)
        """)
    logger.info("pgvector таблица готова")
 
 
async def get_embedding(text: str) -> list[float]:
    """Получает эмбеддинг через Ollama."""
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(OLLAMA_URL, json={
            "model": EMBED_MODEL,
            "prompt": text
        })
        r.raise_for_status()
        return r.json()["embedding"]
 
 
async def add_document(content: str, source: str = "") -> int:
    """Добавляет документ в базу с векторным эмбеддингом."""
    try:
        embedding = await get_embedding(content)
        vec = json.dumps(embedding)
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO documents (content, source, embedding)
                   VALUES ($1, $2, $3::vector)
                   RETURNING id""",
                content, source, vec
            )
        logger.info(f"Документ добавлен: id={row['id']}, source={source}")
        return row["id"]
    except Exception as e:
        logger.error(f"add_document ошибка: {e}")
        raise
 
 
async def search_documents(query: str, top_k: int = 5, min_score: float = 0.5) -> list[dict]:
    """Ищет похожие документы по векторному сходству."""
    try:
        embedding = await get_embedding(query)
        vec = json.dumps(embedding)
        pool = await get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT id, content, source,
                          1 - (embedding <=> $1::vector) AS score
                   FROM documents
                   WHERE 1 - (embedding <=> $1::vector) >= $2
                   ORDER BY embedding <=> $1::vector
                   LIMIT $3""",
                vec, min_score, top_k
            )
        return [dict(r) for r in rows]
    except Exception as e:
        logger.error(f"search_documents ошибка: {e}")
        return []
 
 
async def get_rag_context(query: str, top_k: int = 5) -> str:
    """Возвращает контекст для RAG промпта."""
    results = await search_documents(query, top_k=top_k)
    if not results:
        return ""
    context = "Найденные документы:\n\n"
    for i, r in enumerate(results, 1):
        score_pct = int(r["score"] * 100)
        context += f"[{i}] (релевантность {score_pct}%) {r['content']}\n\n"
    return context
 
 
async def count_documents() -> int:
    """Считает количество документов в базе."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            return await conn.fetchval("SELECT COUNT(*) FROM documents")
    except Exception:
        return 0
 