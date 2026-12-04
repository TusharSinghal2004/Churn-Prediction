import os
import tempfile
import atexit
import sys
from pathlib import Path

# Always isolate test data from the developer's databases, including subprocess runs.
_test_directory = tempfile.TemporaryDirectory(prefix="churn-tests-")
os.environ["DATABASE_URL"] = "sqlite:///" + str(Path(_test_directory.name) / "suite.db").replace("\\", "/")

def _close_test_database():
    module = sys.modules.get("app.database")
    if module:
        from sqlalchemy.orm import close_all_sessions
        close_all_sessions()
        module.engine.dispose()
    _test_directory.cleanup()

atexit.register(_close_test_database)
os.environ["REDIS_URL"] = "memory://"
import redis
from unittest.mock import Mock
mock_r = Mock()
mock_lock = Mock()
mock_lock.acquire.return_value = True
mock_r.lock.return_value = mock_lock
redis.Redis.from_url = lambda *args, **kwargs: mock_r
redis.Redis.ping = lambda self: True
