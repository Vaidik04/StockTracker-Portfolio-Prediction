"""Structured logging configuration for Indian Stock Tracker Pro."""

from __future__ import annotations

import logging
import os

_CONFIGURED = False


def get_logger(name: str = "stock_tracker") -> logging.Logger:
    """Return a configured logger respecting STOCK_TRACKER_LOG_LEVEL."""
    global _CONFIGURED
    if not _CONFIGURED:
        level_name = os.getenv("STOCK_TRACKER_LOG_LEVEL", "INFO").upper()
        level = getattr(logging, level_name, logging.INFO)
        logging.basicConfig(
            level=level,
            format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        _CONFIGURED = True
    return logging.getLogger(name)
