"""Windows widget verification; no YouTube credentials or requests."""
import queue
import tempfile
import time
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

from platforms.youtube.dashboard import open_dashboard
from platforms.youtube.monitor import Video
from platforms.youtube.intelligence import APIError


def widgets(root):
    for child in root.winfo_children():
        yield child
        yield from widgets(child)


def button(root, title):
    return next(w for w in widgets(root) if isinstance(w, tk.Button) and w['text'] == title)


def until(root, condition, timeout=3):
    expires = time.monotonic() + timeout
    while time.monotonic() < expires:
        root.update()
        if condition():
            return
        time.sleep(.02)
    raise AssertionError('UI condition did not become true')


class DashboardTests(unittest.TestCase):
    def test_monitor_watchlist_and_analytics_navigation(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest('A native Tk display is required')
        root.withdraw()
        self.addCleanup(root.destroy)
        seen = queue.Queue()
        class FakeClient:
            cancelled = lambda self: False
            def __init__(self, key, budget):
                seen.put(key)
            def resolve(self, target):
                if target == '@bad-channel':
                    raise APIError('Unexpected YouTube channels list structure.',item_local=True)
                return ('Local test channel', 'test-playlist')
            def uploads(self, playlist):
                return ('x'*11,)
            def videos(self, ids):
                return [Video('x'*11, 'Offline test fixture', '2026-07-01T12:00:00Z', '1234', '30', '5')], []
        with tempfile.TemporaryDirectory() as tmp, patch('platforms.youtube.dashboard.Client', FakeClient):
            win = open_dashboard(root, tmp)
            win.geometry('820x480')
            root.update()
            for name in ('Overview','Live Monitor','Channel Watchlist','Meme Discovery','Upload Planner',
                         'Audience Analytics','Timing Intelligence','Settings'):
                item = button(win,name)
                self.assertTrue(item.winfo_ismapped(),name)
                self.assertLessEqual(item.winfo_x()+item.winfo_width(),win.winfo_width(),name)
                item.invoke()
                root.update()
            next(w for w in widgets(win) if isinstance(w,tk.Entry) and w['show']=='*').insert(0,'offline-test-key')
            button(win,'Channel Watchlist').invoke()
            next(w for w in widgets(win) if isinstance(w,tk.Text)).insert('1.0','@bad-channel\n@test-channel')
            button(win,'SAVE CHANNELS').invoke()
            button(win,'Live Monitor').invoke()
            root.update()
            tree = next(w for w in widgets(win) if isinstance(w,ttk.Treeview) and w.winfo_ismapped())
            button(win,'START').invoke()
            until(root,lambda:bool(tree.get_children()))
            self.assertEqual(seen.get_nowait(),'offline-test-key')
            values = tree.item(tree.get_children()[0],'values')
            self.assertIn('1,234',values)
            self.assertTrue(any('13:00 BST' in v for v in values))
            button(win,'Timing Intelligence').invoke()
            root.update()
            patterns = next(w for w in widgets(win) if isinstance(w,ttk.Treeview) and w.winfo_ismapped())
            self.assertEqual(len(patterns.get_children()),1)
            self.assertEqual(patterns.item(patterns.get_children()[0],'values')[5],'13:00')
            button(win,'Channel Watchlist').invoke()
            root.update()
            status = next(w for w in widgets(win) if isinstance(w,ttk.Treeview) and w.winfo_ismapped())
            self.assertTrue(any('Channel error' in status.item(i,'values') for i in status.get_children()))
            self.assertTrue(any('Monitoring' in status.item(i,'values') for i in status.get_children()))
            self.assertIn('fieldbackground',ttk.Style(win).element_options('PulseYT.Treeview.field'))
            button(win,'Live Monitor').invoke()
            self.assertTrue(any('1 of 2 channels refreshed' in w.getvar(w['textvariable'])
                                for w in widgets(win) if isinstance(w,tk.Label) and w['textvariable']))
            button(win,'COPY MONITOR LOG').invoke()
            copied = win.clipboard_get()
            self.assertIn('Scan completed: 1/2 channels',copied)
            self.assertIn('Channel @bad-channel: Channel error',copied)
            self.assertIn('Offline test fixture',copied)
            self.assertIn('https://www.youtube.com/watch?v='+'x'*11,copied)
            self.assertNotIn('offline-test-key',copied)
            button(win,'STOP').invoke()
            button(win,'COPY MONITOR LOG').invoke()
            self.assertIn('Monitoring stopped.',win.clipboard_get())
            self.assertFalse(tree.get_children())
            button(win,'Audience Analytics').invoke()
            button(win,'OPEN AUDIENCE ANALYTICS').invoke()
            root.update()
            self.assertTrue(any(isinstance(w,tk.Toplevel) and 'Audience Analytics' in w.title() for w in widgets(win)))
            win.destroy()

