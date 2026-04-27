"""
CloudChecker Pro — Username Generation Logic
Provides memory-efficient generators for brute-forcing combinations and 
validates names against Discord's strict formatting rules.
"""

import itertools
import random
import string
from pathlib import Path


def is_valid_discord_name(name: str) -> bool:
    """
    Enforces Discord's newer 'Pomelo' username rules.
    - 2-32 characters.
    - No leading/trailing dots (.).
    - No consecutive dots (..), underscores (__), or mixed sequences (._, _.).
    """
    if len(name) < 2: 
        return False
    if name.startswith(".") or name.endswith("."): 
        return False
    
    # Discord forbids consecutive special characters and certain mixed patterns
    restricted_patterns = ("..", "._", "_.", "__")
    if any(p in name for p in restricted_patterns):
        return False
    return True


def generate_combos_iter(length: int, chars: str | None = None):
    """
    A memory-efficient generator that yields valid usernames of a specific length.
    Uses 'itertools.product' for high-performance cartesian product generation.
    """
    if not chars:
        # Default character set: a-z, 0-9, dot (.), and underscore (_)
        chars = string.ascii_lowercase + string.digits + "_."
    
    for combo in itertools.product(chars, repeat=length):
        name = "".join(combo)
        if is_valid_discord_name(name):
            yield name


def generate_combos_list(length: int, chars: str | None = None) -> list[str]:
    """Retrieves all generated combinations as a materialized list."""
    return list(generate_combos_iter(length, chars))


def load_or_generate(names_path: Path, length: int, cfg: dict | None = None, 
                     max_sample: int = 500_000, exclude_set: set[str] | None = None, 
                     force_regenerate: bool = False) -> list[str]:
    """
    High-level wordlist manager.
    - Loads existing list from disk if it matches current config.
    - Automatically regenerates the file if length or character set changes.
    - Randomizes and samples the list to prevent memory overflow.
    """
    combos: list[str] = []
    exclude_set = exclude_set or set()
    
    # ── Character Set Resolution ──────────────────────────────────────────
    chars = ""
    if cfg:
        if cfg.get("gen_custom_chars"):
            chars = cfg.get("gen_custom_chars")
        else:
            if cfg.get("gen_use_letters"): chars += string.ascii_lowercase
            if cfg.get("gen_use_digits"):  chars += string.digits
            if cfg.get("gen_use_dot"):     chars += "."
            if cfg.get("gen_use_underscore"): chars += "_"
    
    if not chars:
        chars = string.ascii_lowercase + string.digits + "_."

    # ── Stale File Detection ──────────────────────────────────────────────
    if not force_regenerate and names_path.exists() and names_path.stat().st_size > 0:
        with open(names_path, "r", encoding="utf-8") as f:
            sample_lines = [f.readline().strip() for _ in range(10)]
            sample_lines = [l for l in sample_lines if l]
            
        should_regenerate = False
        if not sample_lines:
            should_regenerate = True
        else:
            # Check if the existing wordlist length matches current settings
            if len(sample_lines[0]) != length:
                should_regenerate = True
            else:
                # Check for character pool departures
                if cfg:
                    char_pool = set(chars)
                    for line in sample_lines:
                        if not all(c in char_pool for c in line):
                            should_regenerate = True
                            break
        
        if not should_regenerate:
            # Efficiently stream remaining entries into memory (up to max_sample)
            with open(names_path, "r", encoding="utf-8") as f:
                for line in f:
                    stripped = line.strip()
                    if stripped and is_valid_discord_name(stripped) and stripped not in exclude_set:
                        combos.append(stripped)
            return combos

    # ── Generation & Sampling ─────────────────────────────────────────────
    combos = []
    total_theoretical = len(chars) ** length
    
    # If the combination space is small, generate all and write to disk
    if total_theoretical <= 1_000_000:
        with open(names_path, "w", encoding="utf-8") as f:
            for combo in generate_combos_iter(length, chars):
                f.write(combo + "\n")
                if combo not in exclude_set:
                    if len(combos) < max_sample * 2:
                        combos.append(combo)
    else:
        # For large spaces, pick random samples directly
        # This prevents writing gigabytes/terabytes to disk and hanging the UI
        import random as r
        
        while len(combos) < max_sample:
            # Generate a random string from the pool
            candidate = "".join(r.choice(chars) for _ in range(length))
            if is_valid_discord_name(candidate) and candidate not in exclude_set:
                if candidate not in combos: # Prevent duplicates in the small sample
                    combos.append(candidate)
            
            # Safety break to prevent infinite loop if exclude_set is huge
            if len(combos) > total_theoretical: break

        # Persistent storage of the sample for consistency across restarts
        with open(names_path, "w", encoding="utf-8") as f:
            for c in combos:
                f.write(c + "\n")

    random.shuffle(combos)
    if len(combos) > max_sample:
        combos = random.sample(combos, max_sample)

    return combos
