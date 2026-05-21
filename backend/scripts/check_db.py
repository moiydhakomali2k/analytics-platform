import asyncio
from sqlalchemy import text
from app.db.session import engine


async def main():
    async with engine.connect() as conn:
        r = await conn.execute(
            text("SELECT tablename FROM pg_tables WHERE schemaname='public'")
        )
        tables = [row[0] for row in r]
        print("Tables:", tables)
        try:
            v = await conn.execute(text("SELECT version_num FROM alembic_version"))
            print("Alembic version:", list(v))
        except Exception as e:
            print("Alembic version table:", e)


if __name__ == "__main__":
    asyncio.run(main())
