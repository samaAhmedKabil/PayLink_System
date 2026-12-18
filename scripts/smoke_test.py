import argparse
import time
import uuid
import httpx


def main() -> None:
    parser = argparse.ArgumentParser(description="PayLink local deployment smoke test")
    parser.add_argument("--base-url", default="http://localhost:8000")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    unique = uuid.uuid4().hex[:10]
    with httpx.Client(base_url=base, timeout=20) as client:
        last_error = None
        for _ in range(30):
            try:
                response = client.get("/api/v1/health")
                if response.status_code == 200:
                    break
            except Exception as exc:  # startup race while containers become ready
                last_error = exc
            time.sleep(2)
        else:
            raise SystemExit(f"API did not become healthy: {last_error}")

        customer = client.post("/api/v1/customers", json={
            "full_name": "PayLink Smoke Test",
            "email": f"smoke-{unique}@example.com",
            "phone": f"010{unique[:8]}",
        })
        customer.raise_for_status()
        customer_id = customer.json()["id"]

        topup = client.post(f"/api/v1/wallets/customer/{customer_id}/topups", json={"amount": "1000.00"})
        topup.raise_for_status()

        inquiry = client.post("/api/v1/billers/ELECTROCO/inquiries", json={"customer_identifier": f"METER-{unique}"})
        inquiry.raise_for_status()
        assert inquiry.json()["amount_due"] == "350.00"
        assert inquiry.json()["service_fee"] == "2.50"
        assert inquiry.json()["total_amount"] == "352.50"

        payment = client.post("/api/v1/payments", json={
            "customer_id": customer_id,
            "biller_code": "ELECTROCO",
            "customer_identifier": f"METER-{unique}",
            "amount": "350.00",
            "idempotency_key": f"smoke-{unique}-payment",
        })
        payment.raise_for_status()
        assert payment.json()["status"] == "Completed", payment.json()

        wallet = client.get(f"/api/v1/wallets/customer/{customer_id}")
        wallet.raise_for_status()
        assert wallet.json()["available_balance"] == "647.50", wallet.json()
        print("PayLink smoke test passed: registration, top-up, ElectroCo inquiry, payment and wallet balance.")


if __name__ == "__main__":
    main()
