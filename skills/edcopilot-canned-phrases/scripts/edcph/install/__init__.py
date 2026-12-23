"""Installer for the canned-phrases skill's custom file.

The package holds the write mechanics (:mod:`edcph.install.writer`): payload
validation, the surgical in-place replacement of managed blocks, the backup of
the previous file, and the idempotent rendering. The CLI layer
(:func:`edcph.cli.cmd_install`) reads the payload and resolves the paths.
"""
