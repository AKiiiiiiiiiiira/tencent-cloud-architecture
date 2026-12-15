import unittest
from unittest.mock import Mock, patch, call
from urllib.error import HTTPError, URLError
from retry_http import TimeoutRetries

URL = 'https://example.org/feed/'

@patch('retry_http.time.sleep')
class RetryTests(unittest.TestCase):
    def test_read_and_connect_timeout(self, sleep):
        fetch = Mock(side_effect=[TimeoutError(), URLError(TimeoutError()), b'ok'])
        self.assertEqual(TimeoutRetries(fetch)(URL), b'ok')
        self.assertEqual(sleep.call_args_list, [call(3), call(9)])

    def test_bounded_per_request_and_per_run(self, sleep):
        fetch = Mock(side_effect=TimeoutError())
        request = TimeoutRetries(fetch, budget=3)
        for expected in (3, 5, 6):
            with self.assertRaises(TimeoutError):
                request(URL)
            self.assertEqual(fetch.call_count, expected)

    def test_restrictions_and_forms_are_not_retried(self, sleep):
        for exc in [HTTPError(URL, code, 'blocked', {}, None) for code in (403,404,429,503)] + [URLError('other'), PermissionError()]:
            with self.assertRaises(type(exc)):
                TimeoutRetries(Mock(side_effect=exc))(URL)
        with self.assertRaises(TimeoutError):
            TimeoutRetries(Mock(side_effect=TimeoutError()))(URL, {'q':'test'})
        sleep.assert_not_called()
