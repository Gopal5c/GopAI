from database import test_connection

try:
    result = test_connection()
    print("GopAI database connected successfully!")
    print(result)

except Exception as error:
    print("Database connection failed!")
    print(error)