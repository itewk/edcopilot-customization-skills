"""Persistent state for the canned-phrases skill.

:mod:`edcph.state.rules` owns the rules file: the JSON document that records
the player's phrase-generation settings (target total, themes, filters, ...).
The state directory itself is resolved by :mod:`edcph.common.config`; nothing
here touches the network or shells out.
"""
