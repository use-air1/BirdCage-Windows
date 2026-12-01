from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional

from .state_store import StateSnapshot, format_short_duration
from .url_matcher import ALL_SITES


@dataclass(frozen=True)
class ShameReceiptData:
    date_str: str
    focus_time: str
    peeks_total: int
    peeks_by_site: Dict[str, int]
    urges_defeated: int
    unblocks_completed: int
    goldfish_record: Optional[str]
    last_excuse: str
    goals_done: int
    goals_total: int
    dignity_score: int
    dignity_rank: str


def compute_dignity_score(snapshot: StateSnapshot) -> int:
    stats = snapshot.stats
    score = 100
    score -= stats.peeks_blocked * 3
    score -= stats.unblocks_completed * 25
    if stats.goldfish_triggered:
        score -= 15
    score += stats.unblock_attempts_abandoned * 6
    focus_mins = snapshot.current_focus_seconds() / 60.0
    score += min(15, int(focus_mins // 20) * 3)
    return max(0, min(100, score))


def dignity_rank_for_score(score: int) -> str:
    if score >= 90:
        return "MONK MODE"
    if score >= 75:
        return "PREFRONTAL CORTEX ONLINE"
    if score >= 55:
        return "MILDLY COMPROMISED"
    if score >= 35:
        return "CHRONIC ALT-TABBER"
    if score >= 15:
        return "CERTIFIED DOPAMINE GOBLIN"
    return "FULL CLOWN MODE"


def build_receipt_data(snapshot: StateSnapshot, now: Optional[datetime] = None) -> ShameReceiptData:
    dt = now or datetime.now()
    stats = snapshot.stats
    score = compute_dignity_score(snapshot)
    rank = dignity_rank_for_score(score)

    peeks_by_site = {s: stats.peeks_by_site.get(s, 0) for s in ALL_SITES}
    goldfish_str = (
        f"{int(round(stats.shortest_peek_seconds))}s"
        if stats.shortest_peek_seconds is not None
        else None
    )
    excuse = stats.last_excuse or "None recorded (somehow kept it together)"
    goals_done = sum(1 for g in snapshot.goals if g.done)

    return ShameReceiptData(
        date_str=dt.strftime("%Y-%m-%d %H:%M"),
        focus_time=format_short_duration(snapshot.current_focus_seconds()),
        peeks_total=stats.peeks_blocked,
        peeks_by_site=peeks_by_site,
        urges_defeated=stats.unblock_attempts_abandoned,
        unblocks_completed=stats.unblocks_completed,
        goldfish_record=goldfish_str,
        last_excuse=excuse,
        goals_done=goals_done,
        goals_total=len(snapshot.goals),
        dignity_score=score,
        dignity_rank=rank,
    )


def format_receipt_text(data: ShameReceiptData) -> str:
    lines: List[str] = [
        "================================",
        "      BIRDCAGE SHAME RECEIPT    ",
        f"        {data.date_str}        ",
        "================================",
        f"FOCUSED TODAY:      {data.focus_time}",
        f"GOALS COMPLETED:    {data.goals_done} / {data.goals_total}",
        f"URGES DEFEATED:     {data.urges_defeated}",
        f"UNBLOCKS COMPLETED: {data.unblocks_completed}",
        f"PEEKS CAUGHT:       {data.peeks_total}",
        "--------------------------------",
    ]
    for site in ALL_SITES:
        lines.append(f"  {site:<14}    {data.peeks_by_site.get(site, 0)}")
    lines.append("--------------------------------")
    if data.goldfish_record is not None:
        lines.append(f"GOLDFISH RECORD:    {data.goldfish_record}")
    lines.append(f"LAST EXCUSE:        {data.last_excuse}")
    lines.append("================================")
    lines.append(f"DIGNITY SCORE:      {data.dignity_score} / 100")
    lines.append(f"VERDICT:            {data.dignity_rank}")
    lines.append("================================")
    return "\n".join(lines)
