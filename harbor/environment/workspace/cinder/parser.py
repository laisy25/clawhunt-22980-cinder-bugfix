"""Recursive-descent parser for the Cinder language."""

from __future__ import annotations

from .errors import CompileError
from . import nodes
from .lexer import Token, tokenize

_DECLARATIONS = (nodes.Let, nodes.FnDecl)


class Parser:
    """Parse a token stream into a :class:`nodes.Program`."""

    def __init__(self, tokens: list[Token]) -> None:
        self.tokens = tokens
        self.pos = 0

    # -- token helpers -----------------------------------------------------

    def _peek(self) -> Token:
        return self.tokens[self.pos]

    def _previous(self) -> Token:
        return self.tokens[self.pos - 1]

    def _check(self, kind: str) -> bool:
        return self._peek().kind == kind

    def _advance(self) -> Token:
        if not self._check("EOF"):
            self.pos += 1
        return self._previous()

    def _match(self, *kinds: str) -> bool:
        if self._peek().kind in kinds:
            self.pos += 1
            return True
        return False

    def _consume(self, kind: str, message: str) -> Token:
        if self._check(kind):
            return self._advance()
        token = self._peek()
        raise CompileError(f"{message} (found {_describe(token)})", token.line)

    # -- entry point -------------------------------------------------------

    def parse_program(self) -> nodes.Program:
        """Parse the whole token stream."""
        statements: list[nodes.Stmt] = []
        while not self._check("EOF"):
            statements.append(self._statement())
        return nodes.Program(statements)

    # -- statements --------------------------------------------------------

    def _statement(self) -> nodes.Stmt:
        if self._match("LET"):
            return self._let_statement()
        if self._match("FN"):
            return self._fn_declaration()
        if self._match("RETURN"):
            return self._return_statement()
        if self._match("IF"):
            return self._if_statement()
        if self._match("WHILE"):
            return self._while_statement()
        if self._match("BREAK"):
            line = self._previous().line
            self._consume("SEMI", "expected ';' after 'break'")
            return nodes.Break(line)
        if self._match("CONTINUE"):
            line = self._previous().line
            self._consume("SEMI", "expected ';' after 'continue'")
            return nodes.Continue(line)
        if self._match("THROW"):
            return self._throw_statement()
        if self._match("TRY"):
            return self._try_statement()
        if self._check("LBRACE"):
            return self._block()
        return self._expression_statement()

    def _let_statement(self) -> nodes.Let:
        line = self._previous().line
        name = self._consume("IDENT", "expected variable name after 'let'").text
        if self._match("SEMI"):
            return nodes.Let(name, nodes.Literal(None, line), line)
        self._consume("EQ", "expected '=' or ';' after variable name")
        expr = self._expression()
        self._consume("SEMI", "expected ';' after 'let' declaration")
        return nodes.Let(name, expr, line)

    def _fn_declaration(self) -> nodes.FnDecl:
        line = self._previous().line
        name = self._consume("IDENT", "expected function name after 'fn'").text
        params, body = self._function_parts()
        return nodes.FnDecl(name, params, body, line)

    def _return_statement(self) -> nodes.Return:
        line = self._previous().line
        if self._check("SEMI"):
            self._advance()
            return nodes.Return(None, line)
        value = self._expression()
        self._consume("SEMI", "expected ';' after return value")
        return nodes.Return(value, line)

    def _if_statement(self) -> nodes.If:
        line = self._previous().line
        self._consume("LPAREN", "expected '(' after 'if'")
        cond = self._expression()
        self._consume("RPAREN", "expected ')' after condition")
        then_branch = self._body("if")
        else_branch = None
        if self._match("ELSE"):
            else_branch = self._body("else")
        return nodes.If(cond, then_branch, else_branch, line)

    def _while_statement(self) -> nodes.While:
        line = self._previous().line
        self._consume("LPAREN", "expected '(' after 'while'")
        cond = self._expression()
        self._consume("RPAREN", "expected ')' after condition")
        body = self._body("while")
        return nodes.While(cond, body, line)

    def _throw_statement(self) -> nodes.Throw:
        line = self._previous().line
        value = self._expression()
        self._consume("SEMI", "expected ';' after thrown value")
        return nodes.Throw(value, line)

    def _try_statement(self) -> nodes.Try:
        line = self._previous().line
        body = self._block()
        self._consume("CATCH", "expected 'catch' after try block")
        self._consume("LPAREN", "expected '(' after 'catch'")
        name = self._consume("IDENT", "expected catch variable name").text
        self._consume("RPAREN", "expected ')' after catch variable name")
        catch_body = self._block()
        return nodes.Try(body, name, catch_body, line)

    def _block(self) -> nodes.Block:
        line = self._consume("LBRACE", "expected '{'").line
        statements: list[nodes.Stmt] = []
        while not self._check("RBRACE"):
            if self._check("EOF"):
                raise CompileError("expected '}' to close block", self._peek().line)
            statements.append(self._statement())
        self._consume("RBRACE", "expected '}'")
        return nodes.Block(statements, line)

    def _body(self, keyword: str) -> nodes.Stmt:
        statement = self._statement()
        if isinstance(statement, _DECLARATIONS):
            raise CompileError(
                f"declaration is not allowed as a bare '{keyword}' body; wrap it in a block",
                statement.line,
            )
        return statement

    def _expression_statement(self) -> nodes.Stmt:
        line = self._peek().line
        expr = self._expression()
        if self._match("EQ"):
            if not isinstance(expr, nodes.Variable):
                raise CompileError("invalid assignment target", line)
            value = self._expression()
            self._consume("SEMI", "expected ';' after assignment")
            return nodes.Assign(expr.name, value, line)
        self._consume("SEMI", "expected ';' after expression")
        return nodes.ExprStmt(expr, line)

    # -- expressions -------------------------------------------------------

    def _expression(self) -> nodes.Expr:
        return self._or()

    def _or(self) -> nodes.Expr:
        expr = self._and()
        while self._match("OROR"):
            operator = self._previous()
            right = self._and()
            expr = nodes.Logical("||", expr, right, operator.line)
        return expr

    def _and(self) -> nodes.Expr:
        expr = self._equality()
        while self._match("ANDAND"):
            operator = self._previous()
            right = self._equality()
            expr = nodes.Logical("&&", expr, right, operator.line)
        return expr

    def _equality(self) -> nodes.Expr:
        expr = self._comparison()
        while self._match("EQEQ", "BANGEQ"):
            operator = self._previous()
            right = self._comparison()
            op = "==" if operator.kind == "EQEQ" else "!="
            expr = nodes.Binary(op, expr, right, operator.line)
        return expr

    def _comparison(self) -> nodes.Expr:
        expr = self._term()
        while self._match("LT", "LE", "GT", "GE"):
            operator = self._previous()
            right = self._term()
            expr = nodes.Binary(operator.text, expr, right, operator.line)
        return expr

    def _term(self) -> nodes.Expr:
        expr = self._factor()
        while self._match("PLUS", "MINUS"):
            operator = self._previous()
            right = self._factor()
            expr = nodes.Binary(operator.text, expr, right, operator.line)
        return expr

    def _factor(self) -> nodes.Expr:
        expr = self._unary()
        while self._match("STAR", "SLASH", "PERCENT"):
            operator = self._previous()
            right = self._unary()
            expr = nodes.Binary(operator.text, expr, right, operator.line)
        return expr

    def _unary(self) -> nodes.Expr:
        if self._match("BANG", "MINUS"):
            operator = self._previous()
            operand = self._unary()
            return nodes.Unary(operator.text, operand, operator.line)
        return self._call()

    def _call(self) -> nodes.Expr:
        expr = self._primary()
        while self._match("LPAREN"):
            line = self._previous().line
            args: list[nodes.Expr] = []
            if not self._check("RPAREN"):
                args.append(self._expression())
                while self._match("COMMA"):
                    args.append(self._expression())
            self._consume("RPAREN", "expected ')' after arguments")
            expr = nodes.Call(expr, args, line)
        return expr

    def _primary(self) -> nodes.Expr:
        if self._match("NUMBER", "STRING"):
            token = self._previous()
            return nodes.Literal(token.value, token.line)
        if self._match("TRUE"):
            return nodes.Literal(True, self._previous().line)
        if self._match("FALSE"):
            return nodes.Literal(False, self._previous().line)
        if self._match("NIL"):
            return nodes.Literal(None, self._previous().line)
        if self._match("IDENT"):
            token = self._previous()
            return nodes.Variable(token.text, token.line)
        if self._match("LPAREN"):
            expr = self._expression()
            self._consume("RPAREN", "expected ')' after expression")
            return expr
        if self._match("LBRACKET"):
            return self._list_literal()
        if self._match("FN"):
            line = self._previous().line
            params, body = self._function_parts()
            return nodes.FnExpr(params, body, line)
        token = self._peek()
        raise CompileError(f"expected expression (found {_describe(token)})", token.line)

    def _list_literal(self) -> nodes.ListLiteral:
        line = self._previous().line
        items: list[nodes.Expr] = []
        if not self._check("RBRACKET"):
            items.append(self._expression())
            while self._match("COMMA"):
                items.append(self._expression())
        self._consume("RBRACKET", "expected ']' after list literal")
        return nodes.ListLiteral(items, line)

    def _function_parts(self) -> tuple[list[str], list[nodes.Stmt]]:
        self._consume("LPAREN", "expected '(' after function name")
        params: list[str] = []
        if not self._check("RPAREN"):
            params.append(self._consume("IDENT", "expected parameter name").text)
            while self._match("COMMA"):
                params.append(self._consume("IDENT", "expected parameter name").text)
        self._consume("RPAREN", "expected ')' after parameters")
        if len(set(params)) != len(params):
            raise CompileError("duplicate parameter name", self._previous().line)
        block = self._block()
        return params, block.statements


def _describe(token: Token) -> str:
    if token.kind == "EOF":
        return "end of file"
    if token.kind == "STRING":
        return "string literal"
    return repr(token.text)


def parse(source: str) -> nodes.Program:
    """Tokenize and parse Cinder source text."""
    return Parser(tokenize(source)).parse_program()
