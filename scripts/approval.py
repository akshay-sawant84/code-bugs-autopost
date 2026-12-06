#!/usr/bin/env python3
"""Prints 'auto' or 'review' for a post group (weekly_posts | trend_posts), for the workflows."""
import sys

from common import load_config

group = sys.argv[1]
print((load_config().get("approval") or {}).get(group, "review"))
