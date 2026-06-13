# ThunderJS

ThunderJS is a small JavaScript interpreter written from scratch in Python for
Thunder Hackathon 2.0. It does not call Node.js, a browser, or another
JavaScript engine. Source code passes through a lexer, parser, abstract syntax
tree, and evaluator implemented in `thunderjs/thunderjs.py`.

## Why ThunderJS Stands Out

- **Clean pipeline:** lexing, parsing, evaluation, and CLI presentation have
  distinct responsibilities.
- **Explain Mode:** the runtime teaches by showing real tokens, AST data,
  execution steps, and output.
- **Measured performance:** `--stats` reports lexer, parser, evaluator, and
  total timing without changing program stdout.
- **Zero dependencies:** only the Python standard library is required.
- **Tested behavior:** published examples and broader hidden-style features
  are covered by automated tests.

See [ARCHITECTURE.md](ARCHITECTURE.md) for the technical design.

## Requirements

- Python 3.10 or newer
- No third-party packages

## Run JavaScript

Run a file:

```bash
python run.py examples/armstrong.js
```

Read source from standard input:

```bash
echo 'console.log("Hello from ThunderJS");' | python run.py
```

Pass source directly:

```bash
python run.py -e 'console.log([1, 2, 3].map(x => x * 2).join(","));'
```

Start the interactive playground:

```bash
python run.py
```

You can also force this mode with `python run.py --repl`, which is convenient
for recorded or scripted demonstrations.

At the `thunderjs>` prompt, type JavaScript such as
`console.log(10 + 20);`. Use `.help` to see interactive commands and `.exit`
to close it.

## Explain Mode

ThunderJS can teach as well as execute. Explain Mode displays the lexical
tokens, generated abstract syntax tree, execution plan, and final output:

```bash
python run.py --explain examples/armstrong.js
```

For a smaller presentation example:

```bash
python run.py --explain -e "let answer = 6 * 7; console.log(answer);"
```

This mode makes the interpreter pipeline visible and is useful for demos,
classroom learning, and debugging.

## Performance Statistics

Measure each execution stage with:

```bash
python run.py --stats examples/armstrong.js
```

The JavaScript result remains on stdout. Timing information is written to
stderr, so enabling statistics does not break exact-output evaluation.

The program writes JavaScript output to stdout and errors to stderr. A failed
parse or runtime operation returns exit code 1.

## Supported Features

- `let`, `const`, and `var` declarations
- Numbers, strings, booleans, `null`, `undefined`, arrays, objects, functions
- Arithmetic, comparison, logical, assignment, update, and ternary operators
- JavaScript-style truthiness, strict equality, loose equality, and coercion
- `if`/`else`, `switch`, `for`, `for...of`, `for...in`, `while`, `do...while`
- Function declarations, function expressions, arrow functions, callbacks,
  default parameters, and rest parameters
- Array and object spread plus array destructuring
- Array mutation and lookup methods including `push`, `pop`, `shift`,
  `unshift`, `slice`, `splice`, `concat`, `includes`, `indexOf`, `sort`, and
  `reverse`
- Callback methods including `map`, `filter`, `reduce`, `find`, `some`,
  `every`, and `forEach`
- Common string methods including `replace`, `replaceAll`, `substring`,
  `slice`, `split`, `trim`, case conversion, and search methods
- `Math`, basic `Date`, `Object.keys/values/entries`, `Array.isArray`,
  `Number`, `String`, `Boolean`, `parseInt`, and `parseFloat`
- Interactive REPL with persistent variables and file loading
- Explain Mode for visualizing tokens, AST structure, execution, and output

ThunderJS intentionally implements the classroom-oriented subset requested by
the challenge. It is not a complete implementation of the ECMAScript
specification and should not execute untrusted code in production.

## Tests

```bash
python -m unittest discover -s tests -v
```

The suite includes all five published hackathon programs and additional tests
for callbacks, coercion, loops, object operations, spread/rest syntax, dates,
and array/string methods.

## Project Structure

```text
thunderjs-runtime/
|-- thunderjs/
|   |-- __init__.py
|   |-- __main__.py
|   |-- cli.py
|   `-- thunderjs.py
|-- examples/
|   |-- armstrong.js
|   `-- triangle.js
|-- tests/
|   `-- test_thunderjs.py
|-- run.py
|-- ARCHITECTURE.md
`-- README.md
```

## Architecture

1. The lexer converts source text into tokens while handling comments,
   literals, keywords, punctuation, and operators.
2. The recursive-descent and Pratt parser converts tokens into an abstract
   syntax tree while respecting precedence and associativity.
3. The evaluator executes statements in lexical environments and models
   JavaScript values, scopes, functions, control-flow signals, properties, and
   built-in methods.

## License

MIT
