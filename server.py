from flask import Flask, jsonify, request, send_from_directory
import os
import sqlite3
from pathlib import Path
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "noinwar.db"
DATABASE_URL = os.environ.get("DATABASE_URL")
USE_POSTGRES = bool(DATABASE_URL)

if USE_POSTGRES:
    import psycopg

def get_db():
    if USE_POSTGRES:
        return psycopg.connect(DATABASE_URL)
    return sqlite3.connect(DB_PATH)

def query(sql):
    if USE_POSTGRES:
        return sql.replace("?", "%s")
    return sql

@app.after_request
def add_cors(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return response

def init_db():
    with get_db() as db:
        if USE_POSTGRES:
            db.execute("""
                CREATE TABLE IF NOT EXISTS players (
                    username TEXT PRIMARY KEY,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    password_hash TEXT
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS wallets (
                    username TEXT PRIMARY KEY,
                    coins INTEGER NOT NULL DEFAULT 30
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS bans (
                    username TEXT PRIMARY KEY,
                    reason TEXT NOT NULL,
                    banned_by TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS player_ranks (
                    username TEXT PRIMARY KEY,
                    rank_title TEXT NOT NULL,
                    updated_by TEXT NOT NULL,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS player_stats (
                    username TEXT PRIMARY KEY,
                    wars INTEGER NOT NULL DEFAULT 0,
                    play_days INTEGER NOT NULL DEFAULT 0,
                    last_day TEXT NOT NULL DEFAULT ''
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS country_owners (
                    country_code TEXT PRIMARY KEY,
                    username TEXT NOT NULL,
                    country_name TEXT
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS global_messages (
                    id BIGSERIAL PRIMARY KEY,
                    username TEXT NOT NULL,
                    message TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS private_messages (
                    id BIGSERIAL PRIMARY KEY,
                    sender TEXT NOT NULL,
                    receiver TEXT NOT NULL,
                    message TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS server_info (
                    id INTEGER PRIMARY KEY,
                    version TEXT NOT NULL
                )
            """)
            db.execute("""
                INSERT INTO server_info (id, version)
                VALUES (1, '1.0')
                ON CONFLICT (id) DO NOTHING
            """)
        else:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS players (username TEXT PRIMARY KEY, created_at TEXT DEFAULT CURRENT_TIMESTAMP, password_hash TEXT);
            CREATE TABLE IF NOT EXISTS wallets (username TEXT PRIMARY KEY, coins INTEGER NOT NULL DEFAULT 30);
            CREATE TABLE IF NOT EXISTS bans (username TEXT PRIMARY KEY, reason TEXT NOT NULL, banned_by TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS player_ranks (username TEXT PRIMARY KEY, rank_title TEXT NOT NULL, updated_by TEXT NOT NULL, updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS player_stats (username TEXT PRIMARY KEY, wars INTEGER NOT NULL DEFAULT 0, play_days INTEGER NOT NULL DEFAULT 0, last_day TEXT NOT NULL DEFAULT "");
            CREATE TABLE IF NOT EXISTS country_owners (country_code TEXT PRIMARY KEY, username TEXT NOT NULL, country_name TEXT);
            CREATE TABLE IF NOT EXISTS global_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL, message TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS private_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, sender TEXT NOT NULL, receiver TEXT NOT NULL, message TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS server_info (id INTEGER PRIMARY KEY, version TEXT NOT NULL);
            INSERT OR IGNORE INTO server_info (id, version) VALUES (1, '1.0');
            """)

init_db()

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
            query("SELECT 1 FROM players WHERE username=?"), (username,)
        ).fetchone()
        if exists:
            return jsonify({"success": False, "message": "نام کاربری تکراری است"}), 409

        db.execute(
            query("INSERT INTO players (username, password_hash) VALUES (?, ?)"),
            (username, generate_password_hash(password))
        )
        if USE_POSTGRES:
            db.execute(
                "INSERT INTO wallets (username, coins) VALUES (%s, 30) ON CONFLICT (username) DO NOTHING",
                (username,)
            )
        else:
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
            query("SELECT password_hash FROM players WHERE username=?"),
            (username,)
        ).fetchone()

    if not row or not row[0] or not check_password_hash(row[0], password):
        return jsonify({"success": False, "message": "نام کاربری یا رمز عبور اشتباه است"}), 401

    return jsonify({"success": True, "username": username})

@app.route("/")
def home():
    return send_from_directory(BASE_DIR, "index.html")

@app.route("/<path:filename>")
def game_assets(filename):
    allowed_files = {"countries-lite.geojson", "population-data.json", "store-loading.jpg", "store-main.png"}
    if filename not in allowed_files:
        return jsonify({"error": "Not found"}), 404
    return send_from_directory(BASE_DIR, filename)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8091)), debug=False)
