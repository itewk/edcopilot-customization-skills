"""Shared internals for the canned-phrases skill's CLI.

The resolvers in :mod:`edcph.common.config` are pure: they map an environment
mapping to paths and never probe the filesystem. Existence checks belong to
their callers (``edcph doctor``).
"""
