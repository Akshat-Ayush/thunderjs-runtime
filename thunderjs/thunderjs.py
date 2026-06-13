#!/usr/bin/env python3
"""ThunderJS: a small educational JavaScript interpreter written in Python."""

from __future__ import annotations

import datetime as _datetime
import math
import random
import re
import sys
from dataclasses import dataclass
from typing import Any, Callable, Iterable, Optional


class JSException(Exception):
    pass


class JSSyntaxError(JSException):
    pass


class JSRuntimeError(JSException):
    pass


class _Undefined:
    def __repr__(self) -> str:
        return "undefined"


UNDEFINED = _Undefined()


@dataclass
class Token:
    kind: str
    value: str
    line: int
    column: int


KEYWORDS = {
    "let", "const", "var", "if", "else", "for", "while", "do", "function",
    "return", "true", "false", "null", "undefined", "break", "continue",
    "switch", "case", "default", "typeof", "new", "in", "of", "this",
}

MULTI_OPS = (
    "===", "!==", "**=", "...", "=>", "==", "!=", "<=", ">=", "&&", "||",
    "++", "--", "+=", "-=", "*=", "/=", "%=", "**", "?.", "??",
)


class Lexer:
    def __init__(self, source: str):
        self.source = source
        self.i = 0
        self.line = 1
        self.column = 1

    def peek(self, offset: int = 0) -> str:
        pos = self.i + offset
        return self.source[pos] if pos < len(self.source) else "\0"

    def advance(self) -> str:
        char = self.peek()
        self.i += 1
        if char == "\n":
            self.line += 1
            self.column = 1
        else:
            self.column += 1
        return char

    def tokenize(self) -> list[Token]:
        tokens: list[Token] = []
        while self.i < len(self.source):
            char = self.peek()
            if char.isspace():
                self.advance()
                continue
            if char == "/" and self.peek(1) == "/":
                while self.peek() not in ("\n", "\0"):
                    self.advance()
                continue
            if char == "/" and self.peek(1) == "*":
                self.advance(); self.advance()
                while not (self.peek() == "*" and self.peek(1) == "/"):
                    if self.peek() == "\0":
                        raise JSSyntaxError("Unterminated block comment")
                    self.advance()
                self.advance(); self.advance()
                continue
            line, column = self.line, self.column
            if char.isalpha() or char in "_$":
                value = self.advance()
                while self.peek().isalnum() or self.peek() in "_$":
                    value += self.advance()
                tokens.append(Token("keyword" if value in KEYWORDS else "identifier", value, line, column))
                continue
            if char.isdigit() or (char == "." and self.peek(1).isdigit()):
                value = self._number()
                tokens.append(Token("number", value, line, column))
                continue
            if char in "'\"`":
                value = self._string(self.advance())
                tokens.append(Token("string", value, line, column))
                continue
            matched = next((op for op in MULTI_OPS if self.source.startswith(op, self.i)), None)
            if matched:
                for _ in matched:
                    self.advance()
                tokens.append(Token("operator", matched, line, column))
                continue
            if char in "+-*/%=<>!&|?:.,;(){}[]":
                self.advance()
                kind = "punct" if char in ".,;(){}[]:" else "operator"
                tokens.append(Token(kind, char, line, column))
                continue
            raise JSSyntaxError(f"Unexpected character {char!r} at {line}:{column}")
        tokens.append(Token("eof", "<eof>", self.line, self.column))
        return tokens

    def _number(self) -> str:
        value = ""
        if self.peek() == "0" and self.peek(1).lower() in ("x", "b", "o"):
            value += self.advance() + self.advance()
            while self.peek().isalnum():
                value += self.advance()
            return value
        while self.peek().isdigit():
            value += self.advance()
        if self.peek() == ".":
            value += self.advance()
            while self.peek().isdigit():
                value += self.advance()
        if self.peek().lower() == "e":
            value += self.advance()
            if self.peek() in "+-":
                value += self.advance()
            while self.peek().isdigit():
                value += self.advance()
        return value

    def _string(self, quote: str) -> str:
        value = ""
        escapes = {"n": "\n", "r": "\r", "t": "\t", "b": "\b", "f": "\f", "v": "\v", "0": "\0"}
        while self.peek() != quote:
            if self.peek() == "\0":
                raise JSSyntaxError("Unterminated string literal")
            char = self.advance()
            if char == "\\":
                escaped = self.advance()
                value += escapes.get(escaped, escaped)
            else:
                value += char
        self.advance()
        return value


@dataclass
class Node:
    kind: str
    data: dict[str, Any]


def node(kind: str, **data: Any) -> Node:
    return Node(kind, data)


