"""Conversion load contracts without a live desktop or native rendering."""

import tempfile
import unittest
from pathlib import Path
from gotedo_unoserver import converter


class ConversionLoadingTests(unittest.TestCase):
    """Exercise the actual converter entry point with a recording desktop."""

    def test_loading_is_hidden_noninteractive_and_readonly(self):
        """The import receives safe options before any filter can create UI."""

        class LoadObserved(Exception):
            """Stop immediately after recording the converter's load call."""

        observed = {}

        class Desktop:
            """Record the real conversion load properties without loading a file."""

            def loadComponentFromURL(self, url, target, flags, properties):
                """Capture the load boundary and stop before export."""
                observed.update(converter.prop2dict(properties))
                raise LoadObserved()

        instance = object.__new__(converter.UnoConverter)
        instance.desktop = Desktop()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.pptx"
            path.write_bytes(b"test")
            with self.assertRaises(LoadObserved):
                instance.convert(inpath=str(path), outpath=str(path) + ".pdf")

        self.assertIs(observed["Hidden"], True)
        self.assertIs(observed["ReadOnly"], True)
        self.assertEqual(observed["MacroExecutionMode"], converter.NEVER_EXECUTE)
        progress = observed["StatusIndicator"]
        progress.start("input", 100)
        progress.setText("loading")
        progress.setValue(50)
        progress.reset()
        progress.end()

    def test_interactive_requests_select_abort(self):
        """Unattended conversion never waits for an operator response."""
        selected = []

        class Continuation:
            """Stand in for the UNO abort continuation only."""

            def queryInterface(self, interface):
                """Declare support for the requested abort interface."""
                return self

            def select(self):
                """Record cancellation of the interactive request."""
                selected.append(True)

        class Request:
            """Provide the dialog's abort option."""

            def getContinuations(self):
                """Return the only safe continuation for unattended conversion."""
                return [Continuation()]

        converter.ConversionInteraction().handle(Request())
        self.assertEqual(selected, [True])


if __name__ == "__main__":
    unittest.main()
