from pymongo import MongoClient
from bson.objectid import ObjectId

client = MongoClient("mongodb://localhost:27017/")
db = client["library_db"]
transactions_col = db["transactions"]

# Find all transactions where book_id is ObjectId
for txn in transactions_col.find({"book_id": {"$type": "objectId"}}):
    book_id_str = str(txn["book_id"])
    transactions_col.update_one(
        {"_id": txn["_id"]},
        {"$set": {"book_id": book_id_str}}
    )
    print(f"Fixed transaction {txn['_id']}: {txn['book_id']} → {book_id_str}")

print("✅ All transactions now use string book_id")