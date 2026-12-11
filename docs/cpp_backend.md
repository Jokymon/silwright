# C++ backend

The C++ backend generates C++20 model, dump, visitor, and transformer APIs from an NDEF model,
its optional NIMPL additions and policies, and its backend map. See the
[language reference](language-reference.md) for the input syntax.

## Inputs and generated files

Run `silwright --version` to print the installed Silwright version.

The current command-line workflow selects the C++ backend statically. For a definition such as
`simple_lang.ndef`, it requires `backend_cpp.map` in the same directory and automatically loads
an optional sibling `simple_lang.nimpl`. Dynamic backend selection and alternative map filenames
are not currently supported.

When generation succeeds without a sibling `.nimpl` file, the CLI prints this status line
before its generated-files summary:

```text
No sibling implementation file found (simple_lang.nimpl). Using default policies.
```

```shell
uv run silwright examples/simple_lang.ndef
```

Generation writes these files beside the definition, using the `.ndef` basename:

- `<name>.hpp` and `<name>.cpp` for the model.
- `<name>_dump.hpp`, `<name>_dump.ipp`, and `<name>_dump.cpp` for dumping.
- `<name>_visitor.hpp` and `<name>_visitor.cpp` for mutable traversal.
- `<name>_transformer.hpp` and `<name>_transformer.cpp` for bottom-up rewriting.

Generated files have a banner identifying the source definition and the Silwright version
when available. Changed outputs are replaced after the files have been rendered and
prepared. Unchanged outputs keep their modification times.

The complete example consists of `examples/simple_lang.ndef`, `examples/simple_lang.nimpl`,
`examples/backend_cpp.map`, and `examples/simple_lang_main.cpp`. The example program constructs
a function definition, runs a transformer, sets a backlink from each rewritten function head
to its containing function, and dumps a rewritten function to `std::cout`.
`examples/CMakeLists.txt` builds the `simple_lang_example` executable from the example and
generated translation units.

### Build and run the example in Docker

Run these commands from the repository root with a Linux Docker engine:

```shell
docker build --tag silwright-cpp-example examples
docker run --rm silwright-cpp-example
```

The image compiles the checked-in C++ sources with GCC, CMake, and Ninja on Debian.
The second command runs the example and prints its YAML-like dump. These same commands
can be used in a CI job to check compilation and execution. To test generator changes,
regenerate the example before building the image.

## Composed-model-to-C++ mapping overview

Definition names are converted from CamelCase to snake_case. Acronym boundaries are preserved;
for example, `HTTPServer` becomes `http_server`. Field names and enum-entry spellings are not
changed. Generated member type names are namespace-qualified when a field in the same struct
would hide the type name.

| Input concept | Generated C++ representation or behavior |
| --- | --- |
| `module Name` | Namespace named `Name` exactly as written. |
| `node Name` | `struct name`, with the definition name converted to snake_case. |
| `trait Name` | `struct name`; traits applied to a node become public base structs. |
| `with Trait` | Public inheritance from the generated trait struct. |
| `choice Name` | `using name = std::variant<...>` over its generated alternatives. |
| `allwith Trait` | Public trait inheritance on every transitively reachable node, plus `as_trait` accessors for the choice. |
| `enum Name` | `enum class name_t`; enum-entry spelling is preserved. |
| Backend-mapped type | The C++ type spelling from `backend_cpp.map`, emitted verbatim. |
| Ordinary enum field | The generated `name_t` value type. |
| Ordinary node or choice field | `std::unique_ptr<T>`. |
| NIMPL `storage:value` | A node or choice stored directly as `T` instead of `std::unique_ptr<T>`. |
| NIMPL `storage:weak` | A non-owning `T*`, initialized to `nullptr` for a single field. |
| `*Type` | `std::vector<T>` around the otherwise generated representation. |
| Repeated owning choice field | Generated `<choice>_list` alias for `std::vector<std::unique_ptr<choice>>`. |
| `fixed *Type` | The same storage as `*Type`, with slot preservation for generated rewrites and choice replacements. |
| `?Type` | `std::optional<T>` for mapped, enum, and `storage:value` types; pointer-backed node and choice fields retain their pointer representation. |
| NIMPL `add fields` | Normal C++ members omitted from generated dumping, visiting, and transformation. |
| NIMPL `traversal:skip` | A field omitted from generated visiting and transformation. |

