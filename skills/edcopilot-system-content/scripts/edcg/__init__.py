"""EDCoPilot system-content skill scripts.

``__version__`` is the skill's release version; ``SKILL.md`` metadata and the
CLI's ``version`` subcommand both report it. The two-line attribution pair
written into the custom file carries the same release version in its
Authored-By line (``using edcopilot-system-content@<version>``; see
``edcg.content.custom_file.VERSION``). ``PROVENANCE_RE`` matches the legacy
closed comment format, not the version, and
``_is_provenance_comment_line`` recognises both shapes, so markers from older
builds still parse.
"""

__version__ = "2.0.1"
