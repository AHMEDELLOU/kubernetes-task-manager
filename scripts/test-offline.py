"""Run in-process API tests where Windows denies even asyncio's socketpair.
This test-only event loop polls pending callbacks and never creates sockets.
Normal local development and CI use standard Python asyncio and plain pytest.
"""
import asyncio
import os
import selectors
import sys
import time
from pathlib import Path


class PollSelector(selectors.SelectSelector):
    def select(self, timeout=None):
        if not self.get_map():
            time.sleep(min(timeout if timeout is not None else 0.005, 0.005))
            return []
        return super().select(min(timeout if timeout is not None else 0.005, 0.005))


class OfflineLoop(asyncio.SelectorEventLoop):
    def __init__(self):
        super().__init__(PollSelector())

    def _make_self_pipe(self):
        pass

    def _write_to_self(self):
        pass

    def _close_self_pipe(self):
        pass


class OfflinePolicy(asyncio.DefaultEventLoopPolicy):
    def new_event_loop(self):
        return OfflineLoop()


if __name__ == '__main__':
    asyncio.set_event_loop_policy(OfflinePolicy())
    os.environ['PYTEST_DISABLE_PLUGIN_AUTOLOAD'] = '1'
    root = Path(__file__).resolve().parents[1]
    os.chdir(root)
    sys.path.insert(0,str(root))
    import pytest
    raise SystemExit(pytest.main(['-q', *sys.argv[1:]]))
