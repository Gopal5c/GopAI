
from sqlalchemy import text
from database import engine

with engine.begin() as connection:
    connection.execute(
        text("""
            ALTER TABLE conversations
            ADD COLUMN IF NOT EXISTS is_locked BOOLEAN
            NOT NULL DEFAULT FALSE;
        """)
    )

print("Lock column added successfully!")
