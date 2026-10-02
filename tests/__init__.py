import redis
from unittest.mock import Mock
mock_r = Mock()
mock_lock = Mock()
mock_lock.acquire.return_value = True
mock_r.lock.return_value = mock_lock
redis.Redis.from_url = lambda *args, **kwargs: mock_r
redis.Redis.ping = lambda self: True
