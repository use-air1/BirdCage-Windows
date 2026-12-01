import random
from typing import List, Optional, Tuple, TypeVar

T = TypeVar("T")

BLOCKED_PAGE_HEADLINES: List[str] = [
    "NOPE. {site_upper} IS IN THE CAGE.",
    "STEP AWAY FROM THE SLOP TROUGH.",
    "YOUR AGENT IS WORKING. WHY AREN'T YOU?",
    "CAUGHT ALT-TABBING IN 4K.",
    "NOT TODAY, DOPAMINE GOBLIN.",
]

BLOCKED_PAGE_SUBTITLES: List[str] = [
    "The agent is taking 14 whole seconds to run tests. Sit with your thoughts like a normal human.",
    "Nothing on {site} has ever helped you finish a single goal on your list below.",
    "Close the tab. Drink some water. Read a line of code. Literally stare at the ceiling.",
    "You literally installed this app to stop yourself from doing the exact thing you just did.",
    "Spoiler alert: everyone on {site} is still posting the exact same slop from yesterday.",
    "Reflexive Alt-Tab detected. Your prefrontal cortex has been notified.",
    "Imagine explaining to your future self that you missed your goals to doomscroll {site}.",
]

STAGE1_ROASTS: List[str] = [
    "Oh, did the agent pause for 12 seconds? Better immediately flood your brain with engagement bait.",
    "You're really clicking 'Unblock' right now? Look at your goals below. Look them in the eye.",
    "Weak. Truly inspiring levels of lack of impulse control.",
    "There is a 99.4% chance that whatever you're about to scroll will make you dumber and slightly angrier.",
    "Ah yes, 'just a quick check' — the three most expensive words in software engineering.",
]

EXCUSES: List[str] = [
    "My agent is running and I cannot sit with my own thoughts for 15 seconds",
    "I have deluded myself into thinking scrolling feeds counts as 'work' or 'research'",
    "Someone might be wrong on the internet and only I can save them",
    "I'm genuinely done with my goals for today (narrator: he was not)",
]

CAPTCHA_TILES: List[str] = [
    "Market\nresearch",
    "Just 2\nminutes",
    "Checking\nDMs",
    "My agent is\nthinking",
    "Networking",
    "Breaking\nnews",
    "Taking a\nbreather",
    "Quick\nreply",
    "Algorithm\ncheck",
]

CAPTCHA_FAIL_ROASTS: List[str] = [
    "No. That is a lie you tell yourself. Grid reset.",
    "Wrong. None of these are valid reasons. Try looking harder at the bottom.",
    "Caught lying to a CAPTCHA. Shuffling your excuses.",
    "Invalid. Your prefrontal cortex knows better. Look closely.",
]

CONFESSIONS: List[str] = [
    "I am abandoning my actual goals because waiting twenty seconds for an agent broke my brain and I need the timeline slot machine.",
    "Nothing on social media has ever helped me ship anything, yet here I am crawling back like a Victorian orphan begging for engagement bait.",
    "I admit that Alt-Tabbing to social media is a nervous tic, not a strategy, and I am choosing brainrot over finishing what I started today.",
    "My agents are working harder than I am right now, and instead of reviewing their work or taking a breath, I am begging a system tray app for dopamine.",
]

DODGE_BUTTON_LABELS: List[str] = [
    "I need the feed",
    "Feed me slop",
    "Yes, I'm weak",
    "One quick scroll",
    "Open the slop trough",
    "Please bro",
    "Just 1 post",
    "I have no shame",
]

DODGE_TAUNTS: List[str] = [
    "Click the tiny button to prove how desperate you are for slop.",
    "Look at you chasing dopamine around a 560px box.",
    "Imagine if you put this much effort into your actual goals.",
    "Your agent probably already finished while you were clicking this.",
    "Another click, another slice of self-respect gone.",
    "Incredible commitment to procrastination.",
]

MATH_WRONG_ROASTS: List[str] = [
    "Wrong. Maybe stay off social media until the remaining neurons reboot.",
    "Nope. Fresh problem. Take a breath and actually use your brain.",
    "Not even close. Do you really think your brain is ready for the feed right now?",
    "Incorrect. Your math is suffering from timeline withdrawal.",
]

