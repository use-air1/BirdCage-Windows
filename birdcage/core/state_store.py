from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path
import threading
from typing import Callable, Dict, Iterable, List, Optional
import uuid

from .url_matcher import ALL_SITES


@dataclass
class DailyGoal:
    id: str
    text: str
    done: bool = False
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    @classmethod
    def create(cls, text: str) -> "DailyGoal":
        return cls(id=str(uuid.uuid4()), text=text.strip(), done=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "text": self.text,
            "done": self.done,
            "createdAt": self.created_at,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "DailyGoal":
        return cls(
            id=d.get("id", str(uuid.uuid4())),
            text=d.get("text", ""),
            done=bool(d.get("done", False)),
            created_at=d.get("createdAt", datetime.now(timezone.utc).isoformat()),
        )


@dataclass
class DailyStats:
    peeks_blocked: int = 0
    peeks_by_site: Dict[str, int] = field(default_factory=dict)
    unblock_attempts_started: int = 0
    unblock_attempts_abandoned: int = 0
    unblocks_completed: int = 0
    total_blocked_seconds: float = 0.0
    shortest_peek_seconds: Optional[float] = None
    goldfish_triggered: bool = False
    last_unblock_at: Optional[str] = None
    last_excuse: Optional[str] = None
    bird_resigned: bool = False

    def to_dict(self) -> dict:
        return {
            "peeksBlocked": self.peeks_blocked,
            "peeksBySite": dict(self.peeks_by_site),
            "unblockAttemptsStarted": self.unblock_attempts_started,
            "unblockAttemptsAbandoned": self.unblock_attempts_abandoned,
            "unblocksCompleted": self.unblocks_completed,
            "totalBlockedSeconds": self.total_blocked_seconds,
            "shortestPeekSeconds": self.shortest_peek_seconds,
            "goldfishTriggered": self.goldfish_triggered,
            "lastUnblockAt": self.last_unblock_at,
            "lastExcuse": self.last_excuse,
            "birdResigned": self.bird_resigned,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "DailyStats":
        raw_pbs = d.get("peeksBySite", {})
        pbs = {str(k): int(v) for k, v in raw_pbs.items()} if isinstance(raw_pbs, dict) else {}
        sps = d.get("shortestPeekSeconds")
        return cls(
            peeks_blocked=int(d.get("peeksBlocked", 0)),
            peeks_by_site=pbs,
            unblock_attempts_started=int(d.get("unblockAttemptsStarted", 0)),
            unblock_attempts_abandoned=int(d.get("unblockAttemptsAbandoned", 0)),
            unblocks_completed=int(d.get("unblocksCompleted", 0)),
            total_blocked_seconds=float(d.get("totalBlockedSeconds", 0.0)),
            shortest_peek_seconds=float(sps) if sps is not None else None,
            goldfish_triggered=bool(d.get("goldfishTriggered", False)),
            last_unblock_at=d.get("lastUnblockAt"),
            last_excuse=d.get("lastExcuse"),
            bird_resigned=bool(d.get("birdResigned", False)),
        )


@dataclass
class StateSnapshot:
    goals: List[DailyGoal]
    stats: DailyStats
    blocked_since: Optional[datetime]
    is_blocked: bool

    def current_focus_seconds(self, now: Optional[datetime] = None) -> float:
        now = now or datetime.now(timezone.utc)
        total = self.stats.total_blocked_seconds
        if self.is_blocked and self.blocked_since is not None:
            total += max(0.0, (now - self.blocked_since).total_seconds())
        return total


def format_short_duration(seconds: float) -> str:
    total = max(0, int(seconds))
    hours = total // 3600
    minutes = (total % 3600) // 60
    secs = total % 60
    if hours > 0:
        return f"{hours}h {minutes}m"
    if minutes > 0:
        return f"{minutes}m {secs}s"
    return f"{secs}s"


def format_countdown(seconds: float) -> str:
    total = max(0, int(math.ceil(seconds)))
    minutes = total // 60
    secs = total % 60
    return f"{minutes}:{secs:02d}"


def default_state_path() -> Path:
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "Birdcage" / "state.json"
    return Path.home() / ".birdcage" / "state.json"


class StateStore:
    def __init__(self, file_path: Optional[Path] = None):
        self.file_path = Path(file_path) if file_path else default_state_path()
        self._lock = threading.RLock()
        self._listeners: List[Callable[[], None]] = []
        self.goals: List[DailyGoal] = []
        self.blocked_since: Optional[datetime] = None
        self.relock_at: Optional[datetime] = None
        self.daily_stats: Dict[str, DailyStats] = {}
        self.enabled_sites: List[str] = list(ALL_SITES)
        self._load()

    def add_listener(self, cb: Callable[[], None]) -> None:
        self._listeners.append(cb)

    def _notify(self) -> None:
        for cb in list(self._listeners):
            try:
                cb()
            except Exception:
                pass

    @staticmethod
    def today_key(now: Optional[datetime] = None) -> str:
        dt = now or datetime.now()
        return dt.strftime("%Y-%m-%d")

    def _today_stats_unlocked(self, now: Optional[datetime] = None) -> DailyStats:
        key = self.today_key(now)
        if key not in self.daily_stats:
            self.daily_stats[key] = DailyStats()
        return self.daily_stats[key]

    def today_stats(self, now: Optional[datetime] = None) -> DailyStats:
        with self._lock:
            s = self._today_stats_unlocked(now)
            return DailyStats(
                peeks_blocked=s.peeks_blocked,
                peeks_by_site=dict(s.peeks_by_site),
                unblock_attempts_started=s.unblock_attempts_started,
                unblock_attempts_abandoned=s.unblock_attempts_abandoned,
                unblocks_completed=s.unblocks_completed,
                total_blocked_seconds=s.total_blocked_seconds,
                shortest_peek_seconds=s.shortest_peek_seconds,
                goldfish_triggered=s.goldfish_triggered,
                last_unblock_at=s.last_unblock_at,
                last_excuse=s.last_excuse,
                bird_resigned=s.bird_resigned,
            )

    def snapshot(self, is_blocked: bool) -> StateSnapshot:
        with self._lock:
            goals_copy = [DailyGoal(**g.__dict__) for g in self.goals]
            stats_copy = self.today_stats()
            return StateSnapshot(
                goals=goals_copy,
                stats=stats_copy,
                blocked_since=self.blocked_since,
                is_blocked=is_blocked,
            )

    def current_session_duration(self, now: Optional[datetime] = None) -> float:
        with self._lock:
            if self.blocked_since is None:
                return 0.0
            now_dt = now or datetime.now(timezone.utc)
            return max(0.0, (now_dt - self.blocked_since).total_seconds())

    def escalation_tier(self, now: Optional[datetime] = None) -> int:
        """0 = first unblock, 1 = 2nd unblock (repeat offender), 2 = 3rd+ unblock (clown mode)."""
        unblocks = self.today_stats(now).unblocks_completed
        if unblocks >= 2:
            return 2
        if unblocks == 1:
            return 1
        return 0

    def is_clown_mode(self, now: Optional[datetime] = None) -> bool:
        return self.today_stats(now).unblocks_completed >= 3

    def minutes_since_last_unblock(self, now: Optional[datetime] = None) -> Optional[int]:
        last = self.today_stats(now).last_unblock_at
        if not last:
            return None
        try:
            dt = datetime.fromisoformat(last)
            now_dt = now or datetime.now(timezone.utc)
            return max(0, int((now_dt - dt).total_seconds() // 60))
        except Exception:
            return None

    def add_goal(self, text: str) -> Optional[DailyGoal]:
        cleaned = text.strip()
        if not cleaned:
            return None
        with self._lock:
            goal = DailyGoal.create(cleaned)
            self.goals.append(goal)
            self._save_unlocked()
        self._notify()
        return goal

    def toggle_goal(self, goal_id: str) -> bool:
        changed = False
        with self._lock:
            for g in self.goals:
                if g.id == goal_id:
                    g.done = not g.done
                    changed = True
                    break
            if changed:
                self._save_unlocked()
        if changed:
            self._notify()
        return changed

    def remove_goal(self, goal_id: str) -> bool:
        with self._lock:
            before = len(self.goals)
            self.goals = [g for g in self.goals if g.id != goal_id]
            changed = len(self.goals) != before
            if changed:
                self._save_unlocked()
        if changed:
            self._notify()
        return changed

    def clear_completed_goals(self) -> None:
        with self._lock:
            self.goals = [g for g in self.goals if not g.done]
            self._save_unlocked()
        self._notify()

    def record_block_started(self, now: Optional[datetime] = None) -> None:
        now_dt = now or datetime.now(timezone.utc)
        with self._lock:
            if self.blocked_since is None:
                self.blocked_since = now_dt
            self.relock_at = None
            # Re-locking hires a fresh (skeptical) bird
            self._today_stats_unlocked().bird_resigned = False
            self._save_unlocked()
        self._notify()

    def record_unblock_completed(
        self,
        relock_after: Optional[float] = None,
        now: Optional[datetime] = None,
        excuse: Optional[str] = None,
    ) -> None:
        now_dt = now or datetime.now(timezone.utc)
        with self._lock:
            stats = self._today_stats_unlocked()
            if self.blocked_since is not None:
                elapsed = max(0.0, (now_dt - self.blocked_since).total_seconds())
                stats.total_blocked_seconds += elapsed
            self.blocked_since = None
            stats.unblocks_completed += 1
            stats.last_unblock_at = now_dt.isoformat()
            stats.bird_resigned = True
            if excuse:
                stats.last_excuse = excuse
            if relock_after and relock_after > 0:
                self.relock_at = now_dt + timedelta(seconds=relock_after)
            else:
                self.relock_at = None
            self._save_unlocked()
        self._notify()

    def record_excuse(self, excuse: str) -> None:
        cleaned = excuse.strip()
        if not cleaned:
            return
        with self._lock:
            self._today_stats_unlocked().last_excuse = cleaned
            self._save_unlocked()
        self._notify()

    def record_shutdown_unblock(self, now: Optional[datetime] = None) -> None:
        """Clears active block state cleanly on Windows shutdown/logoff without counting as a Walk-of-Shame unblock."""
        now_dt = now or datetime.now(timezone.utc)
        with self._lock:
            if self.blocked_since is not None:
                stats = self._today_stats_unlocked()
                elapsed = max(0.0, (now_dt - self.blocked_since).total_seconds())
                stats.total_blocked_seconds += elapsed
            self.blocked_since = None
            self.relock_at = None
            self._save_unlocked()
        self._notify()

    def record_peek_blocked(
        self,
        count: int = 1,
        site: Optional[str] = None,
        now: Optional[datetime] = None,
    ) -> None:
        if count <= 0:
            return
        now_dt = now or datetime.now(timezone.utc)
        with self._lock:
            stats = self._today_stats_unlocked()
            stats.peeks_blocked += count
            if site:
                stats.peeks_by_site[site] = stats.peeks_by_site.get(site, 0) + count
            if self.blocked_since is not None:
                elapsed = max(0.0, (now_dt - self.blocked_since).total_seconds())
                if stats.shortest_peek_seconds is None or elapsed < stats.shortest_peek_seconds:
                    stats.shortest_peek_seconds = elapsed
                if elapsed <= 60.0:
                    stats.goldfish_triggered = True
            self._save_unlocked()
        self._notify()

    def record_unblock_attempt_started(self) -> None:
        with self._lock:
            self._today_stats_unlocked().unblock_attempts_started += 1
            self._save_unlocked()
        self._notify()

    def record_unblock_attempt_abandoned(self) -> None:
        with self._lock:
            self._today_stats_unlocked().unblock_attempts_abandoned += 1
            self._save_unlocked()
        self._notify()

    def get_enabled_sites(self) -> List[str]:
        with self._lock:
            return list(self.enabled_sites)

    def set_enabled_sites(self, sites: Iterable[str]) -> List[str]:
        clean = [s for s in ALL_SITES if s in set(sites)]
        with self._lock:
            self.enabled_sites = clean
            self._save_unlocked()
        self._notify()
        return list(clean)

    def set_site_enabled(self, site: str, enabled: bool) -> List[str]:
        if site not in ALL_SITES:
            return self.get_enabled_sites()
        with self._lock:
            current = set(self.enabled_sites)
            if enabled:
                current.add(site)
            else:
                current.discard(site)
            self.enabled_sites = [s for s in ALL_SITES if s in current]
            self._save_unlocked()
        self._notify()
        return list(self.enabled_sites)

    def _load(self) -> None:
        if not self.file_path.exists():
            return
        try:
            data = json.loads(self.file_path.read_text(encoding="utf-8"))
            self.goals = [DailyGoal.from_dict(g) for g in data.get("goals", [])]
            bs = data.get("blockedSince")
            self.blocked_since = datetime.fromisoformat(bs) if bs else None
            ra = data.get("relockAt")
            self.relock_at = datetime.fromisoformat(ra) if ra else None
            self.daily_stats = {
                k: DailyStats.from_dict(v)
                for k, v in data.get("dailyStats", {}).items()
            }
            if "enabledSites" in data and isinstance(data["enabledSites"], list):
                self.enabled_sites = [s for s in ALL_SITES if s in set(data["enabledSites"])]
            else:
                self.enabled_sites = list(ALL_SITES)
        except Exception:
            pass

    def _save_unlocked(self) -> None:
        try:
            self.file_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "goals": [g.to_dict() for g in self.goals],
                "blockedSince": self.blocked_since.isoformat() if self.blocked_since else None,
                "relockAt": self.relock_at.isoformat() if self.relock_at else None,
                "dailyStats": {k: v.to_dict() for k, v in self.daily_stats.items()},
                "enabledSites": list(self.enabled_sites),
            }
            tmp = self.file_path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            tmp.replace(self.file_path)
        except Exception:
            pass