class Parser:
    PRECEDENCE = {
        "=": 1, "+=": 1, "-=": 1, "*=": 1, "/=": 1, "%=": 1, "**=": 1,
        "?": 2, "??": 3, "||": 4, "&&": 5,
        "==": 6, "!=": 6, "===": 6, "!==": 6,
        "<": 7, "<=": 7, ">": 7, ">=": 7, "in": 7,
        "+": 8, "-": 8, "*": 9, "/": 9, "%": 9, "**": 10,
    }

    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.i = 0

    def current(self) -> Token:
        return self.tokens[self.i]

    def peek(self, offset: int = 1) -> Token:
        return self.tokens[min(self.i + offset, len(self.tokens) - 1)]

    def match(self, *values: str) -> Optional[Token]:
        if self.current().value in values:
            token = self.current()
            self.i += 1
            return token
        return None

    def expect(self, value: str) -> Token:
        token = self.match(value)
        if token is None:
            here = self.current()
            raise JSSyntaxError(f"Expected {value!r}, got {here.value!r} at {here.line}:{here.column}")
        return token

    def program(self) -> Node:
        body = []
        while self.current().kind != "eof":
            body.append(self.statement())
        return node("program", body=body)

    def statement(self) -> Node:
        token = self.current().value
        if token == ";":
            self.i += 1
            return node("empty")
        if token == "{":
            return self.block()
        if token in ("let", "const", "var"):
            return self.variable_statement(True)
        if token == "function":
            return self.function_declaration()
        if token == "if":
            return self.if_statement()
        if token == "while":
            return self.while_statement()
        if token == "do":
            return self.do_while_statement()
        if token == "for":
            return self.for_statement()
        if token == "switch":
            return self.switch_statement()
        if token == "return":
            self.i += 1
            value = None if self.current().value in (";", "}", "<eof>") else self.expression()
            self.match(";")
            return node("return", value=value)
        if token in ("break", "continue"):
            self.i += 1
            self.match(";")
            return node(token)
        expression = self.expression()
        self.match(";")
        return node("expression_statement", expression=expression)

    def block(self) -> Node:
        self.expect("{")
        body = []
        while self.current().value != "}":
            if self.current().kind == "eof":
                raise JSSyntaxError("Unterminated block")
            body.append(self.statement())
        self.expect("}")
        return node("block", body=body)

    def variable_statement(self, semicolon: bool) -> Node:
        declaration = self.current().value
        self.i += 1
        declarations = []
        while True:
            target = self.binding_pattern()
            value = self.expression() if self.match("=") else None
            declarations.append((target, value))
            if not self.match(","):
                break
        if semicolon:
            self.match(";")
        return node("variable", declaration=declaration, declarations=declarations)

    def binding_pattern(self) -> Node:
        if self.match("["):
            items = []
            while self.current().value != "]":
                if self.match(","):
                    items.append(None)
                    continue
                rest = bool(self.match("..."))
                name = self.expect_identifier()
                items.append(node("binding", name=name, rest=rest))
                if rest:
                    break
                if not self.match(","):
                    break
            self.expect("]")
            return node("array_pattern", items=items)
        return node("binding", name=self.expect_identifier(), rest=False)

    def expect_identifier(self) -> str:
        token = self.current()
        if token.kind not in ("identifier",) and token.value != "this":
            raise JSSyntaxError(f"Expected identifier at {token.line}:{token.column}")
        self.i += 1
        return token.value

    def function_declaration(self) -> Node:
        self.expect("function")
        name = self.expect_identifier()
        params = self.parameters()
        body = self.block()
        return node("function_declaration", name=name, params=params, body=body)

    def parameters(self) -> list[Node]:
        self.expect("(")
        params = []
        while self.current().value != ")":
            rest = bool(self.match("..."))
            name = self.expect_identifier()
            default = self.expression() if self.match("=") else None
            params.append(node("parameter", name=name, rest=rest, default=default))
            if not self.match(","):
                break
        self.expect(")")
        return params

    def if_statement(self) -> Node:
        self.expect("if"); self.expect("(")
        test = self.expression(); self.expect(")")
        consequent = self.statement()
        alternate = self.statement() if self.match("else") else None
        return node("if", test=test, consequent=consequent, alternate=alternate)

    def while_statement(self) -> Node:
        self.expect("while"); self.expect("(")
        test = self.expression(); self.expect(")")
        return node("while", test=test, body=self.statement())

    def do_while_statement(self) -> Node:
        self.expect("do")
        body = self.statement()
        self.expect("while"); self.expect("(")
        test = self.expression(); self.expect(")"); self.match(";")
        return node("do_while", test=test, body=body)

    def for_statement(self) -> Node:
        self.expect("for"); self.expect("(")
        init = None
        if self.current().value != ";":
            init = self.variable_statement(False) if self.current().value in ("let", "const", "var") else self.expression()
        if self.current().value in ("of", "in"):
            operator = self.current().value; self.i += 1
            iterable = self.expression(); self.expect(")")
            return node("for_each", init=init, operator=operator, iterable=iterable, body=self.statement())
        self.expect(";")
        test = None if self.current().value == ";" else self.expression()
        self.expect(";")
        update = None if self.current().value == ")" else self.expression()
        self.expect(")")
        return node("for", init=init, test=test, update=update, body=self.statement())

    def switch_statement(self) -> Node:
        self.expect("switch"); self.expect("(")
        expression = self.expression(); self.expect(")"); self.expect("{")
        cases = []
        while self.current().value != "}":
            test = None
            if self.match("case"):
                test = self.expression(); self.expect(":")
            else:
                self.expect("default"); self.expect(":")
            body = []
            while self.current().value not in ("case", "default", "}"):
                body.append(self.statement())
            cases.append((test, body))
        self.expect("}")
        return node("switch", expression=expression, cases=cases)

    def expression(self, minimum: int = 0) -> Node:
        left = self.prefix()
        while True:
            token = self.current().value
            if token in ("(", "[", ".", "?."):
                left = self.postfix(left)
                continue
            if token in ("++", "--"):
                self.i += 1
                left = node("update", operator=token, target=left, prefix=False)
                continue
            precedence = self.PRECEDENCE.get(token, -1)
            if precedence < minimum:
                break
            self.i += 1
            if token == "?":
                consequent = self.expression()
                self.expect(":")
                alternate = self.expression(precedence)
                left = node("conditional", test=left, consequent=consequent, alternate=alternate)
                continue
            right_min = precedence if token in ("=", "+=", "-=", "*=", "/=", "%=", "**=", "**") else precedence + 1
            right = self.expression(right_min)
            kind = "assignment" if token.endswith("=") and token not in ("==", "===", "!=", "!==", "<=", ">=") else "binary"
            left = node(kind, operator=token, left=left, right=right)
        return left

    def prefix(self) -> Node:
        token = self.current()
        if (token.kind == "operator" and token.value in ("!", "+", "-")) or token.value == "typeof":
            self.i += 1
            return node("unary", operator=token.value, value=self.expression(11))
        if token.kind == "operator" and token.value in ("++", "--"):
            self.i += 1
            return node("update", operator=token.value, target=self.expression(11), prefix=True)
        if token.value == "new":
            self.i += 1
            callee = self.expression(11)
            return node("new", callee=callee)
        if token.value == "function":
            self.i += 1
            name = self.expect_identifier() if self.current().kind == "identifier" else None
            return node("function", name=name, params=self.parameters(), body=self.block())
        if token.kind == "number":
            self.i += 1
            if token.value.lower().startswith("0x"):
                value: Any = int(token.value, 16)
            elif token.value.lower().startswith("0b"):
                value = int(token.value, 2)
            elif token.value.lower().startswith("0o"):
                value = int(token.value, 8)
            else:
                value = float(token.value) if any(c in token.value.lower() for c in ".e") else int(token.value)
            return node("literal", value=value)
        if token.kind == "string":
            self.i += 1
            return node("literal", value=token.value)
        if token.value in ("true", "false", "null", "undefined"):
            self.i += 1
            values = {"true": True, "false": False, "null": None, "undefined": UNDEFINED}
            return node("literal", value=values[token.value])
        if token.value == "[":
            return self.array_literal()
        if token.value == "{":
            return self.object_literal()
        if token.value == "(":
            arrow = self.try_arrow_parameters()
            if arrow is not None:
                return arrow
            self.expect("(")
            value = self.expression()
            self.expect(")")
            return value
        if token.kind == "identifier" or token.value == "this":
            self.i += 1
            if self.current().value == "=>":
                self.i += 1
                body = self.block() if self.current().value == "{" else self.expression()
                return node("arrow", params=[node("parameter", name=token.value, rest=False, default=None)], body=body)
            return node("identifier", name=token.value)
        raise JSSyntaxError(f"Unexpected token {token.value!r} at {token.line}:{token.column}")

    def try_arrow_parameters(self) -> Optional[Node]:
        save = self.i
        try:
            params = self.parameters()
            if not self.match("=>"):
                self.i = save
                return None
            body = self.block() if self.current().value == "{" else self.expression()
            return node("arrow", params=params, body=body)
        except JSSyntaxError:
            self.i = save
            return None

    def array_literal(self) -> Node:
        self.expect("[")
        items = []
        while self.current().value != "]":
            if self.match(","):
                items.append(node("literal", value=UNDEFINED))
                continue
            spread = bool(self.match("..."))
            items.append(node("spread", value=self.expression()) if spread else self.expression())
            if not self.match(","):
                break
        self.expect("]")
        return node("array", items=items)

    def object_literal(self) -> Node:
        self.expect("{")
        properties = []
        while self.current().value != "}":
            if self.match("..."):
                properties.append((None, self.expression(), True))
            else:
                key_token = self.current()
                if key_token.kind not in ("identifier", "keyword", "string", "number"):
                    raise JSSyntaxError("Invalid object property")
                self.i += 1
                key = key_token.value
                value = self.expression() if self.match(":") else node("identifier", name=key)
                properties.append((key, value, False))
            if not self.match(","):
                break
        self.expect("}")
        return node("object", properties=properties)

    def postfix(self, left: Node) -> Node:
        if self.match("("):
            args = []
            while self.current().value != ")":
                spread = bool(self.match("..."))
                value = self.expression()
                args.append(node("spread", value=value) if spread else value)
                if not self.match(","):
                    break
            self.expect(")")
            return node("call", callee=left, args=args)
        if self.match("["):
            prop = self.expression(); self.expect("]")
            return node("member", object=left, property=prop, computed=True, optional=False)
        optional = bool(self.match("?."))
        if optional or self.match("."):
            prop = self.expect_identifier()
            return node("member", object=left, property=node("literal", value=prop), computed=False, optional=optional)
        return left


