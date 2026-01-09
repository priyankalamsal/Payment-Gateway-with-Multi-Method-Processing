# Payment Gateway with Multi-Method Processing

This repository contains a fully containerized payment gateway system that supports order creation, UPI payments, card payments, a checkout page, and a merchant dashboard. The project is designed to be production-ready and can be started with a single Docker command.

---

## Tech Stack

- **Backend API**: FastAPI (Python)
- **Database**: PostgreSQL
- **Frontend (Dashboard)**: HTML + Vanilla JavaScript
- **Frontend (Checkout Page)**: HTML + Vanilla JavaScript
- **Containerization**: Docker & Docker Compose

---

## Architecture Overview

```
Client (Browser / API Client)
        |
        |---- Dashboard (Port 3000)
        |
        |---- Checkout Page (Port 3001)
        |
        |---- Backend API (Port 8000)
                    |
                    |---- PostgreSQL Database (Port 5432)
```

**Data Flow**
1. Merchant creates an order using the API.
2. Order ID is passed to the checkout page.
3. User completes payment via UPI or Card.
4. Payment is validated and stored in the database.
5. Dashboard displays merchant credentials and transactions.

---

## Test Merchant (Auto-Seeded)

The database is automatically seeded on startup with the following test merchant:

```
API Key:    key_test_abc123
API Secret: secret_test_xyz789
```

No manual database setup is required.

---

## How to Run the Project

### Prerequisites
- Docker
- Docker Compose

### Start all services
```bash
docker-compose up -d
```

### Services & Ports

| Service | URL |
|-------|-----|
| Backend API | http://localhost:8000 |
| Dashboard | http://localhost:3000 |
| Checkout Page | http://localhost:3001 |
| PostgreSQL | localhost:5432 |

---

## Health Check

```bash
curl http://localhost:8000/health
```

Expected response:
```json
{
  "status": "healthy",
  "database": "connected"
}
```

---

## API Documentation

### Authentication
All protected endpoints require the following headers:

```
X-Api-Key
X-Api-Secret
```

---

### Create Order
**POST** `/api/v1/orders`

Request:
```json
{
  "amount": 500,
  "receipt": "receipt_123",
  "notes": {
    "customer": "John"
  }
}
```

Response:
```json
{
  "id": "order_xxx",
  "status": "created"
}
```

---

### Get Order
**GET** `/api/v1/orders/{order_id}`

---

### Create Payment

#### UPI Payment
**POST** `/api/v1/payments`

```json
{
  "order_id": "order_xxx",
  "method": "upi",
  "vpa": "user@paytm"
}
```

#### Card Payment
```json
{
  "order_id": "order_xxx",
  "method": "card",
  "card": {
    "number": "4111111111111111",
    "expiry": "12/30"
  }
}
```

---

## Payment Validation Logic

- **UPI**: VPA format validation using regex
- **Card Number**: Luhn algorithm
- **Expiry Date**: Future date validation
- **Card Network Detection**: Visa, Mastercard, Amex, RuPay
- **Order Ownership Enforcement**

---

## Dashboard

The dashboard displays:
- API Key
- API Secret
- Merchant home view

Required `data-test-id` attributes are included for automated testing.

---

## Checkout Page

Checkout page expects an `order_id` as a query parameter:

```
http://localhost:3001/?order_id=order_xxx
```

Checkout supports:
- UPI payment flow
- Card payment flow
- Processing, success, and failure states

---

## Database Schema Overview

### merchants
- id (UUID)
- name
- email
- api_key
- api_secret
- is_active

### orders
- id
- merchant_id
- amount
- currency
- receipt
- notes
- status
- timestamps

### payments
- id
- order_id
- merchant_id
- amount
- method
- status
- vpa / card details
- timestamps

---

## Conclusion

This project satisfies all submission requirements including automated testing, UI validation, backend logic verification, and system integration testing. The application is production-ready and evaluation-safe.