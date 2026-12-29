"""Search and list the library's available catalogue."""
import os

import mysql.connector
from flask import Flask, jsonify, request

app = Flask(__name__)


def get_db():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", "root"),
        database=os.getenv("DB_NAME", "pageharbor"),
        connection_timeout=5,
    )


@app.get("/books")
def books():
    q = request.args.get("q", "").strip()[:100]
    category = request.args.get("category", "").strip()[:50]
    conditions, params = [], []
    if q:
        conditions.append("(title LIKE %s OR author LIKE %s OR category LIKE %s)")
        params.extend([f"%{q}%"] * 3)
    if category:
        conditions.append("category = %s")
        params.append(category)
    query = """
        SELECT id, title, author, category, summary, cover_theme,
               total_copies, available_copies FROM books
    """
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY title LIMIT 100"
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(query, tuple(params))
        catalogue = cursor.fetchall()
        cursor.execute("SELECT DISTINCT category FROM books ORDER BY category")
        categories = [row["category"] for row in cursor.fetchall()]
        return jsonify(books=catalogue, categories=categories)
    finally:
        cursor.close()
        conn.close()


@app.get("/health")
def health():
    return {"status": "ok", "service": "book"}


@app.errorhandler(mysql.connector.Error)
def database_error(error):
    app.logger.exception("Database operation failed")
    return jsonify(error="Catalogue service is temporarily unavailable."), 503


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5002")))
