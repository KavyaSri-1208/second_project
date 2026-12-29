"""Transactional loan management API: checkout, history, and returns."""
import os
from datetime import date, timedelta

import mysql.connector
from flask import Flask, jsonify, request
from itsdangerous import URLSafeTimedSerializer, BadSignature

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


def user_id():
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    try:
        uid = serializer.loads(header[7:], max_age=86400)["uid"]
        return uid if isinstance(uid, int) and uid > 0 else None
    except (BadSignature, KeyError, TypeError):
        return None


@app.get("/loans")
def loans():
    uid = user_id()
    if not uid:
        return jsonify(error="Sign in first."), 401
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT l.id, b.title, b.author, b.cover_theme, l.borrowed_at,
                   l.due_date, l.returned_at
            FROM loans l JOIN books b ON b.id=l.book_id
            WHERE l.user_id=%s
            ORDER BY l.returned_at IS NOT NULL, l.borrowed_at DESC, l.id DESC
        """, (uid,))
        result = cursor.fetchall()
        for row in result:
            row["status"] = "Returned" if row["returned_at"] else (
                "Overdue" if row["due_date"] < date.today() else "On loan"
            )
            for field in ("borrowed_at", "due_date", "returned_at"):
                row[field] = row[field].isoformat() if row[field] else None
        return jsonify(loans=result)
    finally:
        cursor.close()
        conn.close()


@app.post("/borrow")
def borrow():
    uid = user_id()
    if not uid:
        return jsonify(error="Sign in first."), 401
    data = request.get_json(silent=True)
    bid = data.get("book_id") if isinstance(data, dict) else None
    if type(bid) is not int or bid <= 0:
        return jsonify(error="A valid book ID is required."), 400
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        conn.start_transaction()
        # All checkout/return operations lock the book row before updating stock.
        cursor.execute("SELECT id,available_copies FROM books WHERE id=%s FOR UPDATE", (bid,))
        book = cursor.fetchone()
        if not book:
            conn.rollback()
            return jsonify(error="Book not found."), 404
        if book["available_copies"] <= 0:
            conn.rollback()
            return jsonify(error="All copies are currently on loan."), 409
        cursor.execute("""
            SELECT id FROM loans WHERE user_id=%s AND book_id=%s AND returned_at IS NULL
            FOR UPDATE
        """, (uid, bid))
        if cursor.fetchone():
            conn.rollback()
            return jsonify(error="You already have this title on loan."), 409
        due_date = date.today() + timedelta(days=14)
        cursor.execute("INSERT INTO loans (user_id,book_id,due_date) VALUES (%s,%s,%s)",
                       (uid, bid, due_date))
        cursor.execute("UPDATE books SET available_copies=available_copies-1 WHERE id=%s", (bid,))
        conn.commit()
        return jsonify(message=f"Book borrowed! Return by {due_date.isoformat()}."), 201
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


@app.post("/return/<int:loan_id>")
def return_book(loan_id):
    uid = user_id()
    if not uid:
        return jsonify(error="Sign in first."), 401
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        conn.start_transaction()
        cursor.execute("SELECT book_id FROM loans WHERE id=%s AND user_id=%s", (loan_id, uid))
        loan = cursor.fetchone()
        if not loan:
            conn.rollback()
            return jsonify(error="Loan not found."), 404
        bid = loan["book_id"]
        cursor.execute("SELECT id FROM books WHERE id=%s FOR UPDATE", (bid,))
        cursor.fetchone()
        cursor.execute("SELECT returned_at FROM loans WHERE id=%s AND user_id=%s FOR UPDATE",
                       (loan_id, uid))
        locked = cursor.fetchone()
        if not locked or locked["returned_at"]:
            conn.rollback()
            return jsonify(error="This loan has already been returned."), 409
        cursor.execute("UPDATE loans SET returned_at=NOW() WHERE id=%s", (loan_id,))
        cursor.execute("UPDATE books SET available_copies=available_copies+1 WHERE id=%s", (bid,))
        conn.commit()
        return jsonify(message="Book returned. Thank you!")
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


@app.get("/health")
def health():
    return {"status": "ok", "service": "borrow"}


@app.errorhandler(mysql.connector.Error)
def database_error(error):
    app.logger.exception("Database operation failed")
    return jsonify(error="Loan service is temporarily unavailable."), 503


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5003")))
