# Language reference

Silwright has three small input languages. NDEF files describe the structure of a node model,
optional NIMPL files add implementation-only fields and policies, and backend map files connect
otherwise external attribute types to a generation backend. NDEF does not assign a
target-language representation, and the map language preserves target type spellings without
interpreting them. The currently implemented [C++ backend](cpp_backend.md) defines how the
composed inputs are represented.

## NDEF language reference

### Files

- A node-definition file uses the `.ndef` suffix.
- One `.ndef` file contains exactly one module.
- The module declaration must be the first declaration in the file.
- Definitions may refer to declarations that occur later in the same file.

### Lexical rules

Names use ASCII letters, digits, and underscores and cannot begin with a digit:

```text
[A-Za-z_][A-Za-z0-9_]*
```

NDEF comments begin with `//` and continue through the end of the line. Spaces and tabs can
separate tokens. Blank lines are accepted around declarations and between node or trait
fields. Comment-only lines are accepted inside declaration bodies. Within a choice or enum,
keep the alternatives connected by `|` as described below.

The language keywords are:

```text
module node trait choice enum end with allwith fixed
```

`*`, `?`, `:`, `|`, and `,` are syntax operators or separators. Keywords are contextual in
some name positions, but keyword names should be avoided where their meaning could be
ambiguous.

### Grammar overview

The following EBNF is descriptive. `newline` is significant because declarations and fields
are line-oriented.

```text
file           = { newline }, module, line-end, { definition } ;
module         = "module", name ;
line-end       = newline, { newline } ;

definition     = node | trait | choice | enum ;

node           = "node", name, [ trait-list ], line-end,
                 { field, line-end }, "end", line-end ;
trait-list     = "with", name, { ",", name } ;

trait          = "trait", name, line-end,
                 { field, line-end }, "end", line-end ;

field          = name, ":", [ "fixed" ], [ "*" | "?" ], name ;

choice         = "choice", name, [ all-trait-list ], line-end,
                 option-list, line-end, "end", line-end ;
all-trait-list = "allwith", name, { ",", name } ;

enum           = "enum", name, line-end,
                 option-list, line-end, "end", line-end ;

option-list    = name, { [ newline ], "|", [ newline ], name } ;
```

Within an option list, a newline may appear directly before or after `|`. Inline, leading-pipe,
trailing-pipe, and mixed layouts are accepted. A trailing `|` without another option is invalid.

### Modules

```text
module expressions
```

A module contains all declarations in the file and gives the model a name. How that name is
represented in generated output is a backend concern.

### Nodes and fields

A node declares a structured type consisting of named fields:

```text
node BinaryExpression
    op: BinaryOp
    left: Expr
    right: Expr
end
```

A field type may name a node, choice, or enum declared in the module, or an external attribute
type supplied by a backend map. Names such as `number` and `identifier` are external types
when supplied by the map. NDEF has no predefined scalar types. Traits are applied with `with`
and cannot be used as ordinary field types. Nodes and traits may have empty bodies.

#### Field modifiers

Cardinality modifiers have the fixed order shown below:

```text
field: [fixed] [* | ?] Type
```

- `*` makes a field repeated.
- `fixed` marks a repeated field whose element count must be preserved by structural
  transformations. It is valid only together with `*`.
- `?` makes a field optional. `*` and `?` are mutually exclusive.

Examples:

```text
names: *identifier
arguments: fixed *Expr
metadata: ?Metadata
```

