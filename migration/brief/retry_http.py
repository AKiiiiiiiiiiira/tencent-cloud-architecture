"""Bounded retries for read-only HTTP requests made during one collection."""
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit


class TimeoutRetries:
    def __init__(self, fetch, budget=6):
        self.fetch = fetch
        self.remaining = budget

    def __call__(self, address, form=None):
        for delay in (3, 9, None):
            try:
                return self.fetch(address, form)
            except (TimeoutError, URLError) as exc:
                reason = exc.reason if isinstance(exc, URLError) else exc
                if (isinstance(exc, HTTPError) or not isinstance(reason, TimeoutError)
                        or form is not None or not delay or self.remaining <= 0):
                    raise
                self.remaining -= 1
                print(urlsplit(address).hostname, f'请求超时，{delay} 秒后重试', flush=True)
                time.sleep(delay)
