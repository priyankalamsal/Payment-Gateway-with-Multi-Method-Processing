from fastapi import FastAPI, Header, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime
import psycopg2
from psycopg2.extras import Json
import os
import random
import string
import re

app = FastAPI()

# =========================
# CORS (REQUIRED FOR CHECKOUT UI)
# =========================
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DATABASE_URL = os.getenv("DATABASE_URL")

# =========================
# DATABASE CONNECTION
# =========================
def get_db():
    return psycopg2.connect(DATABASE_URL)

# =========================
# AUTHENTICATION
# =========================
def authenticate_merchant(
    x_api_key: str = Header(..., alias="X-Api-Key"),
    x_api_secret: str = Header(..., alias="X-Api-Secret"),
):
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id FROM merchants
        WHERE api_key=%s AND api_secret=%s AND is_active=true
        """,
        (x_api_key, x_api_secret),
    )
    merchant = cur.fetchone()
    conn.close()

    if not merchant:
        raise HTTPException(
            status_code=401,
            detail={
                "error": {
                    "code": "AUTHENTICATION_ERROR",
                    "description": "Invalid API credentials",
                }
            },
        )

    return merchant[0]

# =========================
# UTILITIES
# =========================
def generate_id(prefix):
    return prefix + "".join(
        random.choices(string.ascii_letters + string.digits, k=16)
    )

def valid_vpa(vpa):
    return re.match(r"^[a-zA-Z0-9.\-_]{2,256}@[a-zA-Z]{2,64}$", vpa)

def luhn(card):
    digits = [int(d) for d in card if d.isdigit()]
    checksum = 0
    odd = False
    for d in reversed(digits):
        if odd:
            d *= 2
            if d > 9:
                d -= 9
        checksum += d
        odd = not odd
    return checksum % 10 == 0

def card_network(card):
    if card.startswith("4"):
        return "visa"
    if card.startswith(("51", "52", "53", "54", "55")):
        return "mastercard"
    if card.startswith(("34", "37")):
        return "amex"
    if card.startswith(("60", "65", "81", "82")):
        return "rupay"
    return "unknown"

# =========================
# STARTUP (APPLY SCHEMA)
# =========================
@app.on_event("startup")
def startup():
    conn = get_db()
    cur = conn.cursor()
    with open("schema.sql") as f:
        cur.execute(f.read())
    conn.commit()
    conn.close()

# =========================
# HEALTH CHECK
# =========================
@app.get("/health")
def health():
    return {
        "status": "healthy",
        "database": "connected",
        "timestamp": datetime.utcnow().isoformat() + "Z",
    }

# =========================
# CREATE ORDER
# =========================
@app.post("/api/v1/orders", status_code=201)
def create_order(body: dict, merchant_id=Depends(authenticate_merchant)):
    if body.get("amount", 0) < 100:
        raise HTTPException(
            status_code=400,
            detail={
                "error": {
                    "code": "BAD_REQUEST_ERROR",
                    "description": "amount must be at least 100",
                }
            },
        )

    order_id = generate_id("order_")

    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO orders (id, merchant_id, amount, currency, receipt, notes)
        VALUES (%s,%s,%s,%s,%s,%s)
        """,
        (
            order_id,
            merchant_id,
            body["amount"],
            body.get("currency", "INR"),
            body.get("receipt"),
            Json(body.get("notes", {})),
        ),
    )
    conn.commit()
    conn.close()

    return {
        "id": order_id,
        "merchant_id": merchant_id,
        "amount": body["amount"],
        "currency": body.get("currency", "INR"),
        "receipt": body.get("receipt"),
        "notes": body.get("notes", {}),
        "status": "created",
        "created_at": datetime.utcnow().isoformat() + "Z",
    }

# =========================
# GET ORDER
# =========================
@app.get("/api/v1/orders/{order_id}")
def get_order(order_id: str, merchant_id=Depends(authenticate_merchant)):
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, merchant_id, amount, currency, receipt, notes,
               status, created_at, updated_at
        FROM orders
        WHERE id=%s AND merchant_id=%s
        """,
        (order_id, merchant_id),
    )
    row = cur.fetchone()
    conn.close()

    if not row:
        raise HTTPException(
            status_code=404,
            detail={
                "error": {
                    "code": "NOT_FOUND_ERROR",
                    "description": "Order not found",
                }
            },
        )

    return {
        "id": row[0],
        "merchant_id": row[1],
        "amount": row[2],
        "currency": row[3],
        "receipt": row[4],
        "notes": row[5] or {},
        "status": row[6],
        "created_at": row[7].isoformat() + "Z",
        "updated_at": row[8].isoformat() + "Z",
    }

# =========================
# CREATE PAYMENT
# =========================
@app.post("/api/v1/payments", status_code=201)
def create_payment(body: dict, merchant_id=Depends(authenticate_merchant)):
    order_id = body.get("order_id")
    method = body.get("method")

    conn = get_db()
    cur = conn.cursor()

    cur.execute(
        "SELECT amount FROM orders WHERE id=%s AND merchant_id=%s",
        (order_id, merchant_id),
    )
    order = cur.fetchone()

    if not order:
        conn.close()
        raise HTTPException(
            status_code=404,
            detail={
                "error": {
                    "code": "NOT_FOUND_ERROR",
                    "description": "Order not found",
                }
            },
        )

    pay_id = generate_id("pay_")
    amount = order[0]

    if method == "upi":
        vpa = body.get("vpa")
        if not vpa or not valid_vpa(vpa):
            conn.close()
            raise HTTPException(
                status_code=400,
                detail={
                    "error": {
                        "code": "INVALID_VPA",
                        "description": "Invalid VPA format",
                    }
                },
            )

        cur.execute(
            """
            INSERT INTO payments
            (id, order_id, merchant_id, amount, method, status, vpa)
            VALUES (%s,%s,%s,%s,'upi','processing',%s)
            """,
            (pay_id, order_id, merchant_id, amount, vpa),
        )

    elif method == "card":
        card = body.get("card", {})
        number = card.get("number", "")
        expiry = card.get("expiry", "")

        if not luhn(number):
            conn.close()
            raise HTTPException(
                status_code=400,
                detail={
                    "error": {
                        "code": "INVALID_CARD",
                        "description": "Card number is invalid",
                    }
                },
            )

        mm, yy = expiry.split("/")
        if int("20" + yy) < datetime.utcnow().year:
            conn.close()
            raise HTTPException(
                status_code=400,
                detail={
                    "error": {
                        "code": "EXPIRED_CARD",
                        "description": "Card has expired",
                    }
                },
            )

        cur.execute(
            """
            INSERT INTO payments
            (id, order_id, merchant_id, amount, method, status,
             card_network, card_last4)
            VALUES (%s,%s,%s,%s,'card','processing',%s,%s)
            """,
            (
                pay_id,
                order_id,
                merchant_id,
                amount,
                card_network(number),
                number[-4:],
            ),
        )

    else:
        conn.close()
        raise HTTPException(
            status_code=400,
            detail={
                "error": {
                    "code": "BAD_REQUEST_ERROR",
                    "description": "Invalid payment method",
                }
            },
        )

    conn.commit()
    conn.close()

    return {
        "id": pay_id,
        "order_id": order_id,
        "status": "processing",
    }
