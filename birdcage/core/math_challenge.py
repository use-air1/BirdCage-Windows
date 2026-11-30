from dataclasses import dataclass
import random
from typing import Optional


@dataclass(frozen=True)
class MathChallenge:
    prompt: str
    answer: int

    def is_correct(self, raw_input: str) -> bool:
        trimmed = raw_input.strip()
        try:
            return int(trimmed) == self.answer
        except ValueError:
            return False

    @classmethod
    def generate(cls, rng: Optional[random.Random] = None) -> "MathChallenge":
        r = rng or random
        kind = r.randint(0, 2)
        if kind == 0:
            a = r.randint(23, 68)
            b = r.randint(4, 9)
            c = r.randint(14, 49)
            if r.choice([True, False]):
                return cls(prompt=f"{a} × {b} − {c}", answer=a * b - c)
            return cls(prompt=f"{a} × {b} + {c}", answer=a * b + c)
        elif kind == 1:
            a = r.randint(13, 24)
            b = r.randint(12, 19)
            return cls(prompt=f"{a} × {b}", answer=a * b)
        else:
            a = r.randint(145, 389)
            b = r.randint(47, 138)
            c = r.randint(29, 94)
            return cls(prompt=f"{a} − {b} + {c}", answer=a - b + c)
