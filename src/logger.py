"""Modular logging configuration for the Disk Space Analyzer utility.

Provides a clean, reusable logger so every filesystem scan, percentage
calculation, and confirmed deletion leaves an auditable trail.
"""

import logging
import sys


def get_logger(name: str = "disk_analyzer", level: int = logging.INFO) -> logging.Logger:
    """Create and configure a standard PEP8-compliant module logger."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    logger.setLevel(level)
    return logger
