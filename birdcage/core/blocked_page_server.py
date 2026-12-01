import html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
from typing import Callable, Optional
from urllib.parse import parse_qs, urlparse

from . import roasts
from .state_store import StateSnapshot, format_short_duration

KNOWN_SITES = {
    "x": "X",
    "twitter": "X",
    "instagram": "Instagram",
    "facebook": "Facebook",
    "tiktok": "TikTok",
}


def normalize_site(raw_site: Optional[str]) -> Optional[str]:
    if not raw_site:
        return None
    return KNOWN_SITES.get(raw_site.strip().lower())


def render_html(snapshot: StateSnapshot, site: Optional[str] = None) -> str:
    clean_site = normalize_site(site)
    page_title = (
        f"Birdcage — {clean_site} is blocked"
        if clean_site
        else "Birdcage — Socials are blocked"
    )
    badge_text = (
        f"Birdcage Active · {clean_site}"
        if clean_site
        else "Birdcage Active"
    )
    footer_target = clean_site if clean_site else "your feeds"

    headline = html.escape(roasts.format_blocked_headline(clean_site))
    subtitle = html.escape(roasts.format_blocked_subtitle(clean_site))
    focus_time = html.escape(format_short_duration(snapshot.current_focus_seconds()))
    peeks = snapshot.stats.peeks_blocked
    resisted = snapshot.stats.unblock_attempts_abandoned

    goldfish_markup = ""
    if snapshot.stats.goldfish_triggered and snapshot.stats.shortest_peek_seconds is not None:
        secs = int(round(snapshot.stats.shortest_peek_seconds))
        goldfish_markup = f"""
        <div class="goldfish-banner">
          <strong>GOLDFISH MEMORY UNLOCKED:</strong> You lasted <strong>{secs}s</strong> after locking before peeking. Literally a goldfish.
        </div>
        """

    if not snapshot.goals:
        goals_markup = """
        <div class="empty-goals">
          No goals added yet. Click the Birdcage icon in your system tray and write down what actually matters today.
        </div>
        """
    else:
        items = []
        for goal in snapshot.goals:
            checked = "checked" if goal.done else ""
            done_class = "done" if goal.done else ""
            escaped_text = html.escape(goal.text)
            escaped_id = html.escape(goal.id)
            items.append(
                f'<label class="goal {done_class}">'
                f'<input type="checkbox" {checked} onchange="toggleGoal(\'{escaped_id}\', this)" />'
                f"<span>{escaped_text}</span>"
                f"</label>"
            )
        goals_markup = '<div class="goal-list">\n' + "\n".join(items) + "\n</div>"

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(page_title)}</title>
  <style>
    :root {{
      color-scheme: dark;
      --bg: #0b0b0d;
      --card: #141418;
      --border: #26262e;
      --text: #f4f4f6;
      --muted: #9a9aa6;
      --accent: #ef4444;
      --green: #22c55e;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      background: radial-gradient(circle at top, #1b1114 0%, var(--bg) 52%);
      color: var(--text);
      font-family: "Segoe UI Variable", "Segoe UI", "Inter", system-ui, sans-serif;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 32px;
    }}
    .wrap {{ width: 100%; max-width: 660px; }}
    .badge {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 0.1em;
      text-transform: uppercase;
      color: #fca5a5;
      background: rgba(239, 68, 68, 0.14);
      border: 1px solid rgba(239, 68, 68, 0.35);
      padding: 6px 12px;
      border-radius: 999px;
      margin-bottom: 18px;
    }}
    .goldfish-banner {{
      background: rgba(245, 158, 11, 0.14);
      border: 1px solid rgba(245, 158, 11, 0.42);
      color: #fde68a;
      padding: 12px 16px;
      border-radius: 12px;
      margin-bottom: 18px;
      font-size: 14px;
      line-height: 1.45;
    }}
    h1 {{
      margin: 0 0 12px;
      font-size: clamp(28px, 5vw, 42px);
      line-height: 1.08;
      letter-spacing: -0.03em;
    }}
    .subtitle {{
      margin: 0 0 24px;
      font-size: 17px;
      line-height: 1.5;
      color: var(--muted);
    }}
    .card {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 22px 24px;
      margin-bottom: 18px;
    }}
    .card-title {{
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--muted);
      margin: 0 0 14px;
    }}
    .goal-list {{ display: flex; flex-direction: column; gap: 10px; }}
    .goal {{
      display: flex;
      align-items: flex-start;
      gap: 12px;
      padding: 10px 12px;
      border-radius: 10px;
      background: rgba(255,255,255,0.03);
      border: 1px solid rgba(255,255,255,0.05);
      cursor: pointer;
      font-size: 16px;
      line-height: 1.4;
      transition: background 0.15s ease;
    }}
    .goal:hover {{ background: rgba(255,255,255,0.06); }}
    .goal input {{
      margin-top: 3px;
      width: 18px;
      height: 18px;
      accent-color: var(--green);
      cursor: pointer;
    }}
    .goal.done span {{ text-decoration: line-through; color: var(--muted); }}
    .empty-goals {{ color: var(--muted); font-size: 15px; line-height: 1.5; }}
    .stats {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }}
    .stat {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 16px;
      text-align: center;
    }}
    .stat-value {{
      font-size: 24px;
      font-weight: 700;
      letter-spacing: -0.02em;
      margin-bottom: 4px;
    }}
    .stat-label {{ font-size: 12px; color: var(--muted); }}
    .footer {{
      margin-top: 22px;
      font-size: 13px;
      color: #6b6b76;
      text-align: center;
    }}
  </style>
