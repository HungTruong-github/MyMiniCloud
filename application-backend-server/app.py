from flask import Flask, jsonify, request, render_template
import time, requests, os, json
import pymysql
from jose import jwt
from prometheus_flask_exporter import PrometheusMetrics  # ← THÊM DÒNG NÀY

# ── Cấu hình OIDC ─────────────────────────────────────────────────────────────
ISSUER    = os.getenv("OIDC_ISSUER",   "http://authentication-identity-server:8080/realms/master")
AUDIENCE  = os.getenv("OIDC_AUDIENCE", "account")
JWKS_URL  = f"{ISSUER}/protocol/openid-connect/certs"

# ── Cấu hình DB ────────────────────────────────────────────────────────────────
DB_HOST = os.getenv("DB_HOST", "relational-database-server")
DB_PORT = int(os.getenv("DB_PORT", 3306))
DB_USER = os.getenv("DB_USER", "root")
DB_PASS = os.getenv("DB_PASS", "root")
DB_NAME = os.getenv("DB_NAME", "studentdb")

_JWKS = None
_TS   = 0

def get_jwks():
    global _JWKS, _TS
    now = time.time()
    if not _JWKS or now - _TS > 600:
        try:
            _JWKS = requests.get(JWKS_URL, timeout=5).json()
            _TS   = now
        except Exception as e:
            raise RuntimeError(f"Không lấy được JWKS từ {JWKS_URL}: {e}")
    return _JWKS

def get_db():
    return pymysql.connect(
        host=DB_HOST, port=DB_PORT,
        user=DB_USER, password=DB_PASS,
        database=DB_NAME,
        cursorclass=pymysql.cursors.DictCursor,
        connect_timeout=5
    )

app = Flask(__name__)
metrics = PrometheusMetrics(app)
# ══════════════════════════════════════════════════════════════════════════════
#  ROUTES
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/hello")
def hello():
    return jsonify(message="Hello from App Server!")

@app.get("/student-json")
def student():
    with open("students.json") as f:
        data = json.load(f)
    return jsonify(data)

@app.get("/student")
def student_ui():
    with open("students.json") as f:
        data = json.load(f)
    return render_template("students_ui.html", students=data)

# ── READ all — JSON ────────────────────────────────────────────────────────────
@app.get("/students-db-json")
def students_db_json():
    try:
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM students ORDER BY id")
            rows = cur.fetchall()
        conn.close()
        for r in rows:
            if hasattr(r.get("dob"), "isoformat"):
                r["dob"] = r["dob"].isoformat()
        return jsonify(rows)
    except Exception as e:
        return jsonify(error=str(e)), 500

# ── READ all — HTML ────────────────────────────────────────────────────────────
@app.get("/students-db")
def students_db_get():
    try:
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM students ORDER BY id")
            rows = cur.fetchall()
        conn.close()
        for r in rows:
            if hasattr(r.get("dob"), "isoformat"):
                r["dob"] = r["dob"].isoformat()
        return render_template("students_db.html", students=rows, error=None)
    except Exception as e:
        return render_template("students_db.html", students=[], error=str(e))

# ── CREATE ─────────────────────────────────────────────────────────────────────
@app.post("/students-db")
def students_db_create():
    body = request.get_json()
    if not body:
        return jsonify(error="Body JSON required"), 400
    sid   = (body.get("student_id") or "").strip()
    name  = (body.get("fullname")   or "").strip()
    dob   = (body.get("dob")        or "").strip()
    major = (body.get("major")      or "").strip()
    if not all([sid, name, dob, major]):
        return jsonify(error="All fields required"), 400
    try:
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO students (student_id, fullname, dob, major) VALUES (%s,%s,%s,%s)",
                (sid, name, dob, major)
            )
            new_id = cur.lastrowid
        conn.commit()
        conn.close()
        return jsonify(message="Created", id=new_id), 201
    except Exception as e:
        return jsonify(error=str(e)), 500

# ── UPDATE ─────────────────────────────────────────────────────────────────────
@app.put("/students-db/<int:sid>")
def students_db_update(sid):
    body = request.get_json()
    if not body:
        return jsonify(error="Body JSON required"), 400
    student_id = (body.get("student_id") or "").strip()
    name       = (body.get("fullname")   or "").strip()
    dob        = (body.get("dob")        or "").strip()
    major      = (body.get("major")      or "").strip()
    if not all([student_id, name, dob, major]):
        return jsonify(error="All fields required"), 400
    try:
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE students SET student_id=%s, fullname=%s, dob=%s, major=%s WHERE id=%s",
                (student_id, name, dob, major, sid)
            )
            affected = cur.rowcount
        conn.commit()
        conn.close()
        if affected == 0:
            return jsonify(error=f"Student id={sid} not found"), 404
        return jsonify(message="Updated", id=sid)
    except Exception as e:
        return jsonify(error=str(e)), 500

# ── DELETE ─────────────────────────────────────────────────────────────────────
@app.delete("/students-db/<int:sid>")
def students_db_delete(sid):
    try:
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute("DELETE FROM students WHERE id=%s", (sid,))
            affected = cur.rowcount
        conn.commit()
        conn.close()
        if affected == 0:
            return jsonify(error=f"Student id={sid} not found"), 404
        return jsonify(message="Deleted", id=sid)
    except Exception as e:
        return jsonify(error=str(e)), 500

# ── CRUD UI ────────────────────────────────────────────────────────────────────
@app.get("/students-crud")
def students_crud():
    return render_template("students_crud.html")

# ── Secure — verify JWT ────────────────────────────────────────────────────────
@app.get("/secure")
def secure():
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return jsonify(error="Missing Bearer token"), 401
    token = auth.split(" ", 1)[1]
    try:
        # Lấy issuer thực tế từ token (không verify issuer)
        # để tránh lỗi localhost:8081 vs authentication-identity-server:8080
        unverified    = jwt.get_unverified_claims(token)
        token_issuer  = unverified.get("iss", ISSUER)

        # JWKS lấy qua hostname nội bộ Docker
        jwks_url = f"{ISSUER}/protocol/openid-connect/certs"
        jwks     = requests.get(jwks_url, timeout=5).json()

        # Decode + verify signature & audience, TẮT verify issuer
        payload = jwt.decode(
            token,
            jwks,
            algorithms=["RS256"],
            audience=AUDIENCE,
            options={"verify_iss": False}
        )
        return jsonify(
            message="Secure resource OK",
            preferred_username=payload.get("preferred_username"),
            email=payload.get("email"),
            realm=token_issuer.split("/realms/")[-1] if "/realms/" in token_issuer else "unknown"
        )
    except Exception as e:
        return jsonify(error=str(e)), 401

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8081)