Backend-mapped and enum fields already use their resolved type, so applying `storage:value` to them
has no additional effect. Policies compose with NDEF cardinality: for example, a repeated
`Parameter` field using `storage:value` becomes `std::vector<parameter>`. A repeated weak field
becomes `std::vector<T*>`; optional weak fields remain `T*` because null already represents
absence. Owning pointers can also be null with or without `?`. The application initializes
weak links and keeps their targets alive and at stable addresses while the links are in use.
Generated rewrites may move nodes into new allocations, so refresh any affected backlinks
after a rewrite.

## Model declarations and ordering

The generated model header includes `<memory>`, `<optional>`, `<string>`, `<variant>`, and
`<vector>`, followed by dependencies from the backend map. It then emits enums, forward
declarations, traits, choices, optional choice-list aliases, and nodes in an order that satisfies
C++ completeness requirements. Order within otherwise independent groups remains stable.

Value members require complete types. Nodes affected by value dependencies are therefore
dependency-ordered, and recursive value-member cycles are rejected. Choice dependencies are
also ordered; cyclic choice aliases are invalid because C++ aliases cannot be forward-declared.

Traits generate public base structs. Their fields are flattened into derived-node dump output,
but trait types do not receive visitor or transformer entry points. Structured node or choice
values cannot currently be embedded by value inside traits because trait definitions precede
complete node definitions. A trait field whose type is a generated choice can also pass
semantic validation and fail C++ compilation because traits are emitted before choice aliases.

When a choice has `allwith`, the model header provides mutable and const
`as_trait<Trait>(choice)` overloads. They recursively unwrap nested choices and return the
requested trait reference:

```cpp
expr& value = /* ... */;
as_trait<location>(value).location = source_range{};

const expr& const_value = value;
const location& where = as_trait<location>(const_value);
```

The accessor assumes that the trait is present on every reachable node. Requesting a trait that
is not common to the choice produces a C++ template compilation error.

## Backend map interpretation

The C++ backend treats each mapping value as a C++ type spelling:

```text
@include <cstddef>
@include "project/scope.hpp"

index: std::size_t
scope: std::unique_ptr<scope>
```

An `@include` entry becomes a preprocessor `#include` in the generated model header. System
headers use `<...>` and project headers use `"..."`. Dependencies retain declaration order and
are deduplicated against the backend's generated standard includes.

The mapping value is the trimmed remainder of the line up to `#` or the newline and is emitted
as the field's C++ type. The backend does not infer required headers from that spelling; every
non-generated dependency must be listed explicitly.

## Mutable visitor

Each module generates an external mutable `visitor` class:

- Public `visit(T&)` overloads provide node and choice entry points.
- Choice visits dispatch with `std::visit`.
- Node visits call virtual `enter(T&)`, traverse children, and then call virtual `leave(T&)`.
- Only owning node and choice fields without `traversal:skip` are traversed. Trait fields and
  implementation-added fields are not traversed.
- Null pointers are skipped; repeated pointer fields visit every non-null element.

The visitor and transformer share an entry-point selection rule. A node or choice is included
if it is referenced by a traversed node field, if it is reachable as an alternative of an
included choice, or if it has no incoming reference from any node field or choice alternative.
Skipped node fields count as incoming references but do not make their target visitable on
their own. Trait fields are ignored for this calculation.

For every visitable choice, protected `replace_<choice>(...)` helpers accept either one
`std::unique_ptr<choice>` or a choice-list replacement. The visitor consumes replacement state
immediately after visiting the child and then clears it. A single choice field accepts zero or
one replacement; zero deletes the child and more than one triggers an assertion. A repeated
choice accepts any number of replacements for each child. A fixed repeated choice requires
exactly one replacement slot for each non-null child. Existing null slots are preserved in
repeated choice fields. Without a replacement request, the visitor keeps the original child.

