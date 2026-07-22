#!/usr/bin/env python3
"""Experimental entrypoint for the preserved multi/light review runtime."""

from __future__ import annotations

import sys
from pathlib import Path

_bundle_root = Path(__file__).resolve().parent
if str(_bundle_root) not in sys.path:
    sys.path.insert(0, str(_bundle_root))

from git_review_prompt import main


if __name__ == "__main__":
    main()
