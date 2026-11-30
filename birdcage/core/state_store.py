from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path
import threading
from typing import Callable, Dict, List, Optional
import uuid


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
    unblock_attempts_started: int = 0
    unblock_attempts_abandoned: int = 0
    unblocks_completed: int = 0
    total_blocked_seconds: float = 0.0

    def to_dict(self) -> dict:
        return {
            "peeksBlocked": self.peeks_blocked,
            "unblockAttemptsStarted": self.unblock_attempts_started,
            "unblockAttemptsAbandoned": self.unblock_attempts_abandoned,
            "unblocksCompleted": self.unblocks_completed,
            "totalBlockedSeconds": self.total_blocked_seconds,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "DailyStats":
        return cls(
            peeks_blocked=int(d.get("peeksBlocked", 0)),
            unblock_attempts_started=int(d.get("unblockAttemptsStarted", 0)),
            unblock_attempts_abandoned=int(d.get("unblockAttemptsAbandoned", 0)),
            unblocks_completed=int(d.get("unblocksCompleted", 0)),
            total_blocked_seconds=float(d.get("totalBlockedSeconds", 0.0)),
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
            return DailyStats(**s.__dict__)

    def snapshot(self, is_blocked: bool) -> StateSnapshot:
        with self._lock:
            goals_copy = [DailyGoal(**g.__dict__) for g in self.goals]
            stats_copy = DailyStats(**self._today_stats_unlocked().__dict__)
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
            self._save_unlocked()
        self._notify()

    def record_unblock_completed(
        self,
        relock_after: Optional[float] = None,
        now: Optional[datetime] = None,
    ) -> None:
        now_dt = now or datetime.now(timezone.utc)
        with self._lock:
            stats = self._today_stats_unlocked()
            if self.blocked_since is not None:
                elapsed = max(0.0, (now_dt - self.blocked_since).total_seconds())
                stats.total_blocked_seconds += elapsed
            self.blocked_since = None
            stats.unblocks_completed += 1
            if relock_after and relock_after > 0:
                self.relock_at = now_dt + timedelta(seconds=relock_after)
            else:
                self.relock_at = None
            self._save_unlocked()
        self._notify()

    def record_peek_blocked(self, count: int = 1) -> None:
        if count <= 0:
            return
        with self._lock:
            self._today_stats_unlocked().peeks_blocked += count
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
            }
            tmp = self.file_path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            tmp.replace(self.file_path)
        except Exception:
            pass
