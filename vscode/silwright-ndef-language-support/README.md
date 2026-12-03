# Silwright NDEF Language Support

Basic Visual Studio Code language support for Silwright `.ndef`, `.nimpl`, and
`backend_cpp.map` files.

## Features

- TextMate syntax highlighting for `module`, `node`, `trait`, `choice`, `enum`, `end`, `value`,
  `transient`, `fixed`, `with`, and `allwith`
- Highlighting for `*` and `|` operators and `//` line comments
- Declaration-name and field-name highlighting
- Basic highlighting for `backend_cpp.map` mappings and `@include` directives
- NIMPL highlighting for implementation headers, `add fields` declarations, `apply` policies,
  and qualified field names, with block folding, indentation, and line comments
- Semantic highlighting for NDEF field types, choice alternatives, and traits in `with` and
  `allwith` lists declared in the current `.ndef` file, plus field types mapped in the sibling
  `backend_cpp.map`
- Diagnostics for field types that are neither declared in the `.ndef` file nor mapped in the
  sibling `backend_cpp.map`, unknown choice alternatives, and unknown traits in `with` and
  `allwith` lists
- Folding and automatic indentation for `node`, `trait`, `choice`, and `enum` blocks
- Toggle-line-comment support
- Go to Definition for node, trait, choice, and enum references in the current file—including
  traits in `with` and `allwith` lists—and for mapped field types in the sibling
  `backend_cpp.map`
- Document formatting for indentation, blank-line spacing, field colon placement, declaration
  spacing, trait-list commas, and `|` separator spacing
- Optional format-on-save support through `silwrightNdef.formatOnSave`
- Warning diagnostics for NDEF style conventions:
  - `node`, `choice`, `trait`, and `enum` definitions should use CamelCase
  - Node and trait field names should use snake_case

## Settings

- `silwrightNdef.formatter.enabled`: enables the NDEF document formatter. Defaults to `true`.
- `silwrightNdef.formatOnSave`: formats NDEF files before saving. Defaults to `false`.
- `silwrightNdef.lint.style.enabled`: enables naming-style warning diagnostics. Defaults to `true`.

## Notes

In a `.nimpl` file, use Go to Definition on the field name in an `apply` block or on the
type after the colon in an `add fields` declaration. For example, in `simple_lang.nimpl`,
`Place.base` in an `apply` block jumps to the `base` field in the sibling `simple_lang.ndef`.
An applied field declared in `add fields` jumps to that declaration in the same `.nimpl` file.

NIMPL type lookup covers declarations in the sibling `.ndef` file. Backend-map navigation is
available from NDEF field types through the sibling `backend_cpp.map`. The extension runs
without a language server.
