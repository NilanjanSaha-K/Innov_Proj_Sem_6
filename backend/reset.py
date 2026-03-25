import os
from dotenv import load_dotenv
from pymongo import MongoClient
import uuid
from werkzeug.security import generate_password_hash
import datetime

load_dotenv()
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "innovativeproject")
client = MongoClient(MONGO_URI)
db = client[MONGO_DB_NAME]

email = "nilanjansaha2345@gmail.com"
password = "nilanjan123"

# Remove any existing user
db.users.delete_many({"email": email})

# Create the user freshly
db.users.insert_one({
    "uid": str(uuid.uuid4()),
    "email": email,
    "password": generate_password_hash(password),
    "displayName": "Nilanjan",
    "role": "ADMIN",
    "created_at": datetime.datetime.now()
})
print(f"Created/Reset {email} with password: {password}")
