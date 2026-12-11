# Change Log

## Unreleased

## 0.11.0 - 2026-12-11

### Added

- Add NIMPL syntax highlighting and Go to Definition for policy field references and added-field
  types declared in the sibling NDEF file.

### Fixed

- Align NDEF highlighting and field type lookup with the current field syntax.

## 0.10.1 - 2026-10-23

- Publish the extension under the `capystudio` publisher ID.

## 0.10.0 - 2026-10-23

- Add explicit navigation, semantic highlighting, and diagnostics for traits referenced through
  node `with` and choice `allwith` lists.
- Add semantic highlighting and unknown-reference diagnostics for NDEF choice alternatives.
- Add an NDEF document formatter with optional format-on-save support.
- Add warning diagnostics for CamelCase definition names and snake_case field names.

## 0.9.0 - 2026-08-10

- Synchronize the extension manifest version so the complete extension can be released after the
  incomplete `vscode-v0.8.0` release attempt.

## 0.8.0 - 2026-08-10

- Highlight the `allwith` choice-trait keyword.

## 0.7.0 - 2026-07-15

- Declare workspace trust and virtual workspace capabilities for Marketplace metadata.
- Add Marketplace publishing support to the VS Code extension release workflow.
- Add a Marketplace icon with an editable SVG source.

## 0.6.0 - 2026-07-14

- Add basic highlighting for `backend_cpp.map` files.
- Add semantic highlighting, diagnostics, and Go to Definition support for NDEF field types
  resolved through the sibling `backend_cpp.map`.

## 0.5.0 - 2026-07-04

- Rename the extension and project branding from struct-gen to Silwright.

## 0.4.0 - 2026-07-03

- Highlight the `transient` field modifier.

## 0.3.0 - 2026-07-03

- Add highlighting, folding, indentation, and definition lookup for `trait` declarations.
- Highlight the `with` keyword and optional-field `?` operator.

## 0.2.0

- Add Go to Definition for node, choice, and enum types in the current NDEF file.

## 0.1.0

- Add initial NDEF syntax highlighting, comments, indentation, and folding support.
