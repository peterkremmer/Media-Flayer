"""Provide a simple configure_logging(verbose) helper for the app."""
import logging


def configure_logging(verbose: bool = False):
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(level=level, format='%(asctime)s %(levelname)s %(name)s: %(message)s')
    # Also set root logger level
    logging.getLogger().setLevel(level)
