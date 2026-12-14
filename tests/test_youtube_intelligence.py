import io
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

from platforms.youtube.intelligence import APIError, Budget, Client, LIST_KINDS, channel_input, load_watchlist, save_watchlist, quota_wait_ms


class Opener:
    def __init__(self):
        self.calls = []
    def open(self, request, timeout):
        endpoint = urlsplit(request.full_url).path.rsplit('/',1)[1]
        query = parse_qs(urlsplit(request.full_url).query)
        self.calls.append((endpoint,query))
        if 'q' in query and query['q'] == ['quota']:
            raise HTTPError(request.full_url,403,'no',{},io.BytesIO(b'{"error":{"errors":[{"reason":"quotaExceeded"}]}}'))
        if endpoint == 'channels':
            items = [{'snippet':{'title':'Channel'},'contentDetails':{'relatedPlaylists':{'uploads':'UU1234'}}}]
        elif endpoint == 'videos':
            items = [{'id':v,'statistics':{'viewCount':'720'}} for v in query['id'][0].split(',')]
        elif endpoint == 'playlistItems':
            items = [{'contentDetails':{'videoId':'a'*11}},{'contentDetails':{'videoId':'bad'}}]
        else:
            items = [{'id':{'videoId':'b'*11}}]
        assert 'secret' not in request.full_url
        assert request.get_header('X-goog-api-key') == 'secret'
        assert 'kind,pageInfo(totalResults,resultsPerPage)' in query['fields'][0]
        return io.BytesIO(json.dumps({'kind':LIST_KINDS[endpoint],'pageInfo':{'totalResults':len(items),'resultsPerPage':len(items)},'items':items}).encode())


class IntelligenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)

    def test_strict_channel_resolution_and_user_inputs_only(self):
        f = self.path / 'watch.json'
        values = save_watchlist(f,['https://www.youtube.com/@Funny/videos','@funny','UC'+'x'*22])
        self.assertEqual(values,['@Funny','UC'+'x'*22])
        self.assertEqual(load_watchlist(f),values)
        for url in ('https://youtube.com.evil/@handle','https://creds@youtube.com/@handle','https://youtube.com:8/@handle','https://youtu.be/abc'):
            with self.assertRaises(ValueError): channel_input(url)

    def test_pacific_budget_and_restart(self):
        f = self.path / 'budget.json'
        now = datetime(2026,7,8,6,59,tzinfo=timezone.utc)
        b = Budget(f,now=lambda:now)
        for _ in range(40): b.charge(search=True)
        with self.assertRaises(APIError): Budget(f,now=lambda:now).charge(search=True)
        self.assertEqual(b.charge()['day'],'2026-07-07')
        now = now.replace(hour=7,minute=0)
        self.assertEqual(b.charge(search=True),dict(day='2026-07-08',search=1,regular=0))

    def test_reset_wait_handles_pacific_dst(self):
        from zoneinfo import ZoneInfo
        tz = ZoneInfo('America/Los_Angeles')
        self.assertEqual(quota_wait_ms(datetime(2026,3,8,0,tzinfo=tz)), 23*3600_000+2000)
        self.assertEqual(quota_wait_ms(datetime(2026,11,1,0,tzinfo=tz)), 25*3600_000+2000)

    def test_playlist_batched_stats_and_explicit_region(self):
        o = Opener()
        c = Client('secret',Budget(self.path/'budget.json'),o)
        self.assertEqual(c.resolve('@Funny'),('Channel','UU1234'))
        self.assertEqual(c.uploads('UU1234'),('a'*11,))
        ids = [f'abc{i:08}' for i in range(51)]
        rows,missing = c.videos(ids+ids)
        self.assertEqual(len(rows),51)
        self.assertEqual(missing,[])
        self.assertEqual([len(q['id'][0].split(',')) for e,q in o.calls if e=='videos'],[50,1])
        self.assertEqual(c.discover('British humour')[0]['id']['videoId'],'b'*11)
        self.assertEqual(o.calls[-1][1]['regionCode'],['GB'])
        with self.assertRaises(APIError) as e: c.discover('quota')
        self.assertTrue(e.exception.quota)
        self.assertNotIn('secret',str(e.exception))

    def test_cancelled_scan_spends_no_next_request(self):
        o = Opener()
        c = Client('secret',Budget(self.path/'budget.json'),o)
        c.cancelled = lambda: bool(o.calls)
        ids = [f'abc{i:08}' for i in range(51)]
        with self.assertRaisesRegex(APIError,'Scan stopped'):
            c.videos(ids)
        self.assertEqual(len(o.calls),1)

    def test_absent_items_requires_zero_and_valid_envelope(self):
        c = Client('secret',Budget(self.path/'budget.json'))
        envelope = {'kind':LIST_KINDS['channels'],'pageInfo':{'totalResults':0,'resultsPerPage':0}}
        def use(obj):
            c.opener = type('Fixture',(),{'open':lambda self,request,timeout:io.BytesIO(json.dumps(obj).encode())})()
        for body in (envelope,{**envelope,'items':[]}):
            use(body)
            self.assertIsNone(c.resolve('@Funny'))
            self.assertEqual(c.diagnostics[-1]['shape'],'confirmed-empty')
        for body in ({},{**envelope,'items':None},{**envelope,'error':{}},
            {**envelope,'pageInfo':{'totalResults':True,'resultsPerPage':0}},
            {**envelope,'pageInfo':{'totalResults':1,'resultsPerPage':0}},
            {**envelope,'kind':'bad secret @Funny'}):
            use(body)
            with self.assertRaises(APIError) as e:
                c.resolve('@Funny')
            self.assertTrue(e.exception.item_local)
            self.assertEqual(c.diagnostics[-1]['channel'],'@Funny')
            self.assertNotIn('secret',str(c.diagnostics[-1]))
