from database import create_tables

try:
    create_tables()
    print("GopAI database tables created successfully!")

except Exception as error:
    print("Table creation failed!")
    print(error)