from datetime import datetime, timezone
from pathlib import Path
import random
import tempfile
import unittest
import urllib.request

from birdcage.core.blocked_page_server import BlockedPageServer
from birdcage.core.browser_watchdog import is_x_browser_title
from birdcage.core.hosts_blocker import BLOCKED_HOSTS, END_MARKER, START_MARKER, HostsBlocker, HostsFileEditor
from birdcage.core.math_challenge import MathChallenge
from birdcage.core.state_store import StateStore, format_countdown, format_short_duration
from birdcage.core.url_matcher import is_blocked_host, is_blocked_url


class TestBirdcageCore(unittest.TestCase):
    def test_url_matcher(self):
        self.assertTrue(is_blocked_url("https://x.com/home"))
        self.assertTrue(is_blocked_url("https://www.x.com/explore"))
        self.assertTrue(is_blocked_url("http://twitter.com/elonmusk"))
        self.assertTrue(is_blocked_url("https://mobile.twitter.com/notifications"))
        self.assertTrue(is_blocked_url("x.com/home"))
        self.assertFalse(is_blocked_url("https://example.com/x.com"))
        self.assertFalse(is_blocked_url("https://notx.com"))
        self.assertFalse(is_blocked_url("http://127.0.0.1:48912/blocked"))
        self.assertTrue(is_blocked_host("pro.x.com"))
        self.assertFalse(is_blocked_host("github.com"))

    def test_browser_title_matcher(self):
        self.assertTrue(is_x_browser_title("Home / X - Google Chrome"))
        self.assertTrue(is_x_browser_title("Notifications / X — Mozilla Firefox"))
        self.assertTrue(is_x_browser_title("X. It’s what’s happening / X - Microsoft Edge"))
        self.assertTrue(is_x_browser_title("x.com - Google Chrome"))
        self.assertFalse(is_x_browser_title("Birdcage — X is blocked - Google Chrome"))
        self.assertFalse(is_x_browser_title("GitHub - Google Chrome"))

    def test_hosts_file_editor_windows_per_line(self):
        original = "127.0.0.1 localhost\n"
        blocked = HostsFileEditor.applying_block(original)
        self.assertTrue(HostsFileEditor.is_blocked(blocked))
        self.assertIn(START_MARKER, blocked)
        self.assertIn(END_MARKER, blocked)
        for host in BLOCKED_HOSTS:
            self.assertIn(f"127.0.0.1 {host}", blocked)
            self.assertIn(f"::1 {host}", blocked)

        # Idempotent apply
        blocked_twice = HostsFileEditor.applying_block(blocked)
        self.assertEqual(blocked, blocked_twice)

        # Clean remove
        unblocked = HostsFileEditor.removing_block(blocked)
        self.assertFalse(HostsFileEditor.is_blocked(unblocked))
        self.assertEqual(unblocked.strip(), "127.0.0.1 localhost")

    def test_hosts_blocker_file_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            hosts_path = Path(tmp) / "hosts"
            hosts_path.write_text("127.0.0.1 localhost\r\n", encoding="utf-8")
            blocker = HostsBlocker(hosts_path=hosts_path)
            self.assertFalse(blocker.is_currently_blocked())
            blocker.set_blocked(True)
            self.assertTrue(blocker.is_currently_blocked())
            blocker.set_blocked(False)
            self.assertFalse(blocker.is_currently_blocked())

    def test_math_challenge(self):
        rng = random.Random(42)
        for _ in range(30):
            ch = MathChallenge.generate(rng=rng)
            self.assertTrue(ch.is_correct(str(ch.answer)))
            self.assertTrue(ch.is_correct(f"  {ch.answer} \n"))
            self.assertFalse(ch.is_correct(str(ch.answer + 1)))
            self.assertFalse(ch.is_correct("nope"))

    def test_state_store_persistence_and_stats(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            store = StateStore(file_path=path)
            g = store.add_goal("Ship Windows Birdcage")
            self.assertIsNotNone(g)
            store.record_block_started(now=datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc))
            store.record_peek_blocked(2)
            store.record_unblock_attempt_started()
            store.record_unblock_attempt_abandoned()
            store.record_unblock_completed(
                relock_after=900,
                now=datetime(2026, 12, 1, 10, 30, tzinfo=timezone.utc),
            )

            reloaded = StateStore(file_path=path)
            self.assertEqual(len(reloaded.goals), 1)
            self.assertEqual(reloaded.goals[0].text, "Ship Windows Birdcage")
            stats = reloaded.today_stats()
            self.assertEqual(stats.peeks_blocked, 2)
            self.assertEqual(stats.unblock_attempts_abandoned, 1)
            self.assertEqual(stats.unblocks_completed, 1)
            self.assertAlmostEqual(stats.total_blocked_seconds, 1800.0, places=1)
            self.assertIsNotNone(reloaded.relock_at)

    def test_duration_formatters(self):
        self.assertEqual(format_short_duration(45), "45s")
        self.assertEqual(format_short_duration(125), "2m 5s")
        self.assertEqual(format_short_duration(3720), "1h 2m")
        self.assertEqual(format_countdown(900), "15:00")
        self.assertEqual(format_countdown(5.2), "0:06")

    def test_blocked_page_server(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(file_path=Path(tmp) / "state.json")
            goal = store.add_goal("Finish PR review")
            server = BlockedPageServer(
                snapshot_provider=lambda: store.snapshot(is_blocked=True),
                on_toggle_goal=store.toggle_goal,
            )
            server.start(preferred_port=0)
            try:
                with urllib.request.urlopen(server.blocked_url, timeout=3) as resp:
                    html_body = resp.read().decode("utf-8")
                    self.assertEqual(resp.status, 200)
                    self.assertIn("Finish PR review", html_body)
                    self.assertIn("Birdcage Active", html_body)

                req = urllib.request.Request(
                    f"http://127.0.0.1:{server.port}/toggle-goal?id={goal.id}",
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=3) as resp:
                    self.assertEqual(resp.status, 200)
                self.assertTrue(store.goals[0].done)
            finally:
                server.stop()



    def test_instagram_facebook_tiktok_blocking(self):
        for url in [
            "https://www.instagram.com/reels/",
            "https://instagram.com/explore",
            "https://www.facebook.com/",
            "https://m.facebook.com/watch",
            "https://fb.com/home",
            "https://www.tiktok.com/foryou",
            "https://vm.tiktok.com/abc123",
        ]:
            self.assertTrue(is_blocked_url(url), f"Expected blocked: {url}")

        for title in [
            "Instagram - Google Chrome",
            "Reels • Instagram - Microsoft Edge",
            "Facebook - Google Chrome",
            "(3) Facebook — Mozilla Firefox",
            "TikTok - Make Your Day - Google Chrome",
            "Watch trending videos | TikTok - Brave",
        ]:
            self.assertTrue(is_x_browser_title(title), f"Expected title match: {title}")

        blocked = HostsFileEditor.applying_block("127.0.0.1 localhost\n")
        for host in ["instagram.com", "www.instagram.com", "facebook.com", "www.facebook.com", "tiktok.com", "www.tiktok.com"]:
            self.assertIn(f"127.0.0.1 {host}", blocked)
            self.assertIn(f"::1 {host}", blocked)


if __name__ == "__main__":
    unittest.main()
