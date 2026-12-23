"""Journal scanning for the canned-phrases skill.

:mod:`edcph.scan.journal` extracts the spoken NPC text from Elite Dangerous
journal files, classifies each distinct text as fixed or templated, and counts
the ReceiveText channels. :mod:`edcph.scan.coverage` diffs the scanned fixed
phrases against the ``@Associate`` keys in the player's custom file.
"""
