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
