"""The write and push mechanics for the canned-phrases skill.

The package holds the write mechanics (:mod:`edcph.install.writer`): payload
validation, the surgical in-place replacement of managed blocks, the backup of
the previous live file, and the idempotent rendering. Two public entry points:
:func:`edcph.install.writer.write_family` (payload → generated family file)
and :func:`edcph.install.writer.push_family` (generated family file → live
custom file). The CLI layer (:func:`edcph.cli.cmd_write` and
:func:`edcph.cli.cmd_push`) reads the payload and resolves the paths.
"""