TERMS_OF_SURRENDER: str = """TERMS OF SURRENDER & VOLUNTARY BRAINROT WAIVER (v6.0)

PLEASE READ EVERY SECTION SLOWLY. SPEED-SCROLLING IS DISABLED.

SECTION 1. ACKNOWLEDGMENT OF SELF-SABOTAGE
1.1 By scrolling through this document, User ("You") formally acknowledges that You installed Birdcage specifically to prevent the exact behavior You are currently performing.
1.2 User stipulates that the AI agent, build, render, or upload You are "waiting on" takes roughly 18 seconds, which is not a medical emergency requiring immediate algorithmic stimulation.

SECTION 2. WAIVER OF FUTURE COMPLAINTS
2.1 User hereby irrevocably waives all rights to complain later tonight about "having no time," "feeling behind," or "wondering where the day went."
2.2 User agrees that the phrase "I'll just check for two minutes" is legally classified as fraud under this Agreement and has an observed median duration of 41 minutes.

SECTION 3. CLASSIFICATION OF "RESEARCH" AND "WINDING DOWN"
3.1 Section 3.1: Scrolling engagement-bait threads written by people selling $49 Notion templates does not constitute "market research."
3.2 Section 3.2: Watching 19 vertical videos in a row with your jaw slightly open does not constitute "winding down" or "taking a creative break."
3.3 Section 3.3: Winning an argument in the replies against an anonymous cartoon avatar yields 0.00 USD and -14 IQ points.

SECTION 4. HOSTAGE BIRD LIABILITY
4.1 User acknowledges that completing this unblock will cause the Birdcage Hostage Bird to pack its tiny bindle, submit a formal resignation letter, and reset your focus streak to 0.
4.2 Birdcage assumes zero responsibility for the emotional damage inflicted upon a 16-pixel bird.

SECTION 5. REPEAT OFFENDER ESCALATION
5.1 Repeat unblocks within the same calendar day trigger progressively longer timers, double-length confessions, faster dodging targets, and Clown Mode.
5.2 If you have scrolled all the way down here at 28 pixels per tick just to read reply guys, congratulations — your commitment to procrastination is genuinely inspiring.

END OF TERMS OF SURRENDER.
"""

HOLD_TICKER: List[Tuple[float, str]] = [
    (0.0, "Hold the button for unbroken seconds while staring at your unfinished goals."),
    (2.5, "3s in... your agent is probably done by now. You can still let go."),
    (5.5, "6s in... literally go drink a glass of water instead of doing this."),
    (8.5, "9s in... you're really committing to this bit, huh."),
    (11.5, "12s in... walk away now with your dignity intact."),
    (14.0, "Almost there... fine. You earned your slop."),
]

BAILOUT_PRAISE: List[str] = [
    "Good call. Back to shipping.",
    "Dignity preserved. Go crush your goals.",
    "Impulse defeated. The feed can wait.",
    "Rare W for the prefrontal cortex.",
]

PARTING_SHOTS: List[str] = [
    "Socials are unblocked. Enjoy 45 minutes of algorithmic slop. You'll be back.",
    "Cage opened. May the hot takes and reels be worth whatever you were supposed to finish today.",
    "Unblocked. Don't forget to lock the cage again once you remember why you hate those apps.",
]

PASTE_ROASTS: List[str] = [
    "Ctrl+V blocked. Type your shame with your own two hands.",
    "Nice try pasting. No shortcuts on the Walk of Shame.",
    "Paste disabled. Every single keystroke is part of the therapy.",
    "Trying to copy-paste a confession? Pathetic. Keep typing.",
]

def pick(items: List[T]) -> T:
    return random.choice(items)


def pick_confession(double_length: bool = False) -> str:
    if not double_length or len(CONFESSIONS) < 2:
        return random.choice(CONFESSIONS)
    pair = random.sample(CONFESSIONS, 2)
    return f"{pair[0]} {pair[1]}"


def format_blocked_headline(site: Optional[str]) -> str:
    template = pick(BLOCKED_PAGE_HEADLINES)
    if site:
        return template.format(site_upper=site.upper())
    return template.replace("{site_upper} IS IN THE CAGE.", "THE FEED IS IN THE CAGE.")


def format_blocked_subtitle(site: Optional[str]) -> str:
    template = pick(BLOCKED_PAGE_SUBTITLES)
    label = site if site else "social media"
    return template.format(site=label)


def hold_ticker_text(elapsed: float) -> str:
    text = HOLD_TICKER[0][1]
    for threshold, msg in HOLD_TICKER:
        if elapsed >= threshold:
            text = msg
    return text
