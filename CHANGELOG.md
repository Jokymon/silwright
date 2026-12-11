# Changelog

All notable changes to Silwright are documented in this file.

The project follows [Semantic Versioning](https://semver.org/). Releases are identified by a
`v<version>` Git tag matching the version in `pyproject.toml`.

## [Unreleased]

## [0.7.0] - 2026-12-11

### Added

- Build wheel and source distributions in continuous integration and smoke-test clean
  installations of both artifacts in the quality-check workflow.
- Add a Docker build and run workflow for the C++ example.
- Add `silwright --version` to print the installed package version.
- Report when the CLI uses default policies because the sibling `.nimpl` file is missing.
- Add VS Code syntax highlighting and definition navigation for `.nimpl` files.
- Add the NIMPL `storage:weak` field policy for non-owning node and choice pointers, including
  null initialization, validation, documentation, and an example containing-node backlink.
- Add optional `.nimpl` files for implementation-only fields and the `storage:value` and
  `traversal:skip` field policies, including comma-separated application of multiple policies
  to the same fields, separating C++ representation concerns from NDEF structure.

### Fixed

- Qualify generated C++ type names hidden by member names so the model compiles with GCC.

## [0.6.0] - 2026-10-23

### Added

- Add VS Code navigation and semantic recognition for trait references in `with` and `allwith`
  lists.
- Enforce that each node is a direct member of at most one choice, independent of whether the
  choices participate in generated transformer APIs.
- Add numbered, source-aware CLI diagnostics for syntax, semantic, missing-backend-map, and
  generation failures. Diagnostics now include `file:line:column`, a stable `SWxxxx` error code,
  the source line, and a caret marker instead of showing Python tracebacks for known failures.

## [0.5.0] - 2026-08-10

### Fixed

- Synchronize the project version, lockfile, and checked-in generated examples so the complete
  package can be published after the incomplete `v0.4.0` release attempt.

## [0.4.0] - 2026-08-10

### Changed

- Generated files now use a stable Silwright/version banner without generation timestamps.

### Fixed

- Render all CLI outputs before writing, write changed outputs through temporary files, and leave
  unchanged generated files untouched so their modification timestamps are preserved.

### Added

- Add transitive choice trait propagation with `choice Name allwith Trait`, including
  deterministic deduplication with explicit and overlapping trait applications.
- Generate mutable and const `as_trait<Trait>(choice)` accessors for traits shared through
  `allwith`, including recursive access through nested choices.
- Highlight the `allwith` keyword in the VS Code extension.

## [0.3.0] - 2026-07-13

### Added

- Generate C++ transformer classes for bottom-up pointer-backed node and choice rewrites.
- Add `fixed *Type` fields for repeated fields whose generated transformer rewrites must
  preserve element count.
- Add generated visitor replacement helpers for pointer-backed choice children.
- Use generated `<choice>_list` aliases in struct fields for repeated pointer-backed choices.

## [0.2.0] - 2026-07-06

### Added

- Separate generated C++ struct definitions with an empty line for improved readability.
- Generate reusable `<choice>_list` aliases for choices used by repeated pointer-backed fields.

## [0.1.3] - 2026-07-04

### Fixed

- Corrected the PyPI release metadata and workflow configuration for the initial package
  publication.

## [0.1.0] - 2026-07-04

### Added

- Parser and semantic validation for modules, nodes, choices, enums, traits, comments, value
  fields, optional and repeated fields, and transient fields.
- Configurable C++ backend mappings and include directives.
- C++ model, YAML-style dump, and visitor generation.
- Command-line interface and Python API.
- Example language definition and end-to-end C++ example.
- Visual Studio Code language support for `.ndef` files.

[Unreleased]: https://github.com/Jokymon/silwright/compare/v0.7.0...HEAD
[0.7.0]: https://github.com/Jokymon/silwright/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/Jokymon/silwright/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/Jokymon/silwright/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/Jokymon/silwright/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/Jokymon/silwright/releases/tag/v0.3.0
[0.2.0]: https://github.com/Jokymon/silwright/releases/tag/v0.2.0
[0.1.3]: https://github.com/Jokymon/silwright/releases/tag/v0.1.3
[0.1.0]: https://github.com/Jokymon/silwright/releases/tag/v0.1.0