</head>
<body>
  <main class="wrap">
    <div class="badge">{html.escape(badge_text)}</div>
    {goldfish_markup}
    <h1>{headline}</h1>
    <p class="subtitle">{subtitle}</p>

    <section class="card">
      <div class="card-title">Your Actual Goals For Today</div>
      {goals_markup}
    </section>

    <section class="stats">
      <div class="stat">
        <div class="stat-value">{focus_time}</div>
        <div class="stat-label">Focused today</div>
      </div>
      <div class="stat">
        <div class="stat-value">{peeks}</div>
        <div class="stat-label">Peeks caught</div>
      </div>
      <div class="stat">
        <div class="stat-value">{resisted}</div>
        <div class="stat-label">Urges defeated</div>
      </div>
    </section>

    <p class="footer">Close this tab (Ctrl+W) and get back to what you were doing. Really want {html.escape(footer_target)}? Face the Walk of Shame in your system tray.</p>
  </main>
  <script>
    async function toggleGoal(id, el) {{
      el.closest('.goal').classList.toggle('done', el.checked);
      try {{
        await fetch('/toggle-goal?id=' + encodeURIComponent(id), {{ method: 'POST' }});
      }} catch (_) {{}}
    }}
  </script>
</body>
</html>
"""


class BlockedPageServer:
    def __init__(
        self,
        snapshot_provider: Callable[[], StateSnapshot],
        on_toggle_goal: Callable[[str], None],
    ):
        self._snapshot_provider = snapshot_provider
        self._on_toggle_goal = on_toggle_goal
        self._server: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self.port: int = 0

    @property
    def blocked_url(self) -> str:
        return f"http://127.0.0.1:{self.port}/blocked"

    def start(self, preferred_port: int = 48912) -> None:
        self.stop()
        snapshot_provider = self._snapshot_provider
        on_toggle_goal = self._on_toggle_goal

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                pass

            def do_GET(self):
                parsed = urlparse(self.path)
                qs = parse_qs(parsed.query)
                site = qs.get("site", [None])[0]
                body = render_html(snapshot_provider(), site=site).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self):
                parsed = urlparse(self.path)
                if parsed.path == "/toggle-goal":
                    qs = parse_qs(parsed.query)
                    ids = qs.get("id", [])
                    if ids:
                        on_toggle_goal(ids[0])
                    body = b'{"ok":true}'
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    self.wfile.write(body)
                else:
                    self.send_response(404)
                    self.end_headers()

        try:
            self._server = ThreadingHTTPServer(("127.0.0.1", preferred_port), Handler)
        except OSError:
            self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)

        self.port = self._server.server_address[1]
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._server is not None:
            try:
                self._server.shutdown()
                self._server.server_close()
            except Exception:
                pass
            self._server = None
        self._thread = None
