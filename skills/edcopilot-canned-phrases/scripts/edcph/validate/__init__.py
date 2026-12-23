"""Validator for the canned-phrases skill's custom file.

The package holds the pure checking logic (:mod:`edcph.validate.checks`);
the CLI layer (:func:`edcph.cli.cmd_validate`) reads the custom file's
bytes, detects a BOM, decodes UTF-8, parses the text into blocks, and
hands them to the checker.
"""
