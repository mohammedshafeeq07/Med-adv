import os, sqlite3, json, secrets, math
from datetime import timedelta
from flask import Flask, request, jsonify, g
from flask_cors import CORS
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
from werkzeug.security import generate_password_hash, check_password_hash

HERE=os.path.dirname(os.path.abspath(__file__))
DB=os.getenv("DATABASE_PATH",os.path.join(HERE,"medlink.db"))
app=Flask(__name__)
app.config["SECRET_KEY"]=os.getenv("SECRET_KEY","dev-change-me")
app.config["JWT_SECRET_KEY"]=os.getenv("JWT_SECRET_KEY","dev-jwt-change-me")
app.config["JWT_ACCESS_TOKEN_EXPIRES"]=timedelta(hours=8)
CORS(app,resources={r"/api/*":{"origins":"*"}})
JWTManager(app)

def conn():
    if "db" not in g:
        g.db=sqlite3.connect(DB); g.db.row_factory=sqlite3.Row
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db

@app.teardown_appcontext
def close_db(_):
    c=g.pop("db",None)
    if c: c.close()

def init_db():
    c=sqlite3.connect(DB)
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,email TEXT UNIQUE NOT NULL,password_hash TEXT NOT NULL,role TEXT NOT NULL DEFAULT 'customer',created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS medicines(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,brand TEXT NOT NULL,category TEXT NOT NULL,description TEXT,price REAL NOT NULL,stock INTEGER NOT NULL DEFAULT 0,prescription_required INTEGER NOT NULL DEFAULT 0,expiry_date TEXT DEFAULT '2027-12-31',sku TEXT);
    CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER NOT NULL,items_json TEXT NOT NULL,total REAL NOT NULL,status TEXT DEFAULT 'Awaiting pharmacy confirmation',pickup_code TEXT NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(user_id) REFERENCES users(id));
    CREATE TABLE IF NOT EXISTS prescriptions(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER NOT NULL,extracted_text TEXT NOT NULL,status TEXT DEFAULT 'Pending pharmacist review',created_at TEXT DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(user_id) REFERENCES users(id));
    CREATE TABLE IF NOT EXISTS reminders(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER NOT NULL,title TEXT NOT NULL,medicine TEXT NOT NULL,reminder_time TEXT NOT NULL,notes TEXT DEFAULT '',active INTEGER DEFAULT 1,created_at TEXT DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(user_id) REFERENCES users(id));
    """)
    if c.execute("SELECT COUNT(*) FROM medicines").fetchone()[0]==0:
        rows=[
        ("Paracetamol 500 mg","MedCare","Pain & fever","Demo OTC tablet pack",35,80,0,"2027-08-31","MED-001"),
        ("Cetirizine 10 mg","AllerEase","Allergy","Demo allergy relief",42,35,0,"2027-05-30","MED-002"),
        ("ORS Sachets","HydraPlus","Digestive health","Oral rehydration salts",22,120,0,"2027-10-31","MED-003"),
        ("Cough Relief Syrup","HerbalCare","Cough & cold","Demo syrup; read label guidance",95,24,0,"2027-04-30","MED-004"),
        ("Vitamin C 500 mg","NutriWell","Vitamins","Demo supplement",75,40,0,"2028-01-31","MED-005"),
        ("Amoxicillin 500 mg","Example Pharma","Antibiotics","Prescription-only demo listing",110,12,1,"2027-06-30","MED-006"),
        ("Salbutamol Inhaler","AirEase","Respiratory","Prescription-required demo listing",160,8,1,"2027-03-31","MED-007"),
        ("Antacid Suspension","DigestEase","Digestive health","Demo oral suspension",88,18,0,"2027-11-30","MED-008"),
        ("Zinc Tablets","NutriWell","Vitamins","Demo supplement",55,30,0,"2027-09-30","MED-009"),
        ("Antiseptic Cream","DermaCare","Personal care","Demo topical product",68,22,0,"2027-12-31","MED-010"),
        ("Lubricant Eye Drops","ClearView","Eye care","Demo eye-care product",125,15,0,"2027-07-31","MED-011"),
        ("Digital Thermometer","WellCheck","Devices","Reusable health device",199,14,0,"2029-12-31","MED-012")]
        c.executemany("INSERT INTO medicines(name,brand,category,description,price,stock,prescription_required,expiry_date,sku) VALUES(?,?,?,?,?,?,?,?,?)",rows)
    c.commit(); c.close()

@app.get("/api/health")
def health(): return jsonify(status="ok",service="MedLink Advanced API")

@app.post("/api/auth/register")
def register():
    d=request.get_json(silent=True) or {}; name=(d.get("name") or "").strip(); email=(d.get("email") or "").strip().lower(); pw=d.get("password") or ""
    if not name or not email or len(pw)<8: return jsonify(error="Name, email and password (8+ characters) are required."),400
    try:
        cur=conn().execute("INSERT INTO users(name,email,password_hash) VALUES(?,?,?)",(name,email,generate_password_hash(pw))); conn().commit()
        token=create_access_token(identity=str(cur.lastrowid))
        return jsonify(access_token=token,user={"id":cur.lastrowid,"name":name,"email":email,"role":"customer"}),201
    except sqlite3.IntegrityError: return jsonify(error="Email already registered. Please log in."),409

@app.post("/api/auth/login")
def login():
    d=request.get_json(silent=True) or {}; email=(d.get("email") or "").strip().lower()
    u=conn().execute("SELECT * FROM users WHERE email=?",(email,)).fetchone()
    if not u or not check_password_hash(u["password_hash"],d.get("password") or ""): return jsonify(error="Invalid login. Register first if you are new."),401
    return jsonify(access_token=create_access_token(identity=str(u["id"])),user={"id":u["id"],"name":u["name"],"email":u["email"],"role":u["role"]})

@app.get("/api/dashboard")
@jwt_required()
def dashboard():
    uid=int(get_jwt_identity()); c=conn()
    return jsonify(medicine_count=c.execute("SELECT COUNT(*) FROM medicines").fetchone()[0],
        low_stock=c.execute("SELECT COUNT(*) FROM medicines WHERE stock<10").fetchone()[0],
        orders=c.execute("SELECT COUNT(*) FROM orders WHERE user_id=?",(uid,)).fetchone()[0],
        prescriptions=c.execute("SELECT COUNT(*) FROM prescriptions WHERE user_id=?",(uid,)).fetchone()[0],
        reminders=c.execute("SELECT COUNT(*) FROM reminders WHERE user_id=? AND active=1",(uid,)).fetchone()[0])

@app.get("/api/medicines")
def medicines():
    q=(request.args.get("q") or "").strip(); cat=(request.args.get("category") or "").strip()
    sql="SELECT * FROM medicines WHERE 1=1"; p=[]
    if q: sql+=" AND (name LIKE ? OR brand LIKE ? OR category LIKE ? OR sku LIKE ?)"; p += [f"%{q}%"]*4
    if cat and cat!="All": sql+=" AND category=?"; p.append(cat)
    rows=conn().execute(sql+" ORDER BY category,name",p).fetchall()
    cats=["All"]+[r["category"] for r in conn().execute("SELECT DISTINCT category FROM medicines ORDER BY category")]
    return jsonify(items=[dict(x) for x in rows],categories=cats)

@app.post("/api/orders")
@jwt_required()
def order():
    d=request.get_json(silent=True) or {}; items=d.get("items") or []; c=conn(); normalized=[]; total=0
    if not items: return jsonify(error="Cart is empty."),400
    try:
        for x in items:
            mid=int(x["medicine_id"]); qty=int(x["quantity"])
            m=c.execute("SELECT * FROM medicines WHERE id=?",(mid,)).fetchone()
            if not m or qty<1: raise ValueError("Invalid cart item.")
            if m["stock"]<qty: raise ValueError(f"Only {m['stock']} units of {m['name']} remain.")
            if m["prescription_required"]: raise ValueError(f"{m['name']} needs pharmacist-verified prescription approval.")
            normalized.append({"medicine_id":mid,"name":m["name"],"quantity":qty,"unit_price":m["price"]}); total+=m["price"]*qty
        code=secrets.token_hex(3).upper()
        for x in normalized: c.execute("UPDATE medicines SET stock=stock-? WHERE id=?",(x["quantity"],x["medicine_id"]))
        cur=c.execute("INSERT INTO orders(user_id,items_json,total,pickup_code) VALUES(?,?,?,?)",(int(get_jwt_identity()),json.dumps(normalized),round(total,2),code)); c.commit()
        return jsonify(order_id=cur.lastrowid,total=round(total,2),pickup_code=code,status="Awaiting pharmacy confirmation",message="Pickup request created. Wait for pharmacy confirmation."),201
    except (ValueError,KeyError,TypeError) as e: c.rollback(); return jsonify(error=str(e)),400

@app.get("/api/orders")
@jwt_required()
def orders():
    rows=conn().execute("SELECT * FROM orders WHERE user_id=? ORDER BY id DESC",(int(get_jwt_identity()),)).fetchall()
    return jsonify(items=[{**dict(r),"items":json.loads(r["items_json"])} for r in rows])

@app.post("/api/prescriptions")
@jwt_required()
def prescription():
    t=((request.get_json(silent=True) or {}).get("extracted_text") or "").strip()
    if not t: return jsonify(error="No OCR text provided."),400
    cur=conn().execute("INSERT INTO prescriptions(user_id,extracted_text) VALUES(?,?)",(int(get_jwt_identity()),t)); conn().commit()
    return jsonify(id=cur.lastrowid,status="Pending pharmacist review",message="OCR text saved for pharmacist review. OCR is not approval."),201

@app.get("/api/prescriptions")
@jwt_required()
def prescriptions():
    rows=conn().execute("SELECT id,status,created_at FROM prescriptions WHERE user_id=? ORDER BY id DESC",(int(get_jwt_identity()),)).fetchall()
    return jsonify(items=[dict(r) for r in rows])

@app.get("/api/reminders")
@jwt_required()
def get_reminders():
    rows=conn().execute("SELECT * FROM reminders WHERE user_id=? ORDER BY reminder_time",(int(get_jwt_identity()),)).fetchall()
    return jsonify(items=[dict(r) for r in rows])

@app.post("/api/reminders")
@jwt_required()
def add_reminder():
    d=request.get_json(silent=True) or {}; title=(d.get("title") or "").strip(); medicine=(d.get("medicine") or "").strip(); when=(d.get("reminder_time") or "").strip()
    if not title or not medicine or not when: return jsonify(error="Title, medicine and reminder time are required."),400
    cur=conn().execute("INSERT INTO reminders(user_id,title,medicine,reminder_time,notes) VALUES(?,?,?,?,?)",(int(get_jwt_identity()),title,medicine,when,(d.get("notes") or "").strip()))
    conn().commit(); return jsonify(id=cur.lastrowid,message="Reminder saved."),201

@app.patch("/api/reminders/<int:rid>")
@jwt_required()
def toggle_reminder(rid):
    c=conn(); r=c.execute("SELECT * FROM reminders WHERE id=? AND user_id=?",(rid,int(get_jwt_identity()))).fetchone()
    if not r: return jsonify(error="Reminder not found."),404
    c.execute("UPDATE reminders SET active=? WHERE id=?",(0 if r["active"] else 1,rid)); c.commit()
    return jsonify(message="Reminder updated.")

@app.delete("/api/reminders/<int:rid>")
@jwt_required()
def delete_reminder(rid):
    c=conn(); c.execute("DELETE FROM reminders WHERE id=? AND user_id=?",(rid,int(get_jwt_identity()))); c.commit()
    return jsonify(message="Reminder deleted.")

if __name__=="__main__":
    init_db()
    app.run(host="0.0.0.0",port=5000,debug=True)
