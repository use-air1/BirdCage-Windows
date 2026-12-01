import os
from pathlib import Path
import subprocess
import sys
from typing import Dict, Iterable, List, Optional

from .url_matcher import ALL_SITES

START_MARKER = "# >>> BIRDCAGE-START >>>"
END_MARKER = "# <<< BIRDCAGE-END <<<"

SITE_HOSTS: Dict[str, List[str]] = {
    "X": [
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
    ],
    "Instagram": [
        "instagram.com",
        "www.instagram.com",
        "m.instagram.com",
        "i.instagram.com",
        "graph.instagram.com",
    ],
    "Facebook": [
        "facebook.com",
        "www.facebook.com",
        "m.facebook.com",
        "mbasic.facebook.com",
        "web.facebook.com",
        "l.facebook.com",
        "lm.facebook.com",
        "fb.com",
        "www.fb.com",
    ],
    "TikTok": [
        "tiktok.com",
        "www.tiktok.com",
        "m.tiktok.com",
        "vm.tiktok.com",
        "vt.tiktok.com",
    ],
}

BLOCKED_HOSTS: List[str] = [h for site in ALL_SITES for h in SITE_HOSTS[site]]

TASK_NAME = "BirdcageAutoStart"
BOOT_CLEANUP_TASK_NAME = "BirdcageBootCleanup"


class HostsBlockerError(Exception):
    pass


class HostsFileEditor:
    @staticmethod
    def is_blocked(content: str) -> bool:
        return START_MARKER in content and END_MARKER in content

    @staticmethod
    def blocked_sites_in_content(content: str) -> List[str]:
        if not HostsFileEditor.is_blocked(content):
            return []
        in_block = False
        block_lines: List[str] = []
        for line in content.splitlines():
            stripped = line.strip()
            if stripped == START_MARKER:
                in_block = True
                continue
            if in_block:
                if stripped == END_MARKER:
                    break
                block_lines.append(stripped.lower())
        block_text = "\n".join(block_lines)
        found: List[str] = []
        for site in ALL_SITES:
            primary_host = SITE_HOSTS[site][0]
            if f"127.0.0.1 {primary_host}" in block_text:
                found.append(site)
        return found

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
    def hosts_for_sites(sites: Optional[Iterable[str]] = None) -> List[str]:
        selected = list(ALL_SITES) if sites is None else [s for s in ALL_SITES if s in set(sites)]
        hosts: List[str] = []
        for site in selected:
            hosts.extend(SITE_HOSTS[site])
        return hosts

    @staticmethod
    def applying_block(content: str, sites: Optional[Iterable[str]] = None) -> str:
        cleaned = HostsFileEditor.removing_block(content)
        target_hosts = HostsFileEditor.hosts_for_sites(sites)
        if not target_hosts:
            return cleaned
        # Windows DNS resolver handles one hostname per line reliably
        # (long lines with >9 hosts can be truncated by Windows dnscache).
        block_lines = [START_MARKER]
        for host in target_hosts:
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

    def currently_blocked_sites(self) -> List[str]:
        try:
            content = self.hosts_path.read_text(encoding="utf-8", errors="replace")
            return HostsFileEditor.blocked_sites_in_content(content)
        except OSError:
            return []

    def set_blocked(self, blocked: bool, sites: Optional[Iterable[str]] = None) -> None:
        try:
            if self.hosts_path.exists():
                content = self.hosts_path.read_text(encoding="utf-8", errors="replace")
            else:
                content = ""
            updated = (
                HostsFileEditor.applying_block(content, sites=sites)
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


    def clear_hosts_fast(self) -> None:
        """Synchronously removes Birdcage entries from hosts without blocking on external commands."""
        try:
            if not self.hosts_path.exists():
                return
            content = self.hosts_path.read_text(encoding="utf-8", errors="replace")
            if not HostsFileEditor.is_blocked(content):
                return
            updated = HostsFileEditor.removing_block(content)
            updated_crlf = updated.replace("\r\n", "\n").replace("\n", "\r\n")
            with open(self.hosts_path, "w", encoding="utf-8", newline="") as f:
                f.write(updated_crlf)
        except Exception:
            pass

    @staticmethod
    def boot_cleanup_command() -> str:
        """PowerShell one-liner that strips Birdcage entries from Windows hosts on boot."""
        ps_script = (
            "$p=Join-Path $env:SystemRoot 'System32\\drivers\\etc\\hosts';"
            "if(Test-Path $p){"
            "$l=Get-Content $p;"
            "$o=New-Object System.Collections.Generic.List[string];"
            "$s=$false;"
            "foreach($x in $l){"
            "$t=$x.Trim();"
            "if($t -eq '# >>> BIRDCAGE-START >>>'){$s=$true;continue}"
            "if($s){if($t -eq '# <<< BIRDCAGE-END <<<'){$s=$false};continue}"
            "$o.Add($x)}"
            "while($o.Count -gt 0 -and $o[$o.Count-1] -eq ''){$o.RemoveAt($o.Count-1)}"
            "Set-Content -Path $p -Value $o -Encoding UTF8};"
            "ipconfig /flushdns | Out-Null"
        )
        return f'powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -Command "{ps_script}"'

    @staticmethod
    def ensure_boot_cleanup_task() -> bool:
        """Installs a SYSTEM ONSTART scheduled task so Windows ALWAYS boots with platforms unblocked."""
        if sys.platform != "win32":
            return False
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            res = subprocess.run(
                [
                    "schtasks", "/Create", "/F",
                    "/TN", BOOT_CLEANUP_TASK_NAME,
                    "/SC", "ONSTART",
                    "/RU", "SYSTEM",
                    "/RL", "HIGHEST",
                    "/TR", HostsBlocker.boot_cleanup_command(),
                ],
                capture_output=True,
                text=True,
                timeout=10,
                creationflags=creationflags,
            )
            return res.returncode == 0
        except Exception:
            return False

    @staticmethod
    def remove_boot_cleanup_task() -> None:
        if sys.platform != "win32":
            return
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            subprocess.run(
                ["schtasks", "/Delete", "/F", "/TN", BOOT_CLEANUP_TASK_NAME],
                capture_output=True,
                text=True,
                timeout=10,
                creationflags=creationflags,
            )
        except Exception:
            pass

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
    def autostart_command() -> str:
        if getattr(sys, "frozen", False):
            return f'"{Path(sys.executable).resolve()}"'
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        exe = str(pythonw if pythonw.exists() else Path(sys.executable))
        project_root = Path(__file__).resolve().parents[2]
        return f'cmd /c cd /d "{project_root}" && "{exe}" -m birdcage'

    @staticmethod
    def install_autostart() -> None:
        if sys.platform != "win32":
            raise HostsBlockerError("Auto-start scheduled task is only supported on Windows.")
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        xml_cmd = [
            "schtasks", "/Create", "/F",
            "/TN", TASK_NAME,
            "/SC", "ONLOGON",
            "/RL", "HIGHEST",
            "/TR", HostsBlocker.autostart_command(),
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
