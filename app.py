from flask import Flask, jsonify, request
from flask_cors import CORS
from pymongo import MongoClient
from bson.objectid import ObjectId
from bson.errors import InvalidId
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
import pandas as pd
import os
from email.message import EmailMessage
import smtplib

app = Flask(__name__, static_folder="static")
CORS(app)

# =====================================================
# MongoDB Connection
# =====================================================
client = MongoClient("mongodb://localhost:27017/")
db = client["library_db"]

users_col = db["users"]
books_col = db["books"]
members_col = db["members"]
transactions_col = db["transactions"]

FINE_PER_DAY = 5  # ₹5 per day late fine

# =====================================================
# GMAIL SMTP CONFIGURATION
# =====================================================
EMAIL_ADDRESS = "nubiyafathima0@gmail.com"
EMAIL_PASSWORD = "ihnp joti bttl myyj".replace(" ", "")
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587

# =====================================================
# EMAIL SENDING FUNCTION
# =====================================================
def send_email(to_email, subject, message):
    try:
        to_email = to_email.strip()
        if not to_email or "@" not in to_email:
            raise ValueError(f"Invalid email address: {to_email}")

        msg = EmailMessage()
        msg["From"] = EMAIL_ADDRESS
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.set_content(message)

        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
            server.send_message(msg)
        
        print(f"✅ Email sent successfully to {to_email}")
        return True
    except Exception as e:
        print(f"❌ Email failed for {to_email}: {str(e)}")
        return False

# =====================================================
# Helpers
# =====================================================
def serialize(doc):
    """Safely convert MongoDB document to JSON-serializable dict"""
    if "_id" in doc:
        doc["_id"] = str(doc["_id"])
    doc.setdefault("book_id", 0)
    doc.setdefault("title", "Untitled")
    doc.setdefault("author", "Unknown")
    doc.setdefault("genre", "General")
    doc.setdefault("isbn", "")
    doc.setdefault("status", "available")
    return doc

def days_late(due_date):
    try:
        due = datetime.strptime(due_date, "%Y-%m-%d")
        return max((datetime.now() - due).days, 0)
    except (ValueError, TypeError):
        return 0

def get_next_member_id():
    last = members_col.find_one(sort=[("member_id", -1)])
    return (last["member_id"] + 1) if last and "member_id" in last else 1001

def get_next_book_id():
    """Generate next sequential book_id (unique per physical copy)"""
    last = books_col.find_one(sort=[("book_id", -1)])
    return (last["book_id"] + 1) if last and "book_id" in last else 1001