class Environment:
    def __init__(self, parent: Optional["Environment"] = None):
        self.parent = parent
        self.values: dict[str, Any] = {}
        self.constants: set[str] = set()

    def declare(self, name: str, value: Any, constant: bool = False) -> None:
        if name in self.values:
            raise JSRuntimeError(f"Identifier '{name}' has already been declared")
        self.values[name] = value
        if constant:
            self.constants.add(name)

    def resolve(self, name: str) -> "Environment":
        if name in self.values:
            return self
        if self.parent:
            return self.parent.resolve(name)
        raise JSRuntimeError(f"{name} is not defined")

    def get(self, name: str) -> Any:
        return self.resolve(name).values[name]

    def set(self, name: str, value: Any) -> Any:
        env = self.resolve(name)
        if name in env.constants:
            raise JSRuntimeError(f"Assignment to constant variable '{name}'")
        env.values[name] = value
        return value


@dataclass
class Signal:
    kind: str
    value: Any = UNDEFINED


class JSFunction:
    def __init__(self, params: list[Node], body: Node, closure: Environment, name: Optional[str] = None, arrow: bool = False):
        self.params = params
        self.body = body
        self.closure = closure
        self.name = name or "anonymous"
        self.arrow = arrow

    def call(self, interpreter: "Interpreter", args: list[Any], this_value: Any = UNDEFINED) -> Any:
        env = Environment(self.closure)
        env.declare("this", this_value)
        env.declare("arguments", list(args))
        index = 0
        for param in self.params:
            if param.data["rest"]:
                value = args[index:]
                index = len(args)
            elif index < len(args):
                value = args[index]
                index += 1
            elif param.data["default"] is not None:
                value = interpreter.evaluate(param.data["default"], env)
            else:
                value = UNDEFINED
            env.declare(param.data["name"], value)
        result = interpreter.execute(self.body, env, create_scope=False) if self.body.kind == "block" else interpreter.evaluate(self.body, env)
        return result.value if isinstance(result, Signal) and result.kind == "return" else (UNDEFINED if isinstance(result, Signal) else result)

    def __repr__(self) -> str:
        return f"[Function: {self.name}]"


