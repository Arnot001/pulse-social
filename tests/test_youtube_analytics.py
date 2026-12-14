import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import urlopen

from platforms.youtube import analytics as a


class AnalyticsTests(unittest.TestCase):
    def test_report_limits_and_mine(self):
        class Fake:
            def open(self, request, timeout):
                self.request = request
                return io.BytesIO(b'{"columnHeaders":[{"name":"country"}],"rows":[["GB"]]}')
        transport = Fake()
        self.assertEqual(a.report('session', 'Geography', '2025-03-01', '2025-03-03', opener=transport),
                         (['country'], [['GB']]))
        params = parse_qs(urlsplit(transport.request.full_url).query)
        self.assertEqual(params['ids'], ['channel==MINE'])
        self.assertEqual(params['maxResults'], ['200'])
        self.assertEqual(transport.request.get_header('Authorization'), 'Bearer session')
        self.assertNotIn('session', transport.request.full_url)
        with self.assertRaises(ValueError):
            a.report('session', 'Performance', '2025-01-01', '2025-06-01', opener=transport)
        with self.assertRaises(ValueError):
            a.report('session', 'Video retention', '2025-01-01', '2025-01-01', 'fake', transport)

    def test_loopback_pkce_and_state(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'client.json'
            path.write_text(json.dumps({'installed': {'client_id': 'fake.apps.googleusercontent.com',
                                                       'client_secret': 'fake-secret'}}))
            confirmation = {}
            def browser(url):
                args = parse_qs(urlsplit(url).query)
                confirmation.update(args)
                def callback():
                    redirect = args['redirect_uri'][0]
                    # The bad callback must not prevent the real one from completing.
                    try:
                        urlopen(redirect + '?state=wrong&code=wrong', timeout=2)
                    except OSError:
                        pass
                    with urlopen(redirect + '?' + urlencode({'state': args['state'][0],
                                                            'code': 'expected'}), timeout=2):
                        pass
                threading.Thread(target=callback, daemon=True).start()
                return True
            with patch.object(a, 'exchange', return_value={'access_token': 'session',
                                            'scope': ' '.join(a.SCOPES)}) as exchange:
                self.assertEqual(a.authorize(path, threading.Event(), browser, 4), 'session')
                request = exchange.call_args.args[0]
                payload = parse_qs(request.data.decode())
                self.assertEqual(request.full_url, a.TOKEN)
                self.assertEqual(payload['code'], ['expected'])
                self.assertEqual(confirmation['code_challenge_method'], ['S256'])
                self.assertEqual(confirmation['access_type'], ['online'])
                self.assertNotEqual(payload['code_verifier'], confirmation['code_challenge'])
                self.assertEqual(set(confirmation['scope'][0].split()), set(a.SCOPES))

    def test_bad_configuration_handles_without_leak(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'client.json'
            path.write_text('not JSON private-marker')
            with self.assertRaisesRegex(ValueError, 'valid Google Desktop OAuth') as error:
                a.desktop_config(path)
            self.assertNotIn('private-marker', str(error.exception))


if __name__ == '__main__':
    unittest.main()
