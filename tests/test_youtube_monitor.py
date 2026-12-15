import io
import json
import unittest
from urllib.error import HTTPError
from unittest.mock import Mock
from platforms.youtube.monitor import parse_ids, fetch_videos

A='abcdefghijk'; B='lmnopqrstuv'

class MonitorTests(unittest.TestCase):
    def test_links_and_dedup(self):
        self.assertEqual(parse_ids(f'{A}\nhttps://youtu.be/{A}?t=1 https://www.youtube.com/shorts/{B}'),(A,B))
    def test_bad_links(self):
        for value in ('','https://youtube.com.evil/shorts/'+A,'http://youtu.be/'+A,'https://evil@youtube.com/shorts/'+A,'https://youtube.com:81/shorts/'+A):
            with self.subTest(value=value), self.assertRaises(ValueError): parse_ids(value)
    def test_limit(self):
        with self.assertRaises(ValueError): parse_ids(' '.join(f'{i:011d}' for i in range(51)))
    def test_raw_counts_missing_and_key_header(self):
        data={'items':[{'id':A,'snippet':{'title':'Video','publishedAt':'2026-12-12T12:00:00Z'},'statistics':{'viewCount':'123','likeCount':'0'}},{'id':'zzzzzzzzzzz'}]}
        opener=Mock(); opener.open.return_value=io.BytesIO(json.dumps(data).encode())
        stamp, rows, missing=fetch_videos('secret-key',(A,B),opener)
        self.assertEqual((rows[0].views,rows[0].likes,rows[0].comments),('123','0','Unavailable'))
        self.assertEqual(missing,(B,)); self.assertIsNotNone(stamp.tzinfo)
        req=opener.open.call_args.args[0]; self.assertNotIn('secret-key',req.full_url); self.assertEqual(req.get_header('X-goog-api-key'),'secret-key')
    def test_error_redacts_key(self):
        opener=Mock(); opener.open.side_effect=HTTPError('https://example.com/secret-key',403,'secret-key',{},None)
        with self.assertRaisesRegex(RuntimeError,'HTTP 403') as ctx: fetch_videos('secret-key',(A,),opener)
        self.assertNotIn('secret-key',str(ctx.exception))
    def test_bad_response(self):
        opener=Mock(); opener.open.return_value=io.BytesIO(b'{"items":null}')
        with self.assertRaises(RuntimeError): fetch_videos('secret-key',(A,),opener)


class VideoEvidenceTests(unittest.TestCase):
    def test_new_upload_excludes_restores_duplicates_unknown_and_future(self):
        from datetime import datetime, timezone
        from platforms.youtube.monitor import Video, new_upload
        cutoff = datetime(2026,12,14,19,0,tzinfo=timezone.utc)
        observed = cutoff.replace(minute=3)
        def check(published, seen=()):
            return new_upload(Video('x'*11,'Example',published,'32','2','1'),seen,cutoff,observed)
        self.assertTrue(check('2026-12-14T19:01:00Z'))
        self.assertFalse(check('2026-12-14T19:01:00Z', ('x'*11,)))
        self.assertFalse(check('2026-12-14T18:59:59Z'))
        self.assertFalse(check('2026-12-14T19:00:00Z'))
        self.assertFalse(check('2026-12-14T19:04:00Z'))
        self.assertFalse(check('2026-12-14T19:01:00'))
        self.assertFalse(check('Unavailable'))

    def test_duration_and_canonical_links_use_typed_api_fields(self):
        from platforms.youtube.monitor import Video, canonical_links, duration_seconds, parse_video_result
        self.assertEqual(duration_seconds('P1DT2H5M8S'),93908)
        self.assertEqual(duration_seconds('PT0S'),0)
        for bad in ('P','P1DT','PT','-PT1M','PTunknown',None,20):
            self.assertIsNone(duration_seconds(bad))
        ident, channel = 'x'*11,'UC'+'a'*22
        _, values, _ = parse_video_result({'items':[{'id':ident,'snippet':{'channelId':channel},
            'contentDetails':{'duration':'PT37S'}}]},[ident])
        self.assertEqual(values[0].duration_seconds,37)
        self.assertEqual(canonical_links(values[0]),
                         ('https://www.youtube.com/watch?v='+ident,'https://www.youtube.com/channel/'+channel))
        self.assertEqual(canonical_links(Video('https://example.invalid','x','','','','','https://example.invalid')),('',''))
