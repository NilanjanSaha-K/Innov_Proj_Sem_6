import os
from dotenv import load_dotenv
from pymongo import MongoClient
import uuid
from werkzeug.security import generate_password_hash
import datetime

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "agent_hub_db")

client = MongoClient(MONGO_URI)
db = client[MONGO_DB_NAME]

email = input("Enter Admin Email: ")
password = input("Enter Admin Password: ")
name = input("Enter Admin Display Name: ")

# Check if user exists
if db.users.find_one({"email": email}):
    print(f"User {email} already exists! Updating password and ensuring ADMIN role.")
    db.users.update_one(
        {"email": email},
        {"$set": {
            "password": generate_password_hash(password),
            "role": "ADMIN"
        }}
    )
    print("✅ User updated successfully!")
else:
    user_doc = {
        "uid": str(uuid.uuid4()),
        "email": email,
        "password": generate_password_hash(password),
        "displayName": name,
        "role": "ADMIN",
        "created_at": datetime.datetime.now()
    }
    db.users.insert_one(user_doc)
    print(f"✅ User {email} created successfully as ADMIN!")
