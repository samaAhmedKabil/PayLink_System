"""Simple API load test. Fund the test wallet before running this script."""
import argparse
import asyncio
import statistics
import time
import uuid
from decimal import Decimal
import httpx


async def run(args):
    base = args.base_url.rstrip("/")
    semaphore = asyncio.Semaphore(args.max_in_flight)
    latencies = []
    statuses = []
    errors = []
    started = time.perf_counter()
    client = httpx.AsyncClient(timeout=args.timeout)
    customer_ids = []
    if args.customer_ids_file:
        from pathlib import Path
        customer_ids = [int(line.strip()) for line in Path(args.customer_ids_file).read_text(encoding="utf-8").splitlines() if line.strip()]
    elif args.customer_ids:
        customer_ids = [int(value.strip()) for value in args.customer_ids.split(",") if value.strip()]
    elif args.customer_id is not None:
        customer_ids = [args.customer_id]
    if not customer_ids:
        raise SystemExit("Provide --customer-ids-file, --customer-ids, or --customer-id")
    required_customers = (args.rps * args.seconds + 4) // 5
    if len(customer_ids) < required_customers:
        print(f"WARNING: {len(customer_ids)} customer(s) supplied. The configured velocity rule allows only 5 payments per customer per 60 seconds; target run ideally needs at least {required_customers} funded customers.")

    async def request(index: int):
        async with semaphore:
            request_started = time.perf_counter()
            try:
                response = await client.post(f"{base}/api/v1/payments", json={
                    "customer_id": customer_ids[index % len(customer_ids)],
                    "biller_code": args.biller_code,
                    "customer_identifier": f"{args.identifier_prefix}-{index}",
                    "amount": str(args.amount),
                    "idempotency_key": f"load-{uuid.uuid4().hex}",
                })
                latencies.append(time.perf_counter() - request_started)
                statuses.append(response.status_code)
                if response.status_code >= 400:
                    errors.append(response.text[:250])
            except Exception as exc:
                errors.append(str(exc))

    tasks = []
    interval = 1.0 / args.rps
    total = args.rps * args.seconds
    schedule_started = time.perf_counter()
    for i in range(total):
        target = schedule_started + i * interval
        delay = target - time.perf_counter()
        if delay > 0:
            await asyncio.sleep(delay)
        tasks.append(asyncio.create_task(request(i)))
    await asyncio.gather(*tasks)
    await client.aclose()

    elapsed = time.perf_counter() - started
    successful = sum(1 for status in statuses if status == 201)
    p95 = statistics.quantiles(latencies, n=20)[18] if len(latencies) >= 20 else (max(latencies) if latencies else 0)
    print({
        "requested": total,
        "completed_http_201": successful,
        "http_errors": len(statuses) - successful,
        "transport_errors": len(errors) - (len(statuses) - successful),
        "elapsed_seconds": round(elapsed, 2),
        "actual_requests_per_second": round(len(statuses) / elapsed, 2),
        "mean_latency_ms": round(statistics.mean(latencies) * 1000, 2) if latencies else None,
        "p95_latency_ms": round(p95 * 1000, 2),
        "sample_errors": errors[:5],
    })


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--customer-id", type=int, help="Single customer ID (not sufficient for full 100 TPS test)")
    parser.add_argument("--customer-ids", help="Comma-separated customer IDs")
    parser.add_argument("--customer-ids-file", help="One customer ID per line, produced by prepare_load_test.py")
    parser.add_argument("--biller-code", default="ELECTROCO")
    parser.add_argument("--identifier-prefix", default="METER-LOAD")
    parser.add_argument("--amount", type=Decimal, default=Decimal("350.00"))
    parser.add_argument("--rps", type=int, default=100)
    parser.add_argument("--seconds", type=int, default=60)
    parser.add_argument("--timeout", type=float, default=15)
    parser.add_argument("--max-in-flight", type=int, default=500)
    args = parser.parse_args()
    asyncio.run(run(args))


if __name__ == "__main__":
    main()
