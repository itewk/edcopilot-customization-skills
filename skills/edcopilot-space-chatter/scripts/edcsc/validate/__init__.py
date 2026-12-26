"""Validation for the space-chatter skill's generated content.

The package holds the pure parser, token inventory and validation logic
(:mod:`edcsc.validate.checks`); the CLI layer reads the target file's text
and hands it to the checks. Nothing here touches the network or shells out.
"""
