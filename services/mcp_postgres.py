import asyncpg
import logging
import csv
import io
import config
 
logger = logging.getLogger(__name__)
 
ROLE_PERMISSIONS = {
    "student": ["get_user_stats"],
    "teacher": ["get_user_stats", "query_users"],
    "admin":   ["get_user_stats", "query_users", "export_to_csv"]
}
 
# Пул соединений — создаётся один раз при первом запросе
_pool: asyncpg.Pool = None
 
async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(
            config.DB_URL,
            min_size=1,
            max_size=5
        )
    return _pool
 
async def get_user_role(user_id: int) -> str:
    if user_id in [8520286247, 5900952381]:
        return "admin"
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow("SELECT role FROM users WHERE user_id = $1", user_id)
            if row:
                return row["role"]
    except Exception as e:
        logger.error(f"get_user_role ошибка: {e}")
    return "student"
 
def check_permission(role: str, action: str) -> bool:
    return action in ROLE_PERMISSIONS.get(role, [])
 
async def query_users(user_id: int) -> str:
    role = await get_user_role(user_id)
    if not check_permission(role, "query_users"):
        return f"⛔ Доступ запрещён. Ваша роль: {role}. Нужна роль: teacher или admin."
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT user_id, username, full_name, message_count, role, last_active "
                "FROM users ORDER BY message_count DESC"
            )
        if not rows:
            return "Пользователей пока нет."
        result = "👥 Пользователи:\n\n"
        for r in rows:
            result += f"• {r['full_name']} (@{r['username']}) — {r['message_count']} сообщений [{r['role']}]\n"
        return result
    except Exception as e:
        logger.error(f"query_users ошибка: {e}")
        return f"Ошибка БД: {e}"
 
async def get_user_stats(user_id: int, target_id: int = None) -> str:
    role = await get_user_role(user_id)
    if not check_permission(role, "get_user_stats"):
        return f"⛔ Доступ запрещён. Ваша роль: {role}."
    check_id = target_id if target_id else user_id
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow("SELECT * FROM users WHERE user_id = $1", check_id)
        if not row:
            return "Пользователь не найден."
        return (
            f"📊 Статистика:\n"
            f"Имя: {row['full_name']}\n"
            f"Username: @{row['username']}\n"
            f"Роль: {row['role']}\n"
            f"Сообщений: {row['message_count']}\n"
            f"Регистрация: {row['created_at'].strftime('%d.%m.%Y')}\n"
            f"Последняя активность: {row['last_active'].strftime('%d.%m.%Y %H:%M')}"
        )
    except Exception as e:
        logger.error(f"get_user_stats ошибка: {e}")
        return f"Ошибка БД: {e}"
 
async def export_to_csv(user_id: int) -> str:
    role = await get_user_role(user_id)
    if not check_permission(role, "export_to_csv"):
        return f"⛔ Доступ запрещён. Ваша роль: {role}. Нужна роль: admin."
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch("SELECT * FROM users ORDER BY created_at")
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["id", "user_id", "username", "full_name", "role", "message_count", "created_at", "last_active"])
        for r in rows:
            writer.writerow([r["id"], r["user_id"], r["username"], r["full_name"],
                             r["role"], r["message_count"], r["created_at"], r["last_active"]])
        return output.getvalue()
    except Exception as e:
        logger.error(f"export_to_csv ошибка: {e}")
        return f"Ошибка БД: {e}"
 
async def upsert_user(user_id: int, username: str, full_name: str):
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute("""
                INSERT INTO users (user_id, username, full_name, message_count, last_active)
                VALUES ($1, $2, $3, 1, NOW())
                ON CONFLICT (user_id) DO UPDATE
                SET message_count = users.message_count + 1,
                    last_active = NOW(),
                    username = $2,
                    full_name = $3
            """, user_id, username, full_name)
    except Exception as e:
        logger.error(f"upsert_user ошибка: {e}")