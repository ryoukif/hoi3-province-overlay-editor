"""English source strings and late formatting for editor-owned diagnostics."""
from __future__ import annotations

from .german import GERMAN


class Message(str):
    """Keep the CLI's English str API while retaining arguments for the GUI."""

    def __new__(cls, template, *args):
        value = super().__new__(cls, template.format(*args))
        value.template = template
        value.args = args
        return value

    def __getnewargs__(self):
        return self.template, *self.args


def diagnostic(exc):
    if len(exc.args) == 1 and isinstance(exc.args[0], str):
        text = exc.args[0]
        if not isinstance(text, Message) and text in GERMAN:
            return Message(text)
        return text
    return str(exc)


class UiText:
    def __init__(self, language="english"):
        self.language = language

    def __call__(self, source, *args):
        if isinstance(source, BaseException):
            source = diagnostic(source)
        if isinstance(source, Message):
            args = source.args
            source = source.template
        text = GERMAN.get(source, source) if self.language == "german" else source
        if not args:
            return text
        # Paths, province names, raw keys and user input are never translated.
        return text.format(*(self(arg) if isinstance(arg, Message) else arg for arg in args))

    def field(self, key):
        return self(key.replace("_", " ").capitalize())