## Mutable transformer

Each module generates an external mutable bottom-up `transformer` class:

- Public `rewrite(std::unique_ptr<T>)` overloads provide node and choice entry points.
- Choice rewrites dispatch with `std::visit` and wrap concrete replacements back into the
  choice variant.
- Rewrites process children before calling a protected virtual node hook.
- Multiple-capable nodes use `visit_multiple(T&)` and return a vector of owning pointers.
  Choice rewrites use the generated `<choice>_list` alias when available, or the equivalent
  vector type otherwise.
- Other pointer-backed nodes use `visit_single(T&)` and return `std::unique_ptr<T>`.
- Default hooks move the rewritten node into a new owning pointer, or into a one-element list
  for multiple-capable nodes.
- Only owning node and choice fields without `traversal:skip` are rewritten. Trait fields and
  implementation-added fields are not traversed, matching the visitor.

If a concrete node is a direct alternative of a transformable choice, its rewrite and hook
return type is promoted to that choice type. This allows replacing the node with any alternative
of the same choice. Exclusive direct choice membership makes that promoted return type
unambiguous. A promoted node cannot also be used directly in a pointer-backed structural field;
it must be reached through its choice.

Multiple-capable status starts with types used by repeated traversed fields and propagates
through choices in both directions. A multiple-capable choice makes its alternatives
multiple-capable, and a choice containing a multiple-capable alternative gains the same status.
Null single rewrites return `nullptr`, and null multiple rewrites return an empty list. If a
single field targets a multiple-capable type, zero replacements become `nullptr`, one is moved
back into the field, and more than one triggers an assertion.

Ordinary repeated rewrites can remove, replace, or expand elements and discard null results.
Fixed repeated rewrites preserve one output slot for each input slot. Null input elements
remain null, and each non-null element must produce exactly one replacement slot.

## Dumping

Generated `dump` overloads produce a YAML-like structural representation:

- Four spaces are used per nesting level.
- Every node starts with `_type` containing its original NDEF name.
- Field names use their original NDEF spelling. Trait fields precede the node's own fields.
- Repeated fields are lists; empty lists emit `[]`.
- Missing optionals and null pointers emit `null`.
- Strings are quoted and escaped, and booleans emit `true` or `false`.
- Enums emit their original entry names.
- Choices dump the active alternative.
- Implementation-added fields are omitted. NDEF fields with `traversal:skip` are still dumped.

Dumping follows non-null structured references, including weak pointers declared in NDEF.
The dumper assumes these links are acyclic. Declare backlinks that should stay out of the
dump with [`add fields`](language-reference.md#added-fields).

Strict YAML compatibility is not guaranteed. Dump declarations live in `_dump.hpp`; template
implementations live in `_dump.ipp`, which the header includes; `_dump.cpp` is the conventional
translation-unit entry point.

Call `dump(out, context, value)` for a node, choice, or enum. The context type is chosen by
the caller and is passed by reference to the scalar formatting hooks. Mapped scalar values
use the inline `dump_value` customization point. Its default uses
`operator<<`. Applications can provide a more-specific overload in the value type's namespace,
where argument-dependent lookup finds it and permits context-sensitive formatting. A mapped
type that is neither streamable nor customized produces a targeted compile-time diagnostic.

## C++-specific validation

In addition to the language-level checks, the C++ backend rejects:

- Module names, generated declaration names, field names, and enum entries that are invalid
  C++ identifiers or reserved keywords.
- Generated name collisions after CamelCase-to-snake_case conversion, including enum `_t`
  collisions.
- Collisions with generated list aliases or reserved names `visitor`, `transformer`,
  `as_trait`, and `as_trait_detail`.
- Structured value fields in traits.
- Weak storage on fields that do not reference nodes or choices, conflicting value and weak
  storage policies, and structured value or weak fields without skipped traversal.
- Dependency cycles that cannot be represented using C++ declarations.
