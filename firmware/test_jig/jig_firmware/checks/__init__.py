"""The groups of checks, and the two exceptions that stop a run."""


class Abort(Exception):
    """A failure after which the remaining checks make no sense or would be unsafe."""


class OverCurrentError(Exception):
    """The board under test draws too much current."""

    def __init__(self, current_a: float) -> None:
        super().__init__("supply current {:.0f} mA is above the limit".format(current_a * 1000))
        self.current_a = current_a
        """The measured current."""
