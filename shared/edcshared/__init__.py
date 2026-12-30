"""Shared stdlib-only helpers for the EDCoPilot speech-extension skills.

The canonical source is ``shared/edcshared/``; each participating skill gets a
byte-identical stamped copy of every module in its own
``scripts/edcshared/`` folder via ``tools/stamp_shared.py``. Keep these
modules free of asset paths and parent-counting: they are imported from a
different depth in each skill.
"""
