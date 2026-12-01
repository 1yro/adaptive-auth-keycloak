"""Famille de navigateur et de système déduites de l'en-tête User-Agent (grossier, falsifiable).

Seules ces deux familles sont conservées, jamais l'en-tête brut.
"""

import re

MAX_LENGTH = 512

_BROWSERS = (
    ("Edge", re.compile(r"\bEdg(e|A|iOS)?/")),
    ("Opera", re.compile(r"\bOPR/")),
    ("Firefox", re.compile(r"\b(Firefox|FxiOS)/")),
    ("Chrome", re.compile(r"\b(Chrome|CriOS)/")),
    ("Safari", re.compile(r"\bSafari/")),
)
_SYSTEMS = (
    ("Android", re.compile(r"Android")),
    ("iOS", re.compile(r"iPhone|iPad|iPod")),
    ("ChromeOS", re.compile(r"CrOS")),
    ("Windows", re.compile(r"Windows NT")),
    ("macOS", re.compile(r"Mac OS X|Macintosh")),
    ("Linux", re.compile(r"Linux|X11")),
)


def parse(user_agent):
    """(navigateur, système) ; « Other » si rien n'est reconnu ou si l'en-tête est absent."""
    if not isinstance(user_agent, str):
        return "Other", "Other"
    text = user_agent[:MAX_LENGTH]
    browser = next((name for name, pattern in _BROWSERS if pattern.search(text)), "Other")
    system = next((name for name, pattern in _SYSTEMS if pattern.search(text)), "Other")
    return browser, system
