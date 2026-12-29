"""PageHarbor's Flask web frontend. Business operations live in the services."""
import os
import secrets
import hmac

import requests
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.getenv("APP_SECRET", "pageharbor-local-dev-change-me"),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "false").lower() == "true",
)

AUTH_URL = os.getenv("AUTH_SERVICE_URL", "http://127.0.0.1:5001").rstrip("/")
BOOK_URL = os.getenv("BOOK_SERVICE_URL", "http://127.0.0.1:5002").rstrip("/")
BORROW_URL = os.getenv("BORROW_SERVICE_URL", "http://127.0.0.1:5003").rstrip("/")


def service_call(method, base, path, *, authenticated=False, **kwargs):
    headers = {"Accept": "application/json"}
    if authenticated:
        headers["Authorization"] = "Bearer " + session.get("token", "")
    try:
        response = requests.request(method, base + path, headers=headers, timeout=5, **kwargs)
        data = response.json()
        return response.status_code, data
    except (requests.RequestException, ValueError):
        return 503, {"error": "The service is temporarily unavailable. Please try again."}


@app.context_processor
def template_globals():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return {"csrf_token": session["csrf"]}


@app.before_request
def verify_csrf():
    if request.method == "POST":
        expected = session.get("csrf", "")
        supplied = request.form.get("csrf_token", "")
        if not expected or not hmac.compare_digest(expected, supplied):
            abort(400, "Invalid form token. Refresh the page and try again.")


def require_login():
    if not session.get("token"):
        flash("Please sign in to use your library account.", "info")
        return redirect(url_for("signin"))
    return None


def expired_session(status):
    if status == 401:
        session.clear()
        flash("Your session has expired. Please sign in again.", "info")
        return redirect(url_for("signin"))
    return None


@app.get("/")
@app.get("/books")
def books():
    query = request.args.get("q", "").strip()[:100]
    category = request.args.get("category", "").strip()[:50]
    status, data = service_call("GET", BOOK_URL, "/books", params={"q": query, "category": category})
    if status != 200:
        return render_template("books.html", books=[], categories=[], q=query, category=category,
                               error=data.get("error", "Could not load books.")), status
    return render_template("books.html", books=data["books"], categories=data["categories"],
                           q=query, category=category, error=None)


@app.route("/signin", methods=["GET", "POST"])
def signin():
    if request.method == "POST":
        status, data = service_call("POST", AUTH_URL, "/signin", json={
            "email": request.form.get("email", ""), "password": request.form.get("password", "")
        })
        if status == 200:
            session.clear()
            session.update(token=data["token"], name=data["name"])
            flash("Welcome back, " + data["name"] + "!", "success")
            return redirect(url_for("books"))
        flash(data.get("error", "Sign-in failed."), "error")
    elif session.get("token"):
        return redirect(url_for("books"))
    return render_template("signin.html")


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        status, data = service_call("POST", AUTH_URL, "/signup", json={
            "name": request.form.get("name", ""),
            "email": request.form.get("email", ""),
            "password": request.form.get("password", "")
        })
        if status == 201:
            session.clear()
            session.update(token=data["token"], name=data["name"])
            flash("Your library account is ready!", "success")
            return redirect(url_for("books"))
        flash(data.get("error", "Could not create your account."), "error")
    elif session.get("token"):
        return redirect(url_for("books"))
    return render_template("signup.html")


@app.post("/signout")
def signout():
    session.clear()
    return redirect(url_for("books"))


@app.get("/borrow")
def borrow():
    if (login := require_login()):
        return login
    status, data = service_call("GET", BORROW_URL, "/loans", authenticated=True)
    if (expired := expired_session(status)):
        return expired
    if status != 200:
        return render_template("borrow.html", loans=[], error=data.get("error", "Could not load loans.")), status
    return render_template("borrow.html", loans=data["loans"], error=None)


@app.post("/borrow/<int:book_id>")
def checkout(book_id):
    if (login := require_login()):
        return login
    status, data = service_call("POST", BORROW_URL, "/borrow", authenticated=True, json={"book_id": book_id})
    if (expired := expired_session(status)):
        return expired
    flash(data.get("message") or data.get("error", "Could not borrow book."), "success" if status == 201 else "error")
    return redirect(url_for("borrow" if status == 201 else "books"))


@app.post("/return/<int:loan_id>")
def return_book(loan_id):
    if (login := require_login()):
        return login
    status, data = service_call("POST", BORROW_URL, f"/return/{loan_id}", authenticated=True)
    if (expired := expired_session(status)):
        return expired
    flash(data.get("message") or data.get("error", "Could not return book."), "success" if status == 200 else "error")
    return redirect(url_for("borrow"))


@app.get("/health")
def health():
    return {"status": "ok", "service": "frontend"}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")))
