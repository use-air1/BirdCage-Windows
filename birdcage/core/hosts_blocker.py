import os
from pathlib import Path
import subprocess
import sys
from typing import List, Optional

START_MARKER = "# >>> BIRDCAGE-START >>>"
END_MARKER = "# <<< BIRDCAGE-END <<<"

BLOCKED_HOSTS: List[str] = [
    # X / Twitter
    "x.com",
    "www.x.com",
    "mobile.x.com",
    "api.x.com",
    "pro.x.com",
    "tweetdeck.x.com",
    "twitter.com",
    "www.twitter.com",
    "mobile.twitter.com",
    "api.twitter.com",
    "tweetdeck.twitter.com",
    "syndication.twitter.com",
    "abs.twimg.com",
    "pbs.twimg.com",
    # Instagram
    "instagram.com",
    "www.instagram.com",
    "m.instagram.com",
    "i.instagram.com",
    "graph.instagram.com",
    # Facebook
    "facebook.com",
    "www.facebook.com",
    "m.facebook.com",
    "mbasic.facebook.com",
    "web.facebook.com",
    "l.facebook.com",
    "lm.facebook.com",
    "fb.com",
    "www.fb.com",
    # TikTok
    "tiktok.com",
    "www.tiktok.com",
    "m.tiktok.com",
    "vm.tiktok.com",
    "vt.tiktok.com",
]

TASK_NAME = "BirdcageAutoStart"


class HostsBlockerError(Exception):
    pass


class HostsFileEditor:
    @staticmethod
    def is_blocked(content: str) -> bool:
        return START_MARKER in content and END_MARKER in content

    @staticmethod
    def removing_block(content: str) -> str:
        lines = content.splitlines()
        result: List[str] = []
        skipping = False
        for line in lines:
            stripped = line.strip()
            if stripped == START_MARKER:
                skipping = True
                continue
            if skipping:
                if stripped == END_MARKER:
                    skipping = False
                continue
            result.append(line)
        while result and result[-1] == "":
            result.pop()
        if not result:
            return ""
        return "\n".join(result) + "\n"

    @staticmethod
    def applying_block(content: str) -> str:
        cleaned = HostsFileEditor.removing_block(content)
        # Windows DNS resolver handles one hostname per line reliably
        # (long lines with >9 hosts can be truncated by Windows dnscache).
        block_lines = [START_MARKER]
        for host in BLOCKED_HOSTS:
            block_lines.append(f"127.0.0.1 {host}")
            block_lines.append(f"::1 {host}")
        block_lines.append(END_MARKER)
        block_text = "\n".join(block_lines) + "\n"
        if not cleaned:
            return block_text
        prefix = cleaned if cleaned.endswith("\n") else cleaned + "\n"
        return prefix + "\n" + block_text


def default_windows_hosts_path() -> Path:
    sys_root = os.environ.get("SystemRoot", r"C:\Windows")
    return Path(sys_root) / "System32" / "drivers" / "etc" / "hosts"


class HostsBlocker:
    def __init__(self, hosts_path: Optional[Path] = None):
        self.hosts_path = Path(hosts_path) if hosts_path else default_windows_hosts_path()

    def is_currently_blocked(self) -> bool:
        try:
            content = self.hosts_path.read_text(encoding="utf-8", errors="replace")
            return HostsFileEditor.is_blocked(content)
        except OSError:
            return False

    def set_blocked(self, blocked: bool) -> None:
        try:
            if self.hosts_path.exists():
                content = self.hosts_path.read_text(encoding="utf-8", errors="replace")
            else:
                content = ""
            updated = (
                HostsFileEditor.applying_block(content)
                if blocked
                else HostsFileEditor.removing_block(content)
            )
            updated_crlf = updated.replace("\r\n", "\n").replace("\n", "\r\n")
            with open(self.hosts_path, "w", encoding="utf-8", newline="") as f:
                f.write(updated_crlf)
        except PermissionError as exc:
            raise HostsBlockerError(
                "Permission denied editing Windows hosts file. Run Birdcage as Administrator."
            ) from exc
        except OSError as exc:
            raise HostsBlockerError(f"Failed to update hosts file: {exc}") from exc

        self.flush_dns()

    @staticmethod
    def flush_dns() -> None:
        if sys.platform != "win32":
            return
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            subprocess.run(
                ["ipconfig", "/flushdns"],
                capture_output=True,
                timeout=5,
                creationflags=creationflags,
            )
        except Exception:
            pass

    @staticmethod
    def is_autostart_installed() -> bool:
        if sys.platform != "win32":
            return False
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            res = subprocess.run(
                ["schtasks", "/Query", "/TN", TASK_NAME],
                capture_output=True,
                timeout=5,
                creationflags=creationflags,
            )
            return res.returncode == 0
        except Exception:
            return False

    @staticmethod
    def install_autostart() -> None:
        if sys.platform != "win32":
            raise HostsBlockerError("Auto-start scheduled task is only supported on Windows.")
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        exe = str(pythonw if pythonw.exists() else Path(sys.executable))
        project_root = Path(__file__).resolve().parents[2]
        cmd = f'"{exe}" -m birdcage'
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        xml_cmd = [
            "schtasks", "/Create", "/F",
            "/TN", TASK_NAME,
            "/SC", "ONLOGON",
            "/RL", "HIGHEST",
            "/TR", f'cmd /c cd /d "{project_root}" && {cmd}',
        ]
        res = subprocess.run(xml_cmd, capture_output=True, text=True, timeout=10, creationflags=creationflags)
        if res.returncode != 0:
            raise HostsBlockerError(res.stderr.strip() or res.stdout.strip() or "Failed to create scheduled task.")

    @staticmethod
    def remove_autostart() -> None:
        if sys.platform != "win32":
            return
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        res = subprocess.run(
            ["schtasks", "/Delete", "/F", "/TN", TASK_NAME],
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=creationflags,
        )
        if res.returncode != 0 and "cannot find" not in (res.stderr + res.stdout).lower():
            raise HostsBlockerError(res.stderr.strip() or "Failed to remove scheduled task.")