# =====================================================
# ✅ FIXED EXCEL IMPORT - CORRECTLY READS ENGINEERING BOOKS
# =====================================================
def import_books_from_excel():
    file_path = "Engineering_Genre_Books_300.xlsx"
    
    if not os.path.exists(file_path):
        print(f"⚠️  Excel file NOT found at: {os.path.abspath(file_path)}")
        print("💡 Tip: Place 'Engineering_Genre_Books_300.xlsx' in the same folder as app.py")
        return False

    try:
        print(f"📂 Reading Excel file: {file_path}")
        df = pd.read_excel(file_path)
        
        print(f"📊 Excel columns detected: {list(df.columns)}")
        
        df.columns = df.columns.str.strip().str.title()
        
        required = ["Title", "Author", "Genre", "Totalcopies"]
        missing = [col for col in required if col not in df.columns]
        
        if missing:
            print(f"❌ Missing required columns: {missing}")
            print("💡 Expected columns: Title, Author, Genre, TotalCopies")
            return False

        if "Totalcopies" in df.columns:
            df = df.rename(columns={"Totalcopies": "TotalCopies"})
        
        added = 0
        skipped = 0
        
        for idx, row in df.iterrows():
            try:
                title = str(row["Title"]).strip() if pd.notna(row["Title"]) else f"Untitled Book #{idx+1}"
                author = str(row["Author"]).strip() if pd.notna(row["Author"]) else "Unknown Author"
                genre = str(row["Genre"]).strip() if pd.notna(row["Genre"]) else "General"
                isbn = str(row.get("Isbn", "")).strip() if pd.notna(row.get("Isbn")) else ""
                
                copies_raw = row["TotalCopies"]
                if pd.isna(copies_raw):
                    copies = 1
                else:
                    copies = int(float(copies_raw))
                
                if copies < 1:
                    copies = 1
                
                for _ in range(copies):
                    book_doc = {
                        "book_id": get_next_book_id(),
                        "title": title,
                        "author": author,
                        "genre": genre,
                        "isbn": isbn,
                        "status": "available",
                        "imported_from_excel": True,
                        "imported_at": datetime.now()
                    }
                    books_col.insert_one(book_doc)
                    added += 1
                    
            except Exception as e:
                skipped += 1
                print(f"⚠️  Row {idx+1} skipped: {str(e)}")
                continue

        print(f"✅ SUCCESS: Imported {added} book copies from Excel")
        if skipped > 0:
            print(f"⚠️  Skipped {skipped} problematic rows")
        return True
        
    except Exception as e:
        print(f"❌ Excel import FAILED: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

# =====================================================
# Routes
# =====================================================

@app.route("/")
def home():
    return "📚 Library Management System Backend - FIXED & RUNNING"

@app.route("/api/login", methods=["POST"])
def login():
    data = request.json
    if not data or not data.get("username") or not data.get("password"):
        return jsonify({"error": "Username and password required"}), 400
        
    if data.get("username") == "admin" and data.get("password") == "admin123":
        return jsonify({"message": "Login successful", "role": "admin"}), 200

    user = users_col.find_one({"username": data["username"]})
    if user and check_password_hash(user["password"], data["password"]):
        return jsonify({"message": "Login successful", "role": user.get("role", "student")}), 200

    return jsonify({"error": "Invalid credentials"}), 401

@app.route("/api/books", methods=["GET", "POST"])
def books():
    if request.method == "POST":
        data = request.json
        if not data:
            return jsonify({"error": "No data provided"}), 400
            
        if not data.get("title") or not data.get("author") or not data.get("genre"):
            return jsonify({"error": "Missing required fields: title, author, genre"}), 400
        
        new_book = {
            "book_id": get_next_book_id(),
            "title": data["title"].strip(),
            "author": data["author"].strip(),
            "genre": data["genre"].strip(),
            "isbn": str(data.get("isbn", "")).strip(),
            "status": "available"
        }
        
        result = books_col.insert_one(new_book)
        new_book["_id"] = str(result.inserted_id)
        
        return jsonify({
            "message": "Book copy added successfully",
            "book": new_book
        }), 201
    
    books_list = []
    for book in books_col.find():
        book_data = serialize(book)
        book_str_id = str(book["_id"])
        
        if book_data.get("status") == "borrowed":
            txn = transactions_col.find_one({
                "book_id": book_str_id,
                "return_date": None
            })
            book_data["due_date"] = txn["due_date"] if txn else "—"
        else:
            book_data["due_date"] = "—"
            
        books_list.append(book_data)
    
    return jsonify(books_list), 200

@app.route("/api/books/search", methods=["GET"])
def search_books():
    q = request.args.get("q", "").strip()
    if not q:
        return jsonify([]), 200
        
    query_conditions = [
        {"title": {"$regex": q, "$options": "i"}},
        {"author": {"$regex": q, "$options": "i"}}
    ]
    if q.isdigit():
        query_conditions.append({"book_id": int(q)})
        
    books = books_col.find({"$or": query_conditions})
    return jsonify([serialize(b) for b in books]), 200

@app.route("/api/members", methods=["GET", "POST"])
def members():
    if request.method == "POST":
        data = request.json
        if not data:
            return jsonify({"error": "No data provided"}), 400
            
        if not data.get("name") or not data.get("email") or not data.get("phone"):
            return jsonify({"error": "Missing required fields: name, email, phone"}), 400
        
        if members_col.find_one({"email": data["email"].strip()}):
            return jsonify({"error": "Member with this email already exists"}), 409
        if members_col.find_one({"phone": data["phone"].strip()}):
            return jsonify({"error": "Member with this phone number already exists"}), 409
            
        new_member = {
            "member_id": get_next_member_id(),
            "name": data["name"].strip(),
            "email": data["email"].strip(),
            "phone": data["phone"].strip(),
            "max_books": 3,
            "joined_date": datetime.now().strftime("%Y-%m-%d")
        }
        result = members_col.insert_one(new_member)
        new_member["_id"] = str(result.inserted_id)
        return jsonify({"message": "Member added successfully", "member": new_member}), 201
        
    return jsonify([serialize(m) for m in members_col.find()]), 200

@app.route("/api/members/<member_id>", methods=["PUT"])
def update_member(member_id):
    try:
        obj_id = ObjectId(member_id)
    except InvalidId:
        return jsonify({"error": "Invalid member ID format"}), 400

    data = request.json
    if not data or not data.get("name") or not data.get("email") or not data.get("phone"):
        return jsonify({"error": "Missing required fields: name, email, phone"}), 400
    
    existing = members_col.find_one({"_id": {"$ne": obj_id}, "email": data["email"].strip()})
    if existing:
        return jsonify({"error": "Email already used by another member"}), 409
    existing = members_col.find_one({"_id": {"$ne": obj_id}, "phone": data["phone"].strip()})
    if existing:
        return jsonify({"error": "Phone number already used by another member"}), 409
        
    update_data = {
        "name": data["name"].strip(),
        "email": data["email"].strip(),
        "phone": data["phone"].strip()
    }
    
    result = members_col.update_one({"_id": obj_id}, {"$set": update_data})
    if result.matched_count == 0:
        return jsonify({"error": "Member not found"}), 404
    return jsonify({"message": "Member updated successfully"}), 200

@app.route("/api/members/<member_id>", methods=["DELETE"])
def delete_member(member_id):
    try:
        obj_id = ObjectId(member_id)
    except Exception:
        return jsonify({"error": "Invalid member ID format"}), 400

    member = members_col.find_one({"_id": obj_id})
    if not member:
        return jsonify({"error": "Member not found"}), 404

    numeric_member_id = member.get("member_id")
    if numeric_member_id is None:
        return jsonify({"error": "Member data corrupted (missing member_id)"}), 400

    active_borrow = transactions_col.find_one({
        "member_id": numeric_member_id,
        "return_date": None
    })
    if active_borrow:
        return jsonify({"error": "Cannot delete member with active borrowed books"}), 400

    members_col.delete_one({"_id": obj_id})
    return jsonify({"message": "Member deleted successfully"}), 200

@app.route("/api/borrow", methods=["POST"])
def borrow_book():
    data = request.json
    if not data:
        return jsonify({"error": "No data provided"}), 400
        
    try:
        book_obj_id = ObjectId(data["book_id"])
    except (InvalidId, KeyError, TypeError):
        return jsonify({"error": "Invalid book ID format"}), 400

    book = books_col.find_one({"_id": book_obj_id})
    if not book:
        return jsonify({"error": "Book not found"}), 404
    if book.get("status") != "available":
        return jsonify({"error": "Book is not available for borrowing"}), 400

    try:
        member_numeric_id = int(data["member_id"])
    except (ValueError, TypeError, KeyError):
        return jsonify({"error": "Invalid member ID (must be numeric)"}), 400

    member = members_col.find_one({"member_id": member_numeric_id})
    if not member:
        return jsonify({"error": "Member not found"}), 404

    active_count = transactions_col.count_documents({
        "member_id": member_numeric_id,
        "return_date": None
    })
    if active_count >= member.get("max_books", 3):
        return jsonify({
            "error": f"Member has reached maximum borrow limit ({member.get('max_books', 3)} books)"
        }), 400

    books_col.update_one({"_id": book_obj_id}, {"$set": {"status": "borrowed"}})
    transaction = {
        "book_id": str(book_obj_id),
        "member_id": member_numeric_id,
        "borrow_date": datetime.now().strftime("%Y-%m-%d"),
        "due_date": data.get("due_date", datetime.now().strftime("%Y-%m-%d")),
        "return_date": None,
        "fine": 0
    }
    transactions_col.insert_one(transaction)
    
    try:
        if member.get("email"):
            subject = "📚 Book Borrowed Successfully | Library Management System"
            message = f"""Dear {member['name']},

✅ Your book has been successfully borrowed:
   Title: {book['title']}
   Author: {book.get('author', 'N/A')}
   Due Date: {transaction['due_date']}

⚠️ Please return by the due date to avoid fines (₹{FINE_PER_DAY}/day).
You have {active_count + 1}/{member.get('max_books', 3)} books borrowed.

Thank you for using our library!
— Library Management System"""
            send_email(member["email"], subject, message)
    except Exception as e:
        print(f"📧 Borrow notification failed: {str(e)}")

    return jsonify({
        "message": "Book borrowed successfully",
        "transaction_id": str(transaction["_id"]) if "_id" in transaction else "N/A"
    }), 201

@app.route("/api/return/<book_id>", methods=["POST"])
def return_book(book_id):
    try:
        obj_id = ObjectId(book_id)
    except Exception:
        return jsonify({"error": "Invalid book ID format"}), 400

    txn = transactions_col.find_one({
        "book_id": str(obj_id),
        "return_date": None
    })
    if not txn:
        return jsonify({"error": "No active borrow record found for this book copy"}), 404

    late_days = days_late(txn["due_date"])
    fine = late_days * FINE_PER_DAY

    transactions_col.update_one(
        {"_id": txn["_id"]},
        {"$set": {
            "return_date": datetime.now().strftime("%Y-%m-%d"),
            "fine": fine
        }}
    )
    books_col.update_one(
        {"_id": obj_id},
        {"$set": {"status": "available"}}
    )
    
    try:
        member = members_col.find_one({"member_id": txn["member_id"]})
        book = books_col.find_one({"_id": obj_id})
        
        if member and book and member.get("email"):
            subject = "✅ Book Returned Successfully | Library Management System"
            fine_msg = f"💰 Fine payable: ₹{fine} (for {late_days} late days)" if fine > 0 else "✨ No fines - thank you for returning on time!"
            current_borrowed = transactions_col.count_documents({
                'member_id': txn['member_id'], 
                'return_date': None
            })
            
            message = f"""Dear {member['name']},

✅ Your book has been successfully returned:
   Title: {book['title']}
   Author: {book.get('author', 'N/A')}
   Return Date: {datetime.now().strftime('%Y-%m-%d')}
   {fine_msg}

📚 You currently have {current_borrowed} book(s) borrowed.
Thank you for your patronage!

— Library Management System"""
            send_email(member["email"], subject, message)
    except Exception as e:
        print(f"📧 Return notification failed: {str(e)}")

    return jsonify({
        "message": "Book returned successfully",
        "late_days": late_days,
        "fine": fine
    }), 200

@app.route("/api/books-with-return")
def books_with_return():
    books = list(books_col.find())
    enriched_books = []

    for book in books:
        book_data = serialize(book)
        book_str_id = str(book["_id"])
        
        txns = list(transactions_col.find({"book_id": book_str_id}).sort("borrow_date", -1))
        
        if txns:
            latest_txn = txns[0]
            book_data["due_date"] = latest_txn.get("due_date", "—")
            book_data["return_date"] = latest_txn.get("return_date", "Not returned") if latest_txn.get("return_date") else "Not returned"
            book_data["borrower_id"] = latest_txn.get("member_id", "—")
        else:
            book_data["due_date"] = "—"
            book_data["return_date"] = "—"
            book_data["borrower_id"] = "—"
        
        enriched_books.append(book_data)

    return jsonify(enriched_books), 200

@app.route("/api/books/<book_id>", methods=["DELETE"])
def delete_book(book_id):
    try:
        obj_id = ObjectId(book_id)
    except InvalidId:
        return jsonify({"error": "Invalid book ID format"}), 400

    book = books_col.find_one({"_id": obj_id})
    if not book:
        return jsonify({"error": "Book not found"}), 404

    active_txn = transactions_col.find_one({
        "book_id": str(obj_id),
        "return_date": None
    })
    if active_txn:
        return jsonify({"error": "Cannot delete book copy that is currently borrowed"}), 400

    books_col.delete_one({"_id": obj_id})
    transactions_col.delete_many({"book_id": str(obj_id)})
    return jsonify({"message": "Book copy deleted successfully"}), 200

# =====================================================
# ✅ CRITICAL UPDATE: Enhanced stats with quantity metrics
# =====================================================
@app.route("/api/stats")
def stats():
    # Calculate distinct titles (group by title + author)
    try:
        pipeline = [
            {"$group": {"_id": {"title": "$title", "author": "$author"}}},
            {"$count": "total"}
        ]
        result = list(books_col.aggregate(pipeline))
        distinct_titles = result[0]["total"] if result else 0
    except Exception as e:
        print(f"⚠️ Distinct titles calculation failed: {e}")
        distinct_titles = 0
    
    # Calculate total fine safely
    try:
        total_fine = sum(
            t.get("fine", 0) 
            for t in transactions_col.find({"return_date": {"$ne": None}})
        )
    except Exception as e:
        print(f"⚠️ Fine calculation failed: {e}")
        total_fine = 0

    return jsonify({
        "total_books": books_col.count_documents({}),          # Total physical copies
        "available_books": books_col.count_documents({"status": "available"}),
        "borrowed_books": books_col.count_documents({"status": "borrowed"}),
        "distinct_titles": distinct_titles,                    # NEW: Unique book titles
        "total_members": members_col.count_documents({}),
        "total_fine_collected": total_fine
    }), 200

# =====================================================
# ✅ NEW ENDPOINT: Aggregated book quantities per title
# =====================================================
@app.route("/api/books/aggregated")
def aggregated_books():
    """Returns distinct books with copy counts (total/available/borrowed)"""
    pipeline = [
        {
            "$group": {
                "_id": {
                    "title": "$title",
                    "author": "$author",
                    "genre": "$genre",
                    "isbn": "$isbn"
                },
                "total_copies": {"$sum": 1},
                "available_copies": {
                    "$sum": {"$cond": [{"$eq": ["$status", "available"]}, 1, 0]}
                },
                "borrowed_copies": {
                    "$sum": {"$cond": [{"$eq": ["$status", "borrowed"]}, 1, 0]}
                },
                "sample_book_id": {"$first": "$book_id"},
                "sample_id": {"$first": "$_id"}
            }
        },
        {
            "$project": {
                "_id": 0,
                "title": "$_id.title",
                "author": "$_id.author",
                "genre": "$_id.genre",
                "isbn": "$_id.isbn",
                "total_copies": 1,
                "available_copies": 1,
                "borrowed_copies": 1,
                "sample_book_id": 1,
                "sample_id": {"$toString": "$sample_id"}  # Convert ObjectId to string
            }
        },
        {"$sort": {"title": 1}}
    ]
    
    try:
        results = list(books_col.aggregate(pipeline))
        return jsonify(results), 200
    except Exception as e:
        print(f"❌ Aggregation failed: {str(e)}")
        return jsonify({"error": "Failed to aggregate book data"}), 500

@app.route("/api/transactions")
def transactions():
    return jsonify([serialize(t) for t in transactions_col.find().sort("borrow_date", -1)]), 200

@app.route("/api/test-import", methods=["POST"])
def test_import():
    """Force re-import Excel books (clears existing Excel-imported books first)"""
    try:
        books_col.delete_many({"imported_from_excel": True})
        print("🧹 Cleared existing Excel-imported books")
        
        success = import_books_from_excel()
        
        return jsonify({
            "success": success,
            "total_books_now": books_col.count_documents({}),
            "excel_imported_books": books_col.count_documents({"imported_from_excel": True})
        }), 200 if success else 500
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

@app.route("/api/books/count")
def book_count():
    """Diagnostic endpoint to check book collection status"""
    return jsonify({
        "total_books": books_col.count_documents({}),
        "available": books_col.count_documents({"status": "available"}),
        "borrowed": books_col.count_documents({"status": "borrowed"}),
        "sample_books": [serialize(b) for b in books_col.find().limit(3)]
    })

# =====================================================
# APPLICATION ENTRY POINT
# =====================================================
if __name__ == "__main__":
    @app.route("/test-email")
    def test_email():
        test_email = "vinayaacharvinu@gmail.com"
        success = send_email(
            test_email,
            "✅ Library System: Email Configuration Verified",
            "SMTP settings are working correctly!\n\nLibrary Management System Backend"
        )
        return jsonify({
            "status": "success" if success else "failed",
            "recipient": test_email,
            "timestamp": datetime.now().isoformat()
        }), 200 if success else 500
    
    print("\n" + "="*60)
    print("📚 LIBRARY MANAGEMENT SYSTEM - STARTUP SEQUENCE")
    print("="*60)
    
    try:
        client.admin.command('ping')
        print("✅ MongoDB connected successfully")
    except Exception as e:
        print(f"❌ MongoDB connection failed: {e}")
    
    print("\n📥 IMPORTING BOOKS FROM EXCEL...")
    import_success = import_books_from_excel()
    
    if import_success:
        total = books_col.count_documents({})
        available = books_col.count_documents({"status": "available"})
        print(f"\n✅ IMPORT COMPLETE: {total} total copies ({available} available)")
        # Show distinct titles count
        try:
            pipeline = [{"$group": {"_id": {"title": "$title", "author": "$author"}}}, {"$count": "total"}]
            res = list(books_col.aggregate(pipeline))
            distinct = res[0]["total"] if res else 0
            print(f"   📌 Distinct titles: {distinct}")
        except:
            pass
    else:
        print("\n⚠️  IMPORT SKIPPED/FAILED - Books collection may be empty")
        print("💡 To fix: Place 'Engineering_Genre_Books_300.xlsx' in project folder and restart")
    
    member_count = members_col.count_documents({})
    print(f"👥 Total members in system: {member_count}")
    
    print("\n" + "="*60)
    print("🚀 SERVER READY")
    print("="*60)
    print("✅ Quantity tracking ENABLED:")
    print("   • /api/stats now includes 'distinct_titles'")
    print("   • NEW: /api/books/aggregated (copy counts per title)")
    print("📧 Email notifications: ENABLED")
    print("🔍 Diagnostic endpoints:")
    print("   • http://localhost:5000/api/books/count")
    print("   • http://localhost:5000/api/books/aggregated")
    print("   • http://localhost:5000/api/test-import")
    print("   • http://localhost:5000/test-email")
    print("\n💡 Visit http://localhost:5000 to verify backend is running")
    print("="*60 + "\n")
    
    app.run(debug=True, port=5000)  