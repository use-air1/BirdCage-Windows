from datetime import datetime, timezone
from pathlib import Path
import random
import tempfile
import unittest
import urllib.request

from birdcage.core.blocked_page_server import BlockedPageServer
from birdcage.core.browser_watchdog import identify_blocked_browser_title, is_x_browser_title
from birdcage.core.hosts_blocker import BLOCKED_HOSTS, END_MARKER, START_MARKER, HostsBlocker, HostsFileEditor
from birdcage.core.math_challenge import MathChallenge
from birdcage.core.state_store import StateStore, format_countdown, format_short_duration
from birdcage.core.url_matcher import identify_blocked_url, is_blocked_host, is_blocked_url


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



    def test_autostart_command_source_and_frozen(self):
        import sys
        orig_frozen = getattr(sys, "frozen", False)
        try:
            if hasattr(sys, "frozen"):
                delattr(sys, "frozen")
            cmd_src = HostsBlocker.autostart_command()
            self.assertIn("-m birdcage", cmd_src)

            sys.frozen = True
            cmd_exe = HostsBlocker.autostart_command()
            self.assertNotIn("-m birdcage", cmd_exe)
            self.assertTrue(cmd_exe.startswith('"') and cmd_exe.endswith('"'))
        finally:
            if orig_frozen:
                sys.frozen = orig_frozen
            elif hasattr(sys, "frozen"):
                delattr(sys, "frozen")



    def test_per_site_identification_and_blocked_page_titles(self):
        self.assertEqual(identify_blocked_url("https://x.com/home"), "X")
        self.assertEqual(identify_blocked_url("https://www.instagram.com/reels/"), "Instagram")
        self.assertEqual(identify_blocked_url("https://www.facebook.com/"), "Facebook")
        self.assertEqual(identify_blocked_url("https://www.tiktok.com/foryou"), "TikTok")
        self.assertIsNone(identify_blocked_url("https://github.com/"))

        self.assertEqual(identify_blocked_browser_title("Home / X - Google Chrome"), "X")
        self.assertEqual(identify_blocked_browser_title("Reels • Instagram - Google Chrome"), "Instagram")
        self.assertEqual(identify_blocked_browser_title("(3) Facebook — Mozilla Firefox"), "Facebook")
        self.assertEqual(identify_blocked_browser_title("TikTok - Make Your Day - Brave"), "TikTok")

        # Never loop on Birdcage's own blocked pages
        for own_title in [
            "Birdcage — X is blocked - Google Chrome",
            "Birdcage — Instagram is blocked - Google Chrome",
            "Birdcage — Facebook is blocked - Microsoft Edge",
            "Birdcage — TikTok is blocked - Brave",
            "Birdcage — Socials are blocked - Google Chrome",
        ]:
            self.assertIsNone(identify_blocked_browser_title(own_title), f"Should ignore: {own_title}")

        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(file_path=Path(tmp) / "state.json")
            server = BlockedPageServer(
                snapshot_provider=lambda: store.snapshot(is_blocked=True),
                on_toggle_goal=store.toggle_goal,
            )
            server.start(preferred_port=0)
            try:
                for site, expected_title, expected_badge in [
                    ("Instagram", "<title>Birdcage — Instagram is blocked</title>", "Birdcage Active · Instagram"),
                    ("Facebook", "<title>Birdcage — Facebook is blocked</title>", "Birdcage Active · Facebook"),
                    ("TikTok", "<title>Birdcage — TikTok is blocked</title>", "Birdcage Active · TikTok"),
                    ("X", "<title>Birdcage — X is blocked</title>", "Birdcage Active · X"),
                ]:
                    with urllib.request.urlopen(f"{server.blocked_url}?site={site}", timeout=3) as resp:
                        body = resp.read().decode("utf-8")
                        self.assertIn(expected_title, body)
                        self.assertIn(expected_badge, body)

                # Default preview without ?site=
                with urllib.request.urlopen(server.blocked_url, timeout=3) as resp:
                    body = resp.read().decode("utf-8")
                    self.assertIn("<title>Birdcage — Socials are blocked</title>", body)
            finally:
                server.stop()



    def test_selective_per_site_blocking(self):
        # Leave Facebook open while caging X, Instagram, TikTok
        subset = ["X", "Instagram", "TikTok"]
        blocked = HostsFileEditor.applying_block("127.0.0.1 localhost\n", sites=subset)
        self.assertIn("127.0.0.1 x.com", blocked)
        self.assertIn("127.0.0.1 instagram.com", blocked)
        self.assertIn("127.0.0.1 tiktok.com", blocked)
        self.assertNotIn("facebook.com", blocked)
        self.assertNotIn("fb.com", blocked)
        self.assertEqual(HostsFileEditor.blocked_sites_in_content(blocked), subset)

        # URL matcher respects enabled_sites
        self.assertEqual(identify_blocked_url("https://x.com/home", enabled_sites=subset), "X")
        self.assertEqual(identify_blocked_url("https://www.instagram.com/", enabled_sites=subset), "Instagram")
        self.assertIsNone(identify_blocked_url("https://www.facebook.com/", enabled_sites=subset))
        self.assertIsNone(identify_blocked_url("https://fb.com/page", enabled_sites=subset))

        # Watchdog title matcher respects enabled_sites
        self.assertEqual(identify_blocked_browser_title("Home / X - Google Chrome", enabled_sites=subset), "X")
        self.assertIsNone(identify_blocked_browser_title("(3) Facebook — Mozilla Firefox", enabled_sites=subset))
        self.assertIsNone(identify_blocked_browser_title("Facebook - Google Chrome", enabled_sites=subset))

        # StateStore persists enabled_sites across reload
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "state.json"
            s = StateStore(file_path=p)
            s.set_site_enabled("Facebook", False)
            self.assertEqual(s.get_enabled_sites(), ["X", "Instagram", "TikTok"])
            reloaded = StateStore(file_path=p)
            self.assertEqual(reloaded.get_enabled_sites(), ["X", "Instagram", "TikTok"])



    def test_shutdown_unblock_preserves_focus_time_without_incrementing_unblocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "state.json"
            s = StateStore(file_path=p)
            s.record_block_started(now=datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc))
            s.record_shutdown_unblock(now=datetime(2026, 12, 1, 10, 20, tzinfo=timezone.utc))
            self.assertIsNone(s.blocked_since)
            self.assertIsNone(s.relock_at)
            stats = s.today_stats()
            self.assertAlmostEqual(stats.total_blocked_seconds, 1200.0, places=1)
            self.assertEqual(stats.unblocks_completed, 0)



    def test_goldfish_memory_repeat_offender_and_shame_receipt(self):
        from birdcage.core.receipt import build_receipt_data, format_receipt_text
        from birdcage.core.blocked_page_server import render_html

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "state.json"
            s = StateStore(file_path=p)
            s.add_goal("Ship v6")
            t0 = datetime(2026, 12, 1, 10, 0, 0, tzinfo=timezone.utc)
            s.record_block_started(now=t0)
            # Peek 19 seconds after locking -> triggers Goldfish Memory
            s.record_peek_blocked(1, site="Instagram", now=datetime(2026, 12, 1, 10, 0, 19, tzinfo=timezone.utc))
            stats = s.today_stats()
            self.assertTrue(stats.goldfish_triggered)
            self.assertAlmostEqual(stats.shortest_peek_seconds, 19.0, places=1)
            self.assertEqual(stats.peeks_by_site.get("Instagram"), 1)

            # Fake feed trap + Goldfish banner rendered in HTML
            snap = s.snapshot(is_blocked=True)
            html_out = render_html(snap, site="Instagram")
            self.assertNotIn("fake-feed-trap", html_out)
            self.assertIn("GOLDFISH MEMORY UNLOCKED", html_out)
            self.assertIn("19s", html_out)

            # Repeat-offender escalation & Clown Mode
            self.assertEqual(s.escalation_tier(), 0)
            self.assertFalse(s.is_clown_mode())
            s.record_unblock_completed(now=datetime(2026, 12, 1, 10, 10, 0, tzinfo=timezone.utc), excuse="Just 2 minutes")
            self.assertTrue(s.today_stats().bird_resigned)
            self.assertEqual(s.escalation_tier(), 1)
            s.record_block_started(now=datetime(2026, 12, 1, 10, 15, 0, tzinfo=timezone.utc))
            self.assertFalse(s.today_stats().bird_resigned)
            s.record_unblock_completed(now=datetime(2026, 12, 1, 10, 20, 0, tzinfo=timezone.utc))
            self.assertEqual(s.escalation_tier(), 2)
            s.record_unblock_completed(now=datetime(2026, 12, 1, 10, 25, 0, tzinfo=timezone.utc))
            self.assertTrue(s.is_clown_mode())

            # Daily Shame Receipt calculation
            receipt = build_receipt_data(s.snapshot(is_blocked=False))
            self.assertLess(receipt.dignity_score, 30)
            self.assertEqual(receipt.goldfish_record, "19s")
            self.assertEqual(receipt.last_excuse, "Just 2 minutes")
            txt = format_receipt_text(receipt)
            self.assertIn("BIRDCAGE SHAME RECEIPT", txt)
            self.assertIn("DIGNITY SCORE", txt)



    def test_clear_hosts_fast_and_boot_cleanup_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            hosts_path = Path(tmp) / "hosts"
            hosts_path.write_text("127.0.0.1 localhost\r\n", encoding="utf-8")
            blocker = HostsBlocker(hosts_path=hosts_path)
            blocker.set_blocked(True, sites=["X", "Instagram"])
            self.assertTrue(blocker.is_currently_blocked())
            blocker.clear_hosts_fast()
            self.assertFalse(blocker.is_currently_blocked())
            self.assertEqual(hosts_path.read_text(encoding="utf-8").strip(), "127.0.0.1 localhost")

        cmd = HostsBlocker.boot_cleanup_command()
        self.assertIn("BIRDCAGE-START", cmd)
        self.assertIn("BIRDCAGE-END", cmd)
        self.assertIn("ipconfig /flushdns", cmd)


if __name__ == "__main__":
    unittest.main()
