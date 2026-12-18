"""Create disposable customers and fund their wallets for the 100 TPS coursework test."""
import argparse
import asyncio
import uuid
from decimal import Decimal
from pathlib import Path

import httpx


async def main_async(args: argparse.Namespace) -> None:
    base = args.base_url.rstrip("/")
    run_id = uuid.uuid4().hex[:10]
    semaphore = asyncio.Semaphore(args.concurrency)
    customer_ids: list[int] = []
    errors: list[str] = []
    client = httpx.AsyncClient(base_url=base, timeout=30)

    async def create_and_fund(index: int) -> None:
        async with semaphore:
            try:
                customer_response = await client.post("/api/v1/customers", json={
                    "full_name": f"PayLink Load Test {index}",
                    "email": f"load-{run_id}-{index}@example.com",
                    "phone": f"011{index:08d}",
                })
                customer_response.raise_for_status()
                customer_id = int(customer_response.json()["id"])
                topup_response = await client.post(
                    f"/api/v1/wallets/customer/{customer_id}/topups",
                    json={"amount": str(args.initial_balance)},
                )
                topup_response.raise_for_status()
                customer_ids.append(customer_id)
            except Exception as exc:
                errors.append(f"Customer {index}: {exc}")

    await asyncio.gather(*(create_and_fund(i) for i in range(args.count)))
    await client.aclose()
    customer_ids.sort()
    output = Path(args.output)
    output.write_text("\n".join(str(value) for value in customer_ids) + "\n", encoding="utf-8")
    print({
        "requested_customers": args.count,
        "created_and_funded": len(customer_ids),
        "initial_balance_each_egp": str(args.initial_balance),
        "customer_ids_file": str(output),
        "errors": errors[:10],
    })
    if errors:
        raise SystemExit(f"{len(errors)} customer setup operation(s) failed")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--count", type=int, default=1200)
    parser.add_argument("--initial-balance", type=Decimal, default=Decimal("1800.00"))
    parser.add_argument("--concurrency", type=int, default=20)
    parser.add_argument("--output", default="load-test-customer-ids.txt")
    args = parser.parse_args()
    if args.count < 1 or args.concurrency < 1 or args.initial_balance <= 0:
        parser.error("count, concurrency, and initial balance must be positive")
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
