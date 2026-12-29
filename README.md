# PageHarbor — Python Microservices Library

An original library management website with a Flask frontend, independent authentication, book catalogue and borrowing APIs, and MySQL storage. The design, sample books and application code were written for this practice project.

## Architecture

| Component | Directory | Default port | Responsibility |
| --- | --- | --- | --- |
| Frontend | root | 5000 | HTML pages, user session, HTTP API calls |
| Authentication | auth/ | 5001 | Register, sign in, password hashing, signed tokens |
| Catalogue | book/ | 5002 | List and search books, filter category |
| Borrowing | borrow/ | 5003 | Checkout, return, view own loans |
| Database | database/ | 3306 | MySQL tables and sample catalogue |

The frontend connects to each service through HTTP. Each backend accesses MySQL independently. The borrowing service uses transactional row locks when changing the library's stock and loan records. Signed account tokens expire after 24 hours. No Dockerfiles or Compose configuration are provided; creating those is part of your DevOps exercise.

## Run locally (Linux)

Prerequisites: Python 3.10+, MySQL 8+, and a local MySQL user permitted to initialise the database.

From this project's root directory:

1. Create the schema and seed eight original example books.

   ```bash
   mysql -u root -p < database/database.sql
   ```

2. Install Python dependencies in one virtual environment.

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt -r auth/requirements.txt -r book/requirements.txt -r borrow/requirements.txt
   ```

3. Set the database environment variables and one shared auth secret. Set the same AUTH_SECRET in both auth and borrow terminals. Use a distinct APP_SECRET for the frontend. Generate random secrets with `python -c "import secrets; print(secrets.token_hex(32))"`.

   ```bash
   export DB_HOST=127.0.0.1
   export DB_PORT=3306
   export DB_USER=root
   export DB_PASSWORD='your-local-mysql-password'
   export DB_NAME=pageharbor
   export AUTH_SECRET='replace-with-one-random-secret-shared-by-auth-and-borrow'
   export APP_SECRET='replace-with-a-different-random-secret'
   ```

   Set these in each shell as appropriate. Use a least-privilege database account instead of root for a deployed environment.

4. Start the four processes in four separate terminals, from the root. Activate the virtual environment and export the variables in each terminal.

   ```bash
   python auth/auth_service.py
   python book/book_service.py
   python borrow/borrow_service.py
   python app.py
   ```

5. Open http://localhost:5000 in your browser. Create an account, search for a title, borrow a copy, view My loans, and return the book.

## Environment variables

| Variable | Default | Used by |
| --- | --- | --- |
| DB_HOST | 127.0.0.1 | auth, book, borrow |
| DB_PORT | 3306 | auth, book, borrow |
| DB_USER | root | auth, book, borrow |
| DB_PASSWORD | root | auth, book, borrow |
| DB_NAME | pageharbor | auth, book, borrow |
| AUTH_SECRET | local development default | auth, borrow (must match) |
| APP_SECRET | local development default | frontend |
| AUTH_SERVICE_URL | http://127.0.0.1:5001 | frontend |
| BOOK_SERVICE_URL | http://127.0.0.1:5002 | frontend |
| BORROW_SERVICE_URL | http://127.0.0.1:5003 | frontend |
| PORT | service default in table above | every Flask process |
| COOKIE_SECURE | false | frontend (true when using HTTPS) |

Defaults are for local practice only. Supply strong secrets and database credentials through environment variables or your secret manager before deployment. Do not commit them. The Flask development server is not a production WSGI server. Add HTTPS, rate limiting, secure credential management, a production WSGI server, monitoring and backups before a public deployment.

## HTTP endpoints

| Service | Method | Path |
| --- | --- | --- |
| Auth | POST | /signup |
| Auth | POST | /signin |
| Book | GET | /books?q=cloud&category=Technology |
| Borrow | GET | /loans |
| Borrow | POST | /borrow |
| Borrow | POST | /return/1 |
| All Flask services | GET | /health |

Use JSON requests for the backend endpoints. For borrowing endpoints, pass the signed token returned by auth as an Authorization: Bearer header. Health endpoints report that the service process is running; they do not certify MySQL connectivity.

## DevOps exercise

Create each component's own Dockerfile. Use the individual requirements.txt in each build context. Expose the corresponding port. Use the official MySQL image with database/database.sql mounted or copied to its initialization directory. Set DB_HOST to the database service name, and configure the frontend service URLs to point to the names of the other containers. Use separate service names rather than localhost inside container networking.

Next you can create your Compose file, a Jenkins pipeline, push images to a registry, and deploy to Kubernetes. This project deliberately leaves all container build and deployment configuration to you.