class NativeFunction:
    def __init__(self, function: Callable[..., Any], name: str = "native"):
        self.function = function
        self.name = name

    def call(self, interpreter: "Interpreter", args: list[Any], this_value: Any = UNDEFINED) -> Any:
        return self.function(interpreter, args, this_value)

    def __repr__(self) -> str:
        return f"[Function: {self.name}]"


class JSObject(dict):
    pass


class JSDate:
    def __init__(self, args: list[Any]):
        if not args:
            self.value = _datetime.datetime.now()
        elif isinstance(args[0], (int, float)):
            self.value = _datetime.datetime.fromtimestamp(args[0] / 1000)
        else:
            text = str(args[0]).replace("Z", "+00:00")
            self.value = _datetime.datetime.fromisoformat(text)


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def js_truthy(value: Any) -> bool:
    if value is UNDEFINED or value is None or value is False:
        return False
    if is_number(value) and (value == 0 or math.isnan(value)):
        return False
    if value == "":
        return False
    return True


def js_number(value: Any) -> float | int:
    if value is UNDEFINED:
        return float("nan")
    if value is None:
        return 0
    if value is True:
        return 1
    if value is False:
        return 0
    if is_number(value):
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return 0
        try:
            if text.lower().startswith("0x"):
                return int(text, 16)
            number = float(text)
            return int(number) if number.is_integer() else number
        except ValueError:
            return float("nan")
    return js_number(js_primitive(value))


def js_primitive(value: Any) -> Any:
    if isinstance(value, list):
        return ",".join(js_string(item) if item is not None and item is not UNDEFINED else "" for item in value)
    if isinstance(value, dict):
        return "[object Object]"
    return value


def js_string(value: Any) -> str:
    if value is UNDEFINED:
        return "undefined"
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if is_number(value):
        if isinstance(value, float) and math.isnan(value):
            return "NaN"
        if isinstance(value, float) and math.isinf(value):
            return "Infinity" if value > 0 else "-Infinity"
        if float(value).is_integer():
            return str(int(value))
        return str(value)
    return str(js_primitive(value))


def strict_equal(a: Any, b: Any) -> bool:
    if a is UNDEFINED or b is UNDEFINED:
        return a is b
    if a is None or b is None:
        return a is b
    if type(a) is bool or type(b) is bool:
        return type(a) is type(b) and a == b
    if is_number(a) and is_number(b):
        return not (isinstance(a, float) and math.isnan(a)) and not (isinstance(b, float) and math.isnan(b)) and a == b
    if isinstance(a, str) and isinstance(b, str):
        return a == b
    return a is b


def loose_equal(a: Any, b: Any) -> bool:
    if strict_equal(a, b):
        return True
    if (a is None and b is UNDEFINED) or (a is UNDEFINED and b is None):
        return True
    if isinstance(a, bool):
        return loose_equal(js_number(a), b)
    if isinstance(b, bool):
        return loose_equal(a, js_number(b))
    if (is_number(a) and isinstance(b, str)) or (isinstance(a, str) and is_number(b)):
        return js_number(a) == js_number(b)
    return False


