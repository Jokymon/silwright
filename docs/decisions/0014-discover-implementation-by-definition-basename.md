# Discover implementation files by definition basename

**Date:** 2026-10-23

**Status:** active

## Context

NDEF files describe the structural model, while optional NIMPL files add implementation-only
fields and policies such as storage and traversal behavior. The generator needs an unambiguous
way to associate both inputs without requiring implementation concerns to be referenced by the
structural definition.

The initial implementation supports one implementation definition for an NDEF file. Silwright
also currently selects its C++ backend and `backend_cpp.map` convention implicitly, so there is
not yet a general backend-composition mechanism through which an implementation file could be
selected.

## Decision

When the Silwright generator loads a file named `<name>.ndef`, it looks in the same directory
for an optional file named `<name>.nimpl`. For example, `simple_lang.ndef` is associated with
`simple_lang.nimpl`.

If the NIMPL file exists, Silwright parses it and applies its fields and policies before semantic
validation and code generation. Its `implementation for <module>` declaration must name the
module declared by the NDEF file. A mismatch is an error. If the sibling NIMPL file does not
exist, generation continues without implementation additions or policies.

The association is currently a generator file-discovery convention. The NDEF file does not
import the NIMPL file, and the backend map does not currently select it.

## Alternatives considered

### Select a policy file from the backend map

A backend map could explicitly select an implementation definition, for example:

```text
use policy simple_lang_generic.nimpl
```

This would allow different backend maps to select different implementation definitions and
would make the composition explicit. It is a strong candidate once Silwright supports multiple
selectable backends or has demonstrated cases where their policies differ. Introducing it now
would require include resolution, composition rules, and potentially support for more than one
policy file before those requirements are established.

### Reference the NIMPL file from NDEF

An explicit NDEF reference would make the complete input set visible from the structural file,
but it would make a supposedly backend-independent definition choose implementation policy.
That works against the intended separation of concerns.

### Pass the NIMPL file on the command line

An explicit command-line option would permit arbitrary combinations without adding language
syntax. It would also make the common single-file association more verbose and easier to omit
from scripts and build rules.
