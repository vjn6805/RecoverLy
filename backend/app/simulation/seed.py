import random
import hashlib
from typing import Any, Dict, Optional
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class RandomState:
    seed: int
    case_id: str
    action: str
    context: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)


class SeededRandom:
    def __init__(self, seed: int = 42):
        self.global_seed = seed
        self._cache: Dict[str, random.Random] = {}

    def get_rng(self, case_id: str, action: str, context: Dict[str, Any] = None) -> random.Random:
        context = context or {}
        context_str = "".join(f"{k}:{v}" for k, v in sorted(context.items()))
        key = f"{case_id}:{action}:{context_str}"

        if key not in self._cache:
            combined = f"{self.global_seed}:{key}"
            hash_val = int(hashlib.md5(combined.encode()).hexdigest()[:12], 16)
            self._cache[key] = random.Random(hash_val)

        return self._cache[key]

    def clear_cache(self):
        self._cache.clear()


_global_seeded_random = None


def get_global_seeded_random() -> SeededRandom:
    global _global_seeded_random
    if _global_seeded_random is None:
        _global_seeded_random = SeededRandom()
    return _global_seeded_random


def set_global_seed(seed: int):
    global _global_seeded_random
    _global_seeded_random = SeededRandom(seed)


def get_deterministic_random(case_id: str, action: str, seed: str = "default") -> random.Random:
    combined = f"{case_id}:{action}:{seed}"
    hash_val = int(hashlib.md5(combined.encode()).hexdigest()[:8], 16)
    return random.Random(hash_val)


def deterministic_choice(items: list, case_id: str, action: str, seed: str = "default") -> Any:
    rng = get_deterministic_random(case_id, action, seed)
    return rng.choice(items)


def deterministic_uniform(low: float, high: float, case_id: str, action: str, seed: str = "default") -> float:
    rng = get_deterministic_random(case_id, action, seed)
    return rng.uniform(low, high)


def deterministic_random(case_id: str, action: str, seed: str = "default") -> float:
    rng = get_deterministic_random(case_id, action, seed)
    return rng.random()


def deterministic_shuffle(items: list, case_id: str, action: str, seed: str = "default") -> list:
    rng = get_deterministic_random(case_id, action, seed)
    shuffled = items.copy()
    rng.shuffle(shuffled)
    return shuffled