"""Persistent state for the space-chatter skill.

:mod:`edcsc.state.rules` owns the rules file: the JSON document that records
the player's station-chatter plan (total conversations, turn bounds, themes,
tone, banned words, lore sources, canon-as-reality and language). The state
directory itself is resolved by :mod:`edcsc.common.config`; nothing here
touches the network or shells out.
"""
