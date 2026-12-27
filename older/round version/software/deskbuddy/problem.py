"""The one kind of error that is meant to be read by people and models."""


class ToolProblem(Exception):
    """A plain-language reason something could not be done. It is safe to say out loud."""
