from http.server import HTTPServer, SimpleHTTPRequestHandler
import json
import sqlite3
import logging
import os
from datetime import datetime

DB_PATH = "/data/orders.db"
LOG_PATH = "/var/log/freshkart/orders.log"

os.makedirs("/data", exist_ok=True)
os.makedirs("/var/log/freshkart", exist_ok=True)

logging.basicConfig(
    filename=LOG_PATH,
    level=logging.INFO,
    format="%(asctime)s - %(message)s"
)

def initialize_database():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer TEXT,
            email TEXT,
            items TEXT,
            total REAL,
            status TEXT,
            created_at TEXT
        )
    """)
    conn.commit()
    conn.close()

class FreshKartHandler(SimpleHTTPRequestHandler):

    def do_GET(self):
        if self.path == "/api/orders":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()

            conn = sqlite3.connect(DB_PATH)
            rows = conn.execute(
                "SELECT * FROM orders ORDER BY id DESC"
            ).fetchall()
            conn.close()

            orders = [
                {
                    "id": row[0],
                    "customer": row[1],
                    "email": row[2],
                    "items": json.loads(row[3]),
                    "total": row[4],
                    "status": row[5],
                    "created_at": row[6]
                }
                for row in rows
            ]

            self.wfile.write(json.dumps(orders).encode())
            return

        super().do_GET()

    def do_POST(self):
        if self.path != "/api/orders":
            self.send_error(404)
            return

        try:
            length = int(self.headers.get("Content-Length", 0))
            if length <= 0 or length > 10000:
                raise ValueError("Invalid request size")

            data = json.loads(self.rfile.read(length))

            customer = str(data.get("customer", "")).strip()
            email = str(data.get("email", "")).strip()
            items = data.get("items", [])

            if not customer or len(customer) > 100:
                raise ValueError("Invalid customer name")

            if not email or len(email) > 254 or "@" not in email:
                raise ValueError("Invalid email")

            if not isinstance(items, list) or not items or len(items) > 20:
                raise ValueError("Invalid order items")

            total = 0
            clean_items = []

            for item in items:
                name = str(item.get("name", ""))
                price = float(item.get("price", 0))
                quantity = int(item.get("quantity", 0))

                if name not in ["Apple", "Banana", "Orange", "Mango", "Grapes"]:
                    raise ValueError("Invalid fruit")

                if price <= 0 or quantity < 1 or quantity > 100:
                    raise ValueError("Invalid price or quantity")

                subtotal = price * quantity
                total += subtotal

                clean_items.append({
                    "name": name,
                    "price": price,
                    "quantity": quantity,
                    "subtotal": subtotal
                })

            created_at = datetime.now().isoformat()

            conn = sqlite3.connect(DB_PATH)
            cursor = conn.execute(
                """INSERT INTO orders
                (customer, email, items, total, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    customer,
                    email,
                    json.dumps(clean_items),
                    total,
                    "PENDING",
                    created_at
                )
            )

            order_id = cursor.lastrowid
            conn.commit()
            conn.close()

            logging.info(
                "NEW ORDER | ID=%s | CUSTOMER=%s | EMAIL=%s | ITEMS=%s | TOTAL=Rs.%s",
                order_id, customer, email, json.dumps(clean_items), total
            )

            response = {
                "message": "Order saved successfully",
                "order_id": order_id,
                "total": total
            }

            self.send_response(201)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(response).encode())

        except Exception as error:
            self.send_error(400, str(error))


initialize_database()

print("FreshKart backend running on port 8000")

server = HTTPServer(("0.0.0.0", 8000), FreshKartHandler)
server.serve_forever()
