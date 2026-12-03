# Silwright

Silwright generates C++ tree data structures from declarative node descriptions. An `.ndef`
file defines the module, an optional sibling `.nimpl` adds implementation fields and policies,
and `backend_cpp.map` defines external C++ types and header dependencies.

Silwright is beta software. The current language and C++ generation workflow are usable, but
the project is still pre-1.0 and its contracts may change.

## Installation

Silwright requires Python 3.14 or newer.

```shell
pip install silwright
```

It can also be run without a permanent installation:

```shell
uvx silwright path/to/module.ndef
```

## Generate C++

From a source checkout, generate all C++ files for the included example with:

```shell
uv run silwright examples/simple_lang.ndef
```

The generated model, dump support, visitor, and transformer files are written beside the
`.ndef` file.
Generated C++ currently requires C++20.

See the [language reference](language-reference.md) for NDEF, NIMPL, and backend-map syntax, and
the [C++ backend reference](cpp_backend.md) for the generated representation and APIs. The
design decisions in `docs/decisions/` record the alternatives considered for important
language and backend choices.
