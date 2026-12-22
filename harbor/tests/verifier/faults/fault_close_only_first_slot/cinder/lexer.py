"""Tokenizer for the Cinder language."""

from __future__ import annotations

from dataclasses import dataclass

from .errors import CompileError

KEYWORDS: dict[str, str] = {
    "let": "LET",
    "fn": "FN",
    "return": "RETURN",
    "if": "IF",
    "else": "ELSE",
    "while": "WHILE",
    "break": "BREAK",
    "continue": "CONTINUE",
    "throw": "THROW",
    "try": "TRY",
    "catch": "CATCH",
    "true": "TRUE",
    "false": "FALSE",
    "nil": "NIL",
}

SINGLE_CHAR_TOKENS: dict[str, str] = {
    "(": "LPAREN",
    ")": "RPAREN",
    "{": "LBRACE",
    "}": "RBRACE",
    "[": "LBRACKET",
    "]": "RBRACKET",
    ";": "SEMI",
    ",": "COMMA",
    "=": "EQ",
    "!": "BANG",
    "<": "LT",
    ">": "GT",
    "+": "PLUS",
    "-": "MINUS",
    "*": "STAR",
    "/": "SLASH",
    "%": "PERCENT",
}

TWO_CHAR_TOKENS: dict[str, str] = {
    "==": "EQEQ",
    "!=": "BANGEQ",
    "<=": "LE",
    ">=": "GE",
    "&&": "ANDAND",
    "||": "OROR",
}

ESCAPES: dict[str, str] = {
    "n": "\n",
    "t": "\t",
    "r": "\r",
    "\\": "\\",
    '"': '"',
    "'": "'",
}


@dataclass(frozen=True)
class Token:
    """A single lexical token."""

    kind: str
    text: str
    line: int
    value: object = None


class Lexer:
    """Turn Cinder source text into a flat token list ending with ``EOF``."""

    def __init__(self, source: str) -> None:
        self.source = source
        self.pos = 0
        self.line = 1
        self.tokens: list[Token] = []

    def tokenize(self) -> list[Token]:
        """Scan the whole source and return the token list."""
        while not self._at_end():
            self._scan_token()
        self.tokens.append(Token("EOF", "", self.line))
        return self.tokens

    def _at_end(self) -> bool:
        return self.pos >= len(self.source)

    def _peek(self, offset: int = 0) -> str:
        index = self.pos + offset
        if index >= len(self.source):
            return ""
        return self.source[index]

    def _advance(self) -> str:
        char = self.source[self.pos]
        self.pos += 1
        return char

    def _match(self, expected: str) -> bool:
        if self._peek() == expected:
            self.pos += 1
            return True
        return False

    def _scan_token(self) -> None:
        char = self._advance()
        if char in " \t\r":
            return
        if char == "\n":
            self.line += 1
            return
        if char == "/" and self._peek() == "/":
            while not self._at_end() and self._peek() != "\n":
                self.pos += 1
            return
        if char.isdigit():
            self._number(char)
            return
        if char.isalpha() or char == "_":
            self._identifier(char)
            return
        if char in ('"', "'"):
            self._string(char)
            return
        two = char + self._peek(0)
        if two in TWO_CHAR_TOKENS:
            self.pos += 1
            self.tokens.append(Token(TWO_CHAR_TOKENS[two], two, self.line))
            return
        if char in SINGLE_CHAR_TOKENS:
            self.tokens.append(Token(SINGLE_CHAR_TOKENS[char], char, self.line))
            return
        raise CompileError(f"unexpected character {char!r}", self.line)

    def _number(self, first: str) -> None:
        text = first
        while self._peek().isdigit():
            text += self._advance()
        if self._peek() == "." and self._peek(1).isdigit():
            text += self._advance()
            while self._peek().isdigit():
                text += self._advance()
        self.tokens.append(Token("NUMBER", text, self.line, float(text)))

    def _identifier(self, first: str) -> None:
        text = first
        while self._peek().isalnum() or self._peek() == "_":
            text += self._advance()
        kind = KEYWORDS.get(text, "IDENT")
        self.tokens.append(Token(kind, text, self.line))

    def _string(self, quote: str) -> None:
        start_line = self.line
        chars: list[str] = []
        while not self._at_end():
            char = self._advance()
            if char == quote:
                self.tokens.append(Token("STRING", "".join(chars), start_line, "".join(chars)))
                return
            if char == "\n":
                break
            if char == "\\":
                if self._at_end():
                    break
                escape = self._advance()
                if escape not in ESCAPES:
                    raise CompileError(f"invalid escape sequence '\\{escape}'", self.line)
                chars.append(ESCAPES[escape])
            else:
                chars.append(char)
        raise CompileError("unterminated string", start_line)


def tokenize(source: str) -> list[Token]:
    """Convenience wrapper around :class:`Lexer`."""
    return Lexer(source).tokenize()
