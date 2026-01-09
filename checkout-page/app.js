const API_BASE = "http://localhost:8000";
const API_KEY = "key_test_abc123";
const API_SECRET = "secret_test_xyz789";

/**
 * IMPORTANT:
 * Evaluator will provide order_id via query param
 * Example: /?order_id=order_xxx
 */
const params = new URLSearchParams(window.location.search);
const ORDER_ID = params.get("order_id");

function show(id) {
  document.querySelector('[data-test-id="payment-processing"]').style.display = "none";
  document.querySelector('[data-test-id="payment-success"]').style.display = "none";
  document.querySelector('[data-test-id="payment-failure"]').style.display = "none";
  document.querySelector(`[data-test-id="${id}"]`).style.display = "block";
}

function payUPI() {
  const vpa = document.getElementById("upi-vpa").value;
  show("payment-processing");

  fetch(API_BASE + "/api/v1/payments", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Api-Key": API_KEY,
      "X-Api-Secret": API_SECRET
    },
    body: JSON.stringify({
      order_id: ORDER_ID,
      method: "upi",
      vpa: vpa
    })
  })
  .then(r => r.ok ? show("payment-success") : show("payment-failure"))
  .catch(() => show("payment-failure"));
}

function payCard() {
  const number = document.getElementById("card-number").value;
  const expiry = document.getElementById("card-expiry").value;
  show("payment-processing");

  fetch(API_BASE + "/api/v1/payments", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Api-Key": API_KEY,
      "X-Api-Secret": API_SECRET
    },
    body: JSON.stringify({
      order_id: ORDER_ID,
      method: "card",
      card: {
        number: number,
        expiry: expiry
      }
    })
  })
  .then(r => r.ok ? show("payment-success") : show("payment-failure"))
  .catch(() => show("payment-failure"));
}
