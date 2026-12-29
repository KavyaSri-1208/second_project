"""Account registration and sign-in API."""
import os
import re

import mysql.connector
from mysql.connector import IntegrityError
from flask import Flask, jsonify, request
from itsdangerous import URLSafeTimedSerializer
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
serializer = URLSafeTimedSerializer(
    os.getenv("AUTH_SECRET", "pageharbor-local-auth-change-me"), salt="pageharbor-token-v1"
)


def get_db():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", "root"),
        database=os.getenv("DB_NAME", "pageharbor"),
        connection_timeout=5,
    )


def credentials(user_id, name):
    return {"token": serializer.dumps({"uid": user_id}), "name": name}


@app.post("/signup")
def signup():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify(error="A JSON object is required."), 400
    name = str(body.get("name", "")).strip()
    email = str(body.get("email", "")).strip().lower()
    password = body.get("password", "")
    if not 2 <= len(name) <= 80:
        return jsonify(error="Enter a name between 2 and 80 characters."), 400
    if len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        return jsonify(error="Enter a valid email address."), 400
    if not isinstance(password, str) or not 8 <= len(password) <= 128:
        return jsonify(error="Choose a password of 8–128 characters."), 400
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO users (name,email,password_hash) VALUES (%s,%s,%s)",
                       (name, email, generate_password_hash(password)))
        user_id = cursor.lastrowid
        conn.commit()
        return jsonify(credentials(user_id, name)), 201
    except IntegrityError as exc:
        conn.rollback()
        if exc.errno == 1062:
            return jsonify(error="An account already exists for this email."), 409
        raise
    finally:
        cursor.close()
        conn.close()


@app.post("/signin")
def signin():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify(error="A JSON object is required."), 400
    email = str(body.get("email", "")).strip().lower()
    password = body.get("password", "")
    if not isinstance(password, str) or len(password) > 128 or len(email) > 254:
        return jsonify(error="Invalid email or password."), 401
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id,name,password_hash FROM users WHERE email=%s", (email,))
        user = cursor.fetchone()
    finally:
        cursor.close()
        conn.close()
    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify(error="Invalid email or password."), 401
    return jsonify(credentials(user["id"], user["name"]))


@app.get("/health")
def health():
    return {"status": "ok", "service": "auth"}


@app.errorhandler(mysql.connector.Error)
def database_error(error):
    app.logger.exception("Database operation failed")
    return jsonify(error="Account service is temporarily unavailable."), 503


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5001")))
