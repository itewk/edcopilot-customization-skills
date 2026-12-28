"""The write and content-reading mechanics for the space-chatter skill.

The package holds :mod:`edcsc.write.writer`: payload validation, exact
comment-free and REPLACE-free rendering of the generated family file, the
manifest update (fingerprints and per-block provenance), the pre-write
validation gate, the content reader behind ``edcsc content``, and the shared
``generated/README.md`` refresh. :mod:`edcsc.write.runtime_git` holds the
stdlib ``subprocess`` git helpers used by ``push`` for a git-backed runtime
repository (dirty-tree check, single-file commit, short hash). The CLI layer
reads the payload and resolves the paths.
"""
