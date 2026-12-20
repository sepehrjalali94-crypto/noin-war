from flask import Flask, jsonify, request
import sqlite3
from pathlib import Path
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "noinwar.db"

@app.after_request
def add_cors(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return response

def get_db():
    return sqlite3.connect(DB_PATH)

@app.route("/api/status")
def status():
    with get_db() as db:
        row = db.execute(
            "SELECT version FROM server_info WHERE id=1"
        ).fetchone()
    return jsonify({
        "game": "NOIN WAR",
        "server": "online",
        "database": "connected",
        "version": row[0] if row else None
    })

@app.route("/api/register", methods=["POST", "OPTIONS"])
def register():
    if request.method == "OPTIONS":
        return "", 204
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))

    if not username or not password:
        return jsonify({"success": False, "message": "نام کاربری و رمز عبور لازم است"}), 400
    if len(username) > 30 or len(password) > 200:
        return jsonify({"success": False, "message": "اطلاعات واردشده معتبر نیست"}), 400

    if username.casefold() == "sepehr":
        return jsonify({"success": False, "message": "این نام کاربری رزرو شده است"}), 403

    with get_db() as db:
        exists = db.execute(
            "SELECT 1 FROM players WHERE username=?", (username,)
        ).fetchone()
        if exists:
            return jsonify({"success": False, "message": "نام کاربری تکراری است"}), 409

        db.execute(
            "INSERT INTO players (username, password_hash) VALUES (?, ?)",
            (username, generate_password_hash(password))
        )
        db.execute(
            "INSERT OR IGNORE INTO wallets (username, coins) VALUES (?, 30)",
            (username,)
        )

    return jsonify({"success": True, "message": "ثبت‌نام موفق بود"})

@app.route("/api/login", methods=["POST", "OPTIONS"])
def login():
    if request.method == "OPTIONS":
        return "", 204
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))

    with get_db() as db:
        row = db.execute(
            "SELECT password_hash FROM players WHERE username=?",
            (username,)
        ).fetchone()

    if not row or not row[0] or not check_password_hash(row[0], password):
        return jsonify({"success": False, "message": "نام کاربری یا رمز عبور اشتباه است"}), 401

    return jsonify({"success": True, "username": username})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(__import__('os').environ.get('PORT', 8091)), debug=False)
