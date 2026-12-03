# Separate structural definitions from implementation definitions

**Date:** 2026-10-23

**Status:** active

## Context

NDEF originally combined the structural definition of a node model with choices about its
generated representation and operations. In particular, the `value` modifier selected embedded
storage for a field, while `transient` declared fields needed by later compiler stages and
excluded them from structural operations.

These concerns evolve for different reasons. Nodes, traits, choices, enums, fields, and their
cardinality describe the shape of the model. Storage choices, traversal behavior, and tooling
fields describe how that model is represented or used by generated code. Keeping both in NDEF
makes a structural model depend on implementation decisions and makes it harder to reuse with a
different backend or policy set.

Storage and traversal are also independent decisions. The old `value` modifier selected value
storage and implicitly caused visitors and transformers to skip the field, even though one
behavior does not inherently require the other.

## Decision

Keep structural declarations in `.ndef` files and move implementation-oriented additions and
policies into a separate `.nimpl` file.

NDEF remains responsible for modules, nodes, traits, choices, enums, structural fields, and
field cardinality. NIMPL initially supports:

- `add fields` for strongly typed implementation-only fields. These fields are generated in the
  target representation but are not part of structural dumping or traversal.
- `storage:value` for fields that use embedded value storage instead of the backend's default
  structured-reference representation.
- `traversal:skip` for fields omitted from generated visitors and transformers.

Policies are applied to qualified field names. Multiple policies that apply to the same fields
may be listed together:

```text
apply storage:value, traversal:skip for
    Place.base
    Place.projection
end
```

The policies remain distinct even when they are commonly applied together. This makes the
reason for skipping traversal explicit instead of deriving it implicitly from the storage
representation. The initial implementation requires structured `storage:value` fields to also
use `traversal:skip`, because traversal and transformation of embedded structured values are not
yet supported.

The previous inline `value` and `transient` NDEF syntax is replaced by these NIMPL concepts.
The composed model must continue to generate the same C++ representation and operations as the
equivalent former NDEF model. Discovery of the associated NIMPL file is defined separately in
[Discover implementation files by definition basename](0014-discover-implementation-by-definition-basename.md).

## Alternatives considered

### Keep implementation modifiers in NDEF

Keeping `value` and `transient` inline is compact and makes each field's generated behavior
visible at its declaration. It also preserves the coupling that motivated this decision: a
structural definition cannot be reused without accepting those representation and traversal
choices.

### Put policies and additional fields directly in the backend map

This would colocate all generation-related input and allow every backend to choose its own
policies. It would also expand the backend map from external type mapping into a model-specific
augmentation language. Shared implementation policy would need to be repeated across backend
maps. A future backend-map directive may instead select a reusable NIMPL file.

### Introduce additional structural declaration kinds

Value-oriented records or special tooling nodes could encode some distinctions structurally.
They would expand the core language and would not address operation-specific behavior such as
skipping traversal. Separate policies express the current requirements more directly.