class Interpreter:
    def __init__(self, stdout: Any = None):
        self.stdout = stdout or sys.stdout
        self.global_env = Environment()
        self._install_builtins()

    def run(self, source: str) -> Any:
        ast = parse_source(source)
        return self.execute(ast, self.global_env)

    def execute(self, statement: Node, env: Environment, create_scope: bool = True) -> Any:
        kind, data = statement.kind, statement.data
        if kind in ("program", "block"):
            scope = Environment(env) if kind == "block" and create_scope else env
            self._hoist(data["body"], scope)
            result: Any = UNDEFINED
            for item in data["body"]:
                result = self.execute(item, scope)
                if isinstance(result, Signal):
                    return result
            return result
        if kind == "empty":
            return UNDEFINED
        if kind == "variable":
            for target, expression in data["declarations"]:
                value = UNDEFINED if expression is None else self.evaluate(expression, env)
                self.bind_pattern(target, value, env, data["declaration"] == "const")
            return UNDEFINED
        if kind == "function_declaration":
            if data["name"] not in env.values:
                env.declare(data["name"], JSFunction(data["params"], data["body"], env, data["name"]))
            return UNDEFINED
        if kind == "expression_statement":
            return self.evaluate(data["expression"], env)
        if kind == "if":
            branch = data["consequent"] if js_truthy(self.evaluate(data["test"], env)) else data["alternate"]
            return self.execute(branch, env) if branch else UNDEFINED
        if kind in ("while", "do_while"):
            first = True
            while first or (kind == "while" and js_truthy(self.evaluate(data["test"], env))) or (kind == "do_while" and js_truthy(self.evaluate(data["test"], env))):
                first = False
                result = self.execute(data["body"], env)
                if isinstance(result, Signal):
                    if result.kind == "break": break
                    if result.kind == "return": return result
            return UNDEFINED
        if kind == "for":
            loop_env = Environment(env)
            if data["init"]:
                self.execute(data["init"], loop_env) if isinstance(data["init"], Node) and data["init"].kind == "variable" else self.evaluate(data["init"], loop_env)
            while data["test"] is None or js_truthy(self.evaluate(data["test"], loop_env)):
                result = self.execute(data["body"], loop_env)
                if isinstance(result, Signal):
                    if result.kind == "break": break
                    if result.kind == "return": return result
                if data["update"]:
                    self.evaluate(data["update"], loop_env)
            return UNDEFINED
        if kind == "for_each":
            loop_env = Environment(env)
            iterable = self.evaluate(data["iterable"], loop_env)
            values: Iterable[Any] = range(len(iterable)) if data["operator"] == "in" and isinstance(iterable, list) else (iterable.keys() if data["operator"] == "in" else iterable)
            for value in values:
                self.assign_for_target(data["init"], value, loop_env)
                result = self.execute(data["body"], loop_env)
                if isinstance(result, Signal):
                    if result.kind == "break": break
                    if result.kind == "return": return result
            return UNDEFINED
        if kind == "switch":
            value = self.evaluate(data["expression"], env)
            active = False
            for test, body in data["cases"]:
                if test is None or strict_equal(value, self.evaluate(test, env)):
                    active = True
                if active:
                    for item in body:
                        result = self.execute(item, env)
                        if isinstance(result, Signal):
                            if result.kind == "break": return UNDEFINED
                            return result
            return UNDEFINED
        if kind in ("return", "break", "continue"):
            return Signal(kind, self.evaluate(data["value"], env) if kind == "return" and data["value"] else UNDEFINED)
        raise JSRuntimeError(f"Unsupported statement: {kind}")

    def _hoist(self, statements: list[Node], env: Environment) -> None:
        for statement in statements:
            if statement.kind == "function_declaration" and statement.data["name"] not in env.values:
                data = statement.data
                env.declare(data["name"], JSFunction(data["params"], data["body"], env, data["name"]))

    def bind_pattern(self, pattern: Node, value: Any, env: Environment, constant: bool = False) -> None:
        if pattern.kind == "binding":
            env.declare(pattern.data["name"], value, constant)
            return
        items = pattern.data["items"]
        values = list(value)
        for index, item in enumerate(items):
            if item is None:
                continue
            bound = values[index:] if item.data["rest"] else (values[index] if index < len(values) else UNDEFINED)
            env.declare(item.data["name"], bound, constant)

    def assign_for_target(self, target: Node, value: Any, env: Environment) -> None:
        if target.kind == "variable":
            pattern = target.data["declarations"][0][0]
            name = pattern.data["name"]
            if name in env.values:
                env.values[name] = value
            else:
                env.declare(name, value, target.data["declaration"] == "const")
        else:
            self.assign(target, value, env)

    def evaluate(self, expression: Node, env: Environment) -> Any:
        kind, data = expression.kind, expression.data
        if kind == "literal":
            return data["value"]
        if kind == "identifier":
            return env.get(data["name"])
        if kind == "array":
            result = []
            for item in data["items"]:
                value = self.evaluate(item.data["value"], env) if item.kind == "spread" else self.evaluate(item, env)
                result.extend(value if item.kind == "spread" else [value])
            return result
        if kind == "object":
            result = JSObject()
            for key, item, spread in data["properties"]:
                value = self.evaluate(item, env)
                result.update(value) if spread else result.__setitem__(key, value)
            return result
        if kind in ("function", "arrow"):
            function = JSFunction(data["params"], data["body"], env, data.get("name"), kind == "arrow")
            if data.get("name"):
                env.declare(data["name"], function)
            return function
        if kind == "unary":
            value = self.evaluate(data["value"], env)
            return {"!": lambda: not js_truthy(value), "+": lambda: js_number(value), "-": lambda: -js_number(value), "typeof": lambda: self.typeof(value)}[data["operator"]]()
        if kind == "binary":
            return self.binary(data["operator"], data["left"], data["right"], env)
        if kind == "conditional":
            return self.evaluate(data["consequent"] if js_truthy(self.evaluate(data["test"], env)) else data["alternate"], env)
        if kind == "assignment":
            right = self.evaluate(data["right"], env)
            if data["operator"] == "=":
                return self.assign(data["left"], right, env)
            current = self.evaluate(data["left"], env)
            value = self.apply_binary(data["operator"][:-1], current, right)
            return self.assign(data["left"], value, env)
        if kind == "update":
            old = self.evaluate(data["target"], env)
            value = js_number(old) + (1 if data["operator"] == "++" else -1)
            self.assign(data["target"], value, env)
            return value if data["prefix"] else old
        if kind == "member":
            obj = self.evaluate(data["object"], env)
            if data["optional"] and (obj is None or obj is UNDEFINED):
                return UNDEFINED
            prop = self.evaluate(data["property"], env)
            return self.get_property(obj, prop)
        if kind == "call":
            this_value = UNDEFINED
            if data["callee"].kind == "member":
                this_value = self.evaluate(data["callee"].data["object"], env)
            callee = self.evaluate(data["callee"], env)
            args = []
            for arg in data["args"]:
                value = self.evaluate(arg.data["value"], env) if arg.kind == "spread" else self.evaluate(arg, env)
                args.extend(value if arg.kind == "spread" else [value])
            return self.call(callee, args, this_value)
        if kind == "new":
            if data["callee"].kind == "call":
                return self.evaluate(data["callee"], env)
            callee = self.evaluate(data["callee"], env)
            return self.call(callee, [], UNDEFINED)
        raise JSRuntimeError(f"Unsupported expression: {kind}")

    def binary(self, operator: str, left_node: Node, right_node: Node, env: Environment) -> Any:
        left = self.evaluate(left_node, env)
        if operator == "&&":
            return self.evaluate(right_node, env) if js_truthy(left) else left
        if operator == "||":
            return left if js_truthy(left) else self.evaluate(right_node, env)
        if operator == "??":
            return self.evaluate(right_node, env) if left is None or left is UNDEFINED else left
        return self.apply_binary(operator, left, self.evaluate(right_node, env))

    def apply_binary(self, operator: str, left: Any, right: Any) -> Any:
        if operator == "+":
            a, b = js_primitive(left), js_primitive(right)
            return js_string(a) + js_string(b) if isinstance(a, str) or isinstance(b, str) else js_number(a) + js_number(b)
        if operator == "-": return js_number(left) - js_number(right)
        if operator == "*": return js_number(left) * js_number(right)
        if operator == "/":
            a, b = js_number(left), js_number(right)
            if b == 0: return float("nan") if a == 0 else math.copysign(float("inf"), a * (b or 1))
            return a / b
        if operator == "%": return js_number(left) % js_number(right)
        if operator == "**": return js_number(left) ** js_number(right)
        if operator == "==": return loose_equal(left, right)
        if operator == "!=": return not loose_equal(left, right)
        if operator == "===": return strict_equal(left, right)
        if operator == "!==": return not strict_equal(left, right)
        if operator in ("<", "<=", ">", ">="):
            a, b = js_primitive(left), js_primitive(right)
            if not (isinstance(a, str) and isinstance(b, str)):
                a, b = js_number(a), js_number(b)
            return {"<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[operator]
        if operator == "in": return str(left) in right or left in right
        raise JSRuntimeError(f"Unsupported operator {operator}")

    def assign(self, target: Node, value: Any, env: Environment) -> Any:
        if target.kind == "identifier":
            return env.set(target.data["name"], value)
        if target.kind == "member":
            obj = self.evaluate(target.data["object"], env)
            prop = self.evaluate(target.data["property"], env)
            self.set_property(obj, prop, value)
            return value
        raise JSRuntimeError("Invalid assignment target")

    def call(self, callee: Any, args: list[Any], this_value: Any = UNDEFINED) -> Any:
        if isinstance(callee, (JSFunction, NativeFunction)):
            return callee.call(self, args, this_value)
        raise JSRuntimeError(f"{js_string(callee)} is not a function")

    def get_property(self, obj: Any, prop: Any) -> Any:
        prop = js_string(prop)
        if prop == "length" and isinstance(obj, (list, str)):
            return len(obj)
        if isinstance(obj, list):
            if re.fullmatch(r"\d+", prop):
                index = int(prop); return obj[index] if index < len(obj) else UNDEFINED
            method = self.array_method(prop)
            if method: return method
        if isinstance(obj, str):
            if re.fullmatch(r"\d+", prop):
                index = int(prop); return obj[index] if index < len(obj) else UNDEFINED
            method = self.string_method(prop)
            if method: return method
        if is_number(obj):
            method = self.number_method(prop)
            if method: return method
        if isinstance(obj, JSDate):
            method = self.date_method(prop)
            if method: return method
        if isinstance(obj, dict):
            return obj.get(prop, UNDEFINED)
        return UNDEFINED

    def set_property(self, obj: Any, prop: Any, value: Any) -> None:
        prop = js_string(prop)
        if isinstance(obj, list) and re.fullmatch(r"\d+", prop):
            index = int(prop)
            while len(obj) <= index: obj.append(UNDEFINED)
            obj[index] = value
        elif isinstance(obj, dict):
            obj[prop] = value
        else:
            raise JSRuntimeError("Cannot set property")

    def array_method(self, name: str) -> Optional[NativeFunction]:
        def method(interpreter: "Interpreter", args: list[Any], arr: list[Any]) -> Any:
            if name == "push": arr.extend(args); return len(arr)
            if name == "pop": return arr.pop() if arr else UNDEFINED
            if name == "shift": return arr.pop(0) if arr else UNDEFINED
            if name == "unshift": arr[0:0] = args; return len(arr)
            if name == "join": return (js_string(args[0]) if args else ",").join(js_string(x) for x in arr)
            if name == "reverse": arr.reverse(); return arr
            if name == "includes": return any(strict_equal(x, args[0]) for x in arr)
            if name == "indexOf": return next((i for i, x in enumerate(arr) if strict_equal(x, args[0])), -1)
            if name == "slice":
                start = int(js_number(args[0])) if args else 0; end = int(js_number(args[1])) if len(args) > 1 and args[1] is not UNDEFINED else len(arr)
                return arr[start:end]
            if name == "splice":
                start = int(js_number(args[0])); delete = int(js_number(args[1])) if len(args) > 1 else len(arr) - start
                removed = arr[start:start + delete]; arr[start:start + delete] = args[2:]; return removed
            if name == "concat":
                result = list(arr)
                for value in args: result.extend(value if isinstance(value, list) else [value])
                return result
            if name == "sort":
                if args:
                    compare = args[0]
                    from functools import cmp_to_key
                    arr.sort(key=cmp_to_key(lambda a, b: int(js_number(interpreter.call(compare, [a, b])))))
                else: arr.sort(key=js_string)
                return arr
            if name in ("map", "filter", "find", "some", "every", "forEach"):
                callback = args[0]
                results = [interpreter.call(callback, [value, index, arr]) for index, value in enumerate(arr)]
                if name == "map": return results
                if name == "filter": return [value for value, keep in zip(arr, results) if js_truthy(keep)]
                if name == "find": return next((value for value, keep in zip(arr, results) if js_truthy(keep)), UNDEFINED)
                if name == "some": return any(js_truthy(x) for x in results)
                if name == "every": return all(js_truthy(x) for x in results)
                return UNDEFINED
            if name == "reduce":
                callback = args[0]
                if len(args) > 1: accumulator, start = args[1], 0
                elif arr: accumulator, start = arr[0], 1
                else: raise JSRuntimeError("Reduce of empty array with no initial value")
                for index in range(start, len(arr)):
                    accumulator = interpreter.call(callback, [accumulator, arr[index], index, arr])
                return accumulator
            raise JSRuntimeError(f"Unsupported Array method {name}")
        supported = {"push", "pop", "shift", "unshift", "join", "reverse", "includes", "indexOf", "slice", "splice", "concat", "sort", "map", "filter", "find", "some", "every", "forEach", "reduce"}
        return NativeFunction(method, f"Array.{name}") if name in supported else None

    def string_method(self, name: str) -> Optional[NativeFunction]:
        def method(interpreter: "Interpreter", args: list[Any], text: str) -> Any:
            values = [js_string(x) for x in args]
            if name == "split": return list(text) if values and values[0] == "" else text.split(values[0] if values else ",")
            if name == "trim": return text.strip()
            if name == "toUpperCase": return text.upper()
            if name == "toLowerCase": return text.lower()
            if name == "includes": return values[0] in text
            if name == "startsWith": return text.startswith(values[0])
            if name == "endsWith": return text.endswith(values[0])
            if name == "indexOf": return text.find(values[0])
            if name in ("slice", "substring"):
                start = int(js_number(args[0])) if args else 0; end = int(js_number(args[1])) if len(args) > 1 else len(text)
                if name == "substring": start, end = max(0, start), max(0, end); start, end = min(start, end), max(start, end)
                return text[start:end]
            if name == "replace": return text.replace(values[0], values[1], 1)
            if name == "replaceAll": return text.replace(values[0], values[1])
            if name == "charAt": return text[int(js_number(args[0]))] if int(js_number(args[0])) < len(text) else ""
            raise JSRuntimeError(f"Unsupported String method {name}")
        supported = {"split", "trim", "toUpperCase", "toLowerCase", "includes", "startsWith", "endsWith", "indexOf", "slice", "substring", "replace", "replaceAll", "charAt"}
        return NativeFunction(method, f"String.{name}") if name in supported else None

    def date_method(self, name: str) -> Optional[NativeFunction]:
        def method(interpreter: "Interpreter", args: list[Any], date: JSDate) -> Any:
            if name == "getFullYear": return date.value.year
            if name == "getMonth": return date.value.month - 1
            if name == "getDate": return date.value.day
            if name == "getDay": return (date.value.weekday() + 1) % 7
            if name == "getTime": return int(date.value.timestamp() * 1000)
            if name == "toISOString": return date.value.astimezone(_datetime.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
            if name == "toString": return str(date.value)
            return UNDEFINED
        supported = {"getFullYear", "getMonth", "getDate", "getDay", "getTime", "toISOString", "toString"}
        return NativeFunction(method, f"Date.{name}") if name in supported else None

    def number_method(self, name: str) -> Optional[NativeFunction]:
        def method(interpreter: "Interpreter", args: list[Any], number: Any) -> Any:
            if name == "toFixed":
                digits = int(js_number(args[0])) if args else 0
                return f"{number:.{digits}f}"
            if name == "toString":
                return js_string(number)
            return UNDEFINED
        return NativeFunction(method, f"Number.{name}") if name in {"toFixed", "toString"} else None

    def typeof(self, value: Any) -> str:
        if value is UNDEFINED: return "undefined"
        if value is None: return "object"
        if isinstance(value, bool): return "boolean"
        if is_number(value): return "number"
        if isinstance(value, str): return "string"
        if isinstance(value, (JSFunction, NativeFunction)): return "function"
        return "object"

    def _install_builtins(self) -> None:
        def console_log(interpreter: "Interpreter", args: list[Any], this: Any) -> Any:
            print(" ".join(js_string(arg) for arg in args), file=interpreter.stdout)
            return UNDEFINED
        self.global_env.declare("console", JSObject(log=NativeFunction(console_log, "console.log")))
        self.global_env.declare("Number", NativeFunction(lambda i, a, t: js_number(a[0]) if a else 0, "Number"))
        self.global_env.declare("String", NativeFunction(lambda i, a, t: js_string(a[0]) if a else "", "String"))
        self.global_env.declare("Boolean", NativeFunction(lambda i, a, t: js_truthy(a[0]) if a else False, "Boolean"))
        self.global_env.declare("parseInt", NativeFunction(lambda i, a, t: self._parse_int(a), "parseInt"))
        self.global_env.declare("parseFloat", NativeFunction(lambda i, a, t: self._parse_float(a), "parseFloat"))
        self.global_env.declare("isNaN", NativeFunction(lambda i, a, t: math.isnan(float(js_number(a[0]))), "isNaN"))
        math_object = JSObject()
        constants = {"PI": math.pi, "E": math.e, "LN2": math.log(2), "LN10": math.log(10), "SQRT2": math.sqrt(2)}
        math_object.update(constants)
        funcs = {
            "floor": math.floor, "ceil": math.ceil, "round": lambda x: math.floor(x + 0.5), "abs": abs,
            "sqrt": math.sqrt, "pow": pow, "min": min, "max": max, "trunc": math.trunc,
        }
        for name, func in funcs.items():
            math_object[name] = NativeFunction(lambda i, a, t, f=func: f(*(js_number(x) for x in a)), f"Math.{name}")
        math_object["random"] = NativeFunction(lambda i, a, t: random.random(), "Math.random")
        self.global_env.declare("Math", math_object)
        self.global_env.declare("Date", NativeFunction(lambda i, a, t: JSDate(a), "Date"))
        self.global_env.declare("Object", JSObject(
            keys=NativeFunction(lambda i, a, t: list(a[0].keys()), "Object.keys"),
            values=NativeFunction(lambda i, a, t: list(a[0].values()), "Object.values"),
            entries=NativeFunction(lambda i, a, t: [[key, value] for key, value in a[0].items()], "Object.entries"),
        ))
        self.global_env.declare("Array", JSObject(
            isArray=NativeFunction(lambda i, a, t: isinstance(a[0], list), "Array.isArray"),
        ))
        self.global_env.declare("NaN", float("nan"), True)
        self.global_env.declare("Infinity", float("inf"), True)

    @staticmethod
    def _parse_int(args: list[Any]) -> Any:
        text = js_string(args[0]).lstrip() if args else ""
        radix = int(js_number(args[1])) if len(args) > 1 else 10
        match = re.match(r"^[+-]?[0-9a-zA-Z]+", text)
        try: return int(match.group(0), radix) if match else float("nan")
        except ValueError: return float("nan")

    @staticmethod
    def _parse_float(args: list[Any]) -> Any:
        text = js_string(args[0]).lstrip() if args else ""
        match = re.match(r"^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?", text)
        return float(match.group(0)) if match else float("nan")


def parse_source(source: str) -> Node:
    return Parser(Lexer(source).tokenize()).program()
