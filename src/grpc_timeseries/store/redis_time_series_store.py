import redis
from redis.maint_notifications import MaintNotificationsConfig

from ..config import get_settings


class RedisStoreDriftError(RuntimeError):
    """Raised when Redis index and value structures disagree for the same point."""


class PointConflictError(ValueError):
    """Raised when a point already exists with a different value."""


class RedisTimeSeriesStore:
    def __init__(self):
        settings = get_settings()
        self.r = redis.Redis(
            host=settings.redis.host,
            port=settings.redis.port,
            username=settings.redis.username,
            password=settings.redis.password,
            decode_responses=True,
            maint_notifications_config=MaintNotificationsConfig(enabled=False)
        )

    def _zkey(self, entity_id: str, stream: str) -> str:
        return f"energy:ts:{entity_id}:{stream}"

    def _hkey(self, entity_id: str, stream: str) -> str:
        return f"energy:val:{entity_id}:{stream}"

    def overwrite_point(self, entity_id: str, stream: str, ts_ms: int, value: float) -> None:
        zkey = self._zkey(entity_id, stream)
        hkey = self._hkey(entity_id, stream)
        ts_field = str(ts_ms)
        pipe = self.r.pipeline()
        pipe.zadd(zkey, {ts_field: ts_ms})
        pipe.hset(hkey, ts_field, str(value))
        pipe.execute()

    def create_point_if_absent(self, entity_id: str, stream: str, ts_ms: int, value: float) -> None:
        zkey = self._zkey(entity_id, stream)
        hkey = self._hkey(entity_id, stream)
        ts_field = str(ts_ms)

        pipe = self.r.pipeline()
        pipe.hexists(hkey, ts_field)
        pipe.zscore(zkey, ts_field)
        pipe.hget(hkey, ts_field)
        hash_exists, sorted_score, existing_value = pipe.execute()
        sorted_exists = sorted_score is not None

        if hash_exists != sorted_exists:
            raise RedisStoreDriftError(
                f"Point presence drift for entity_id={entity_id!r}, stream={stream!r}, timestamp_ms={ts_ms}: "
                f"hash_exists={hash_exists}, sorted_set_exists={sorted_exists}"
            )

        if not hash_exists:
            self.overwrite_point(entity_id, stream, ts_ms, value)
            return

        if float(existing_value) != float(value):
            raise PointConflictError(
                f"Point already exists with different value for entity_id={entity_id!r}, "
                f"stream={stream!r}, timestamp_ms={ts_ms}"
            )

    def get_point(self, entity_id: str, stream: str, ts_ms: int) -> float:
        hkey = self._hkey(entity_id, stream)
        v = self.r.hget(hkey, str(ts_ms))
        if v is None:
            raise KeyError(f"Point not found for entity_id={entity_id!r}, stream={stream!r}, timestamp_ms={ts_ms}")
        return float(v)

    def _point_presence(self, entity_id: str, stream: str, ts_ms: int) -> bool:
        zkey = self._zkey(entity_id, stream)
        hkey = self._hkey(entity_id, stream)
        ts_field = str(ts_ms)
        pipe = self.r.pipeline()
        pipe.hexists(hkey, ts_field)
        pipe.zscore(zkey, ts_field)
        hash_exists, sorted_score = pipe.execute()
        sorted_exists = sorted_score is not None

        if hash_exists != sorted_exists:
            raise RedisStoreDriftError(
                f"Point presence drift for entity_id={entity_id!r}, stream={stream!r}, timestamp_ms={ts_ms}: "
                f"hash_exists={hash_exists}, sorted_set_exists={sorted_exists}"
            )

        return hash_exists

    def point_exists(self, entity_id: str, stream: str, ts_ms: int) -> bool:
        return self._point_presence(entity_id, stream, ts_ms)

    def delete_existing_point(self, entity_id: str, stream: str, ts_ms: int) -> bool:
        if not self._point_presence(entity_id, stream, ts_ms):
            return False

        zkey = self._zkey(entity_id, stream)
        hkey = self._hkey(entity_id, stream)
        ts_field = str(ts_ms)
        pipe = self.r.pipeline()
        pipe.zrem(zkey, ts_field)
        pipe.hdel(hkey, ts_field)
        zrem_count, hdel_count = pipe.execute()

        if zrem_count != 1 or hdel_count != 1:
            raise RedisStoreDriftError(
                f"Point delete drift for entity_id={entity_id!r}, stream={stream!r}, timestamp_ms={ts_ms}: "
                f"zrem_count={zrem_count}, hdel_count={hdel_count}"
            )

        return True

    def get_points_in_range(
        self,
        entity_id: str,
        stream: str,
        start_ms: int,
        end_ms: int,
        limit: int = 0,
    ) -> list[tuple[int, float]]:
        zkey = self._zkey(entity_id, stream)
        hkey = self._hkey(entity_id, stream)

        zrange_kwargs: dict[str, int] = {}
        if limit > 0:
            zrange_kwargs = {"start": 0, "num": limit}

        ts_fields = self.r.zrangebyscore(zkey, start_ms, end_ms, **zrange_kwargs)

        if not ts_fields:
            return []

        values = self.r.hmget(hkey, ts_fields)
        points = []
        for ts_str, v in zip(ts_fields, values):
            if v is None:
                raise RedisStoreDriftError(
                    f"Point value drift for entity_id={entity_id!r}, stream={stream!r}, "
                    f"timestamp_ms={ts_str}: sorted set entry has no hash value"
                )
            points.append((int(ts_str), float(v)))
        return points