The concrete representation of repetition, optionality, and ordinary node relationships is
defined by each backend. Use [NIMPL field policies](#field-policies) for storage and traversal.
The former inline modifiers `value` and `transient` have been removed. Use `storage:value`
for embedded storage and `add fields` for implementation-only members.

### Choices

```text
choice Expr allwith Location, Attributes
    Number | BinaryExpression
    | FunctionCall
end
```

A choice declares a sum of one or more nodes or other choices. A node may be listed as a direct
alternative of at most one choice in a module. Nesting one choice inside another leaves the
node's direct membership unchanged. Cyclic choice dependencies are invalid.

An `allwith` list applies its traits to every node reachable through the choice alternatives.
Propagation is transitive through nested choices and affects uses of those nodes outside the
annotated choice as well. Explicit node traits are ordered before inferred choice traits;
inferred traits follow choice declaration order and their order within each `allwith` list.
Repeated applications, including overlap with an explicit `with`, are deduplicated at the first
occurrence.

### Enums

```text
enum BinaryOp
    Plus | Minus | Multiply
end
```

An enum declares a distinct type and introduces one or more named values. Enum option lists
use the same flexible layout as choices.

### Traits

```text
trait Location
    location: source_range
end

node FunctionHead with Location
    name: identifier
end
```

A trait declares reusable fields. A node applies one or more comma-separated traits with
`with`, and a choice can propagate traits with `allwith`. Traits cannot inherit from other
traits or appear as choice alternatives. Repeated applications are deduplicated; field-name
collisions between applied traits or between a trait and a node are invalid.

### Semantic validation

Validation and generation diagnostics are errors. The CLI reports known failures on standard
error with stable `SWxxxx` codes. When source context is available, the diagnostic includes a
one-based `file:line:column` location, a source line, and a caret marker.

Semantic analysis rejects:

- Duplicate declarations, fields, enum entries, and choice alternatives.
- Unknown field types, traits, and choice alternatives.
- Traits used as ordinary field types or choice alternatives.
- A node listed as a direct alternative of more than one choice.
- Invalid modifier combinations.
- Cyclic choices and recursive by-value node dependencies.
- Field collisions introduced through traits.
- Unknown implementation-policy targets, unknown policies, and invalid policy combinations.

A field type that is neither declared in the NDEF module nor provided by the backend map is
unknown. The analyzer cannot distinguish a misspelled declaration from a missing backend
mapping. Backends may impose additional naming and representation restrictions.

### Language versioning

NDEF files do not declare a language version. Version syntax is deliberately deferred because
the format currently has limited distribution and no demonstrated compatibility need.

## NIMPL language reference

### Files and discovery

An implementation-definition file uses the `.nimpl` suffix. When Silwright loads `<name>.ndef`,
it automatically composes an optional `<name>.nimpl` from the same directory before validation
and generation. The file begins with `implementation for <module>`, whose module name must match
the NDEF module.

The CLI takes the `.ndef` path as its input. If the matching `.nimpl` is absent, generation
uses the backend defaults and prints a [status line](cpp_backend.md#inputs-and-generated-files)
on success. NIMPL comments use the same `//` line-comment syntax as NDEF.

### Grammar overview

```text
file               = { newline }, implementation, newline, { section | newline } ;
implementation     = "implementation", "for", name ;
section            = add-fields | policy-application ;
add-fields         = "add", "fields", newline,
                     added-line, { added-line }, "end", line-end ;
added-line         = qualified-field, line-end | newline ;
qualified-field    = name, ".", field ;
policy-application = "apply", policy, { ",", policy }, "for", newline,
                     reference-line, { reference-line }, "end", line-end ;
reference-line     = field-reference, line-end | newline ;
field-reference    = name, ".", name ;
policy             = name, ":", name ;
```

The `apply` header, including its comma-separated policies and `for`, goes on one line.
Write each qualified field on its own line. Blank lines and comment-only lines are accepted
inside section bodies. A policy is a single token such as `storage:weak`, with no whitespace
around its colon. The grammar uses `field` and `line-end` from the NDEF grammar above.

### Added fields

`add fields` introduces strongly typed implementation-only fields on nodes or traits:

```text
add fields
    FunctionDefinition.function_scope: scope
    FunctionHead.parent_function: FunctionDefinition
end
```

Added fields support the same `fixed`, `*`, and `?` cardinality syntax as NDEF fields. They are
generated as ordinary members but are excluded from structural dumping, visiting, and
transformation. Added fields are appended to their owners in source order. The owner must be
a node or trait declared in the matching NDEF file. A field added to a trait is inherited by
nodes that get the trait through `with` or `allwith`. Added fields follow the same type
resolution and field name collision rules as NDEF fields.

### Field policies

`apply` assigns one or more implementation policies to qualified fields. Qualify each field
with the node or trait that declares it. Use the trait name for an inherited field. Silwright
collects all `add fields` declarations before applying policies, so the target can be declared
in the NDEF file or in any `add fields` block.

```text
apply storage:value, traversal:skip for
    Place.base
    Place.projection
end

apply storage:weak for
    FunctionHead.parent_function
end
```

The supported policies are:

- `storage:value` stores a node or choice directly instead of using the backend's default owning
  relationship representation. It has no additional effect on mapped or enum types. The C++
  backend rejects embedded node and choice fields on traits.
- `storage:weak` stores a non-owning reference to a node or choice. It is mutually exclusive
  with `storage:value`. The application manages the lifetime of the referenced object.
- `traversal:skip` excludes a field from generated visitors and transformers. Structural dumps
  still include fields declared in NDEF, including those with `traversal:skip`.

A node or choice field declared in NDEF needs an explicit `traversal:skip` when it uses
`storage:value` or `storage:weak`. List the storage policy and `traversal:skip` in the same
`apply` header or in separate blocks. Added fields already skip traversal. Use `add fields`
for backlinks that should also be omitted from dumps. The C++ dumper follows non-null weak
references declared in NDEF, so a backlink declared there can cause recursive dumping.

Unknown policies and unknown field references are errors.

## Backend map language reference

### Purpose

A backend map associates external field types used in NDEF or NIMPL with target representations.
This keeps target-language type spellings and dependencies in a separate file.

For example, the following model uses the external types `identifier` and `source_range`:

```text
node NameExpression
    name: identifier
    location: source_range
end
```

A backend map must supply those types before a backend can generate the model:

```text
identifier: target-specific string type
source_range: target-specific source-range type
```

The text to the right of `:` is opaque to the map language. Its syntax and meaning belong to
the selected backend.

### Syntax

A map file is line-oriented and contains type mappings and dependency directives:

```text
map-file   = { newline | mapping | dependency } ;
mapping    = name, ":", target-spelling, newline ;
dependency = "@include", include-spelling, newline ;
```

Names follow the same ASCII identifier rule as NDEF names. A target spelling is the trimmed
remainder of its line up to `#` or the newline. It may contain spaces and punctuation. Map-file
comments begin with `#` and continue through the end of the line.

### Type mappings

```text
identifier: target-specific string type
index: target-specific size type
```

The left side is the type name used by fields. The right side is passed to the backend as
the requested target representation. Duplicate mapping names are invalid; unused mappings are
allowed.

Keep mapping names distinct from NDEF declaration names. C++ member generation prefers the
mapping on a collision, while validation and the generated operations may still use the NDEF
declaration.

### Dependency directives

```text
@include <system-dependency>
@include "project-dependency"
```

`@include` records a backend dependency. Its spelling must be enclosed in either angle brackets
or double quotes and is otherwise preserved. The selected backend determines what inclusion
means, where the dependency is emitted, and whether duplicate dependencies are retained. The
directive name and delimiters reflect the currently implemented format; they do not prescribe
how future backends must represent dependencies in their target languages.

### Backend selection and file discovery

The map language itself does not select a backend or prescribe a filename. Those are integration
decisions made by the command-line workflow or embedding application. The current
[C++ backend](cpp_backend.md#inputs-and-generated-files) uses a sibling file named
`backend_cpp.map` and gives `@include` its C++ header meaning.
