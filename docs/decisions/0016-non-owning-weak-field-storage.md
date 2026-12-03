# Non-owning weak field storage

**Date:** 2026-12-02

**Status:** active

## Context

Implementation-only fields sometimes need to refer back to a containing node. The containing
node owns the referenced child, so making the backlink another owning pointer would misrepresent
the lifetime relationship and create an ownership cycle. The reference is an implementation
concern rather than part of the structural node model.

Silwright's C++ backend uses `std::unique_ptr` for owning structured references. Consequently,
`std::weak_ptr` cannot represent a weak reference to those objects because it requires ownership
through `std::shared_ptr`.

## Decision

Add the NIMPL field policy `storage:weak`. For the C++ backend, a node or choice field with this
policy generates as a non-owning raw pointer initialized to `nullptr`:

```text
add fields
    Child.parent: Parent
end

apply storage:weak for
    Child.parent
end
```

```cpp
parent* parent = nullptr;
```

The pointee must outlive every weak field that refers to it. Silwright does not manage or check
that lifetime.

`storage:weak` is valid only for node and choice fields and is mutually exclusive with
`storage:value`. Repeated weak fields generate as a vector of raw pointers. Optional weak fields
remain raw pointers because the null state already represents absence.

Storage and traversal remain separate policies. Until visitors and transformers support
non-owning references explicitly, a structured weak field must also have `traversal:skip`.
Fields introduced by `add fields` already have skipped traversal and dumping behavior, so a
backlink needs only the `storage:weak` application shown above.

## Alternatives considered

### Use `std::weak_ptr`

This would provide explicit expiration checks, but it is incompatible with the established
`std::unique_ptr` ownership model and would require changing owning fields to shared ownership.

### Infer weak storage for every added structured field

Some implementation-only fields legitimately own their values. Keeping `storage:weak` explicit
preserves the existing default and makes lifetime intent visible at the application site.

### Add an NDEF field modifier

A structural modifier would place a representation and lifetime policy in NDEF, contradicting
the established separation between structural definitions and implementation definitions.
