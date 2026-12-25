import json
from uuid import uuid4

from redis.exceptions import RedisError

from backend.core.redis_client import get_redis_client

def main() -> None:
    client = get_redis_client()
    key = f"incidenthub:smoke-test:{uuid4()}"

    try:
        print("Redis connection:", client.ping())

        incident = {
            "id": 101,
            "title": "Database connection failure",
            "status": "OPEN",
            "priority": "HIGH",
        }

        client.set(
            key,
            json.dumps(incident),
            ex=60,
        )

        cached_data = client.get(key)

        if cached_data is None:
            raise RuntimeError("Redis key not found")

        cached_incident = json.loads(cached_data)

        assert cached_incident == incident

        print("Cached incident:", cached_incident)
        print("Remaining TTL:", client.ttl(key))

        client.delete(key)

        assert client.get(key) is None

        print("Redis smoke test passed.")

    except RedisError as exc:
        print(f"Redis connection failed: {exc}")
        raise

    finally:
        client.close()

if __name__ == "__main__":
    main()