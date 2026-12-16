
from sqlalchemy import text
from database import engine

with engine.begin() as connection:
    connection.execute(
        text("""
            ALTER TABLE conversations
            ADD COLUMN IF NOT EXISTS lock_pin_hash VARCHAR(255);
        """)
    )

print("Lock PIN hash column added successfully!")
