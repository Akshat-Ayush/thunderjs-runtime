# ThunderJS Architecture

ThunderJS uses a conventional interpreter pipeline implemented entirely in
Python. It does not invoke Node.js, a browser, or an installed JavaScript
engine.

```text
JavaScript source
      |
      v
    Lexer  ----> Token stream
      |
      v
    Parser ----> Abstract syntax tree (AST)
      |
      v
  Evaluator ---> Environments, values, functions, and control flow
      |
      v
    stdout
```

## Components

### Lexer

`Lexer` scans source from left to right and records token type, value, line,
and column. It recognizes comments, identifiers, keywords, numeric and string
literals, punctuation, and multi-character operators.

Time complexity is `O(n)` for source length `n`.

### Parser

`Parser` combines recursive descent for statements with Pratt parsing for
expressions. The precedence table keeps operators such as multiplication,
addition, equality, logical operations, assignment, and exponentiation in the
correct order.

The parser produces small `Node` objects rather than executing source text
directly. That separation makes behavior easier to test and extend.

### Runtime

`Interpreter` walks the AST. `Environment` objects implement lexical scope,
constant protection, lookup, and assignment. JavaScript and native functions
share a small callable interface. `Signal` objects model `return`, `break`, and
`continue` without mixing them with ordinary values.

JavaScript-specific helpers implement truthiness, numeric and string
conversion, strict and loose equality, property access, and common built-ins.

### CLI

`cli.py` is deliberately separate from the language engine. It owns file and
stdin handling, the interactive REPL, Explain Mode, and performance reporting.
This keeps presentation features from complicating evaluator code.

## Innovation

Explain Mode runs the same real lexer, parser, and evaluator used by normal
execution, then displays each stage. It is not a hard-coded visualization.
This turns ThunderJS into both a runtime and a beginner learning tool.

```bash
python run.py --explain -e "let answer = 6 * 7; console.log(answer);"
```

## Performance

The normal path performs one tokenization pass, one parse pass, and one AST
evaluation pass. `--stats` measures these stages independently with a
high-resolution monotonic timer and writes diagnostics to stderr so expected
stdout is unchanged.

```bash
python run.py --stats examples/armstrong.js
```

## Safety And Scope

ThunderJS targets the classroom subset listed in the challenge. It is not a
complete ECMAScript implementation and is not intended as a security sandbox
for untrusted production workloads.
