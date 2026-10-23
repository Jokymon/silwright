"""Parsers for node definitions, implementation definitions, and backend mappings."""

from pathlib import Path

from lark import Lark, Token, Transformer, v_args
from lark.exceptions import UnexpectedInput

from silwright.diagnostics import DiagnosticError, ErrorCode, SourceLocation
from silwright.model import (
    Choice,
    CppBackendConfig,
    Definition,
    Enum,
    Field,
    FieldReference,
    Implementation,
    ImplementationField,
    Module,
    Node,
    ParsedDefinitionFile,
    PolicyApplication,
    Trait,
    TypeMapping,
)

_NDEF_GRAMMAR = r"""
    start: _NL* module_decl _NL+ definition*
    module_decl: "module" NAME

    ?definition: node_def | trait_def | choice_def | enum_def
    node_def: "node" NAME trait_list? _NL+ field* "end" _NL+
    trait_def: "trait" NAME _NL+ field* "end" _NL+
    trait_list: "with" NAME ("," NAME)*
    field: NAME ":" FIXED? (STAR | OPTIONAL)? NAME _NL+
    choice_def: "choice" NAME all_trait_list? _NL+ choice_option_list _NL+ "end" _NL+
    all_trait_list: "allwith" NAME ("," NAME)*
    enum_def: "enum" NAME _NL+ flexible_option_list _NL+ "end" _NL+
    choice_option_list: flexible_option_list
    flexible_option_list: NAME (_CHOICE_SEPARATOR NAME)*

    NAME: /[A-Za-z_][A-Za-z0-9_]*/
    STAR: "*"
    OPTIONAL: "?"
    FIXED.2: "fixed"
    _CHOICE_SEPARATOR.2: /\|[ \t]*(?:\r?\n[ \t]*)?|\r?\n[ \t]*\|[ \t]*(?:\r?\n[ \t]*)?/
    _NL: /\r?\n/
    %import common.WS_INLINE
    %ignore WS_INLINE
    %ignore /(?m:^[ \t]*\/\/[^\r\n]*(?:\r?\n|$))/
    %ignore /\/\/[^\r\n]*/
"""

_NIMPL_GRAMMAR = r"""
    start: _NL* implementation_decl _NL section*
    implementation_decl: "implementation" "for" NAME
    ?section: _NL | add_fields | policy_application
    add_fields: "add" "fields" _NL (added_field | _NL)+ "end" _NL+
    added_field: NAME "." NAME ":" FIXED? (STAR | OPTIONAL)? NAME _NL+
    policy_application: "apply" POLICY ("," POLICY)* "for" _NL (field_reference | _NL)+ "end" _NL+
    field_reference: NAME "." NAME _NL+

    NAME: /[A-Za-z_][A-Za-z0-9_]*/
    POLICY: /[A-Za-z_][A-Za-z0-9_]*:[A-Za-z_][A-Za-z0-9_]*/
    STAR: "*"
    OPTIONAL: "?"
    FIXED.2: "fixed"
    _NL: /\r?\n/
    %import common.WS_INLINE
    %ignore WS_INLINE
    %ignore /(?m:^[ \t]*\/\/[^\r\n]*(?:\r?\n|$))/
    %ignore /\/\/[^\r\n]*/
"""

_MAP_GRAMMAR = r"""
    start: _NL* entry*
    ?entry: include | mapping
    include: "@include" INCLUDE _NL+
    mapping: NAME ":" CPP_TYPE _NL+

    NAME: /[A-Za-z_][A-Za-z0-9_]*/
    INCLUDE: /<[^>\r\n]+>|"[^"\r\n]+"/
    CPP_TYPE: /[^\r\n#]+/
    _NL: /\r?\n/
    %import common.WS_INLINE
    %ignore WS_INLINE
    %ignore /#[^\r\n]*/
"""

_NDEF_PARSER = Lark(_NDEF_GRAMMAR, parser="lalr", propagate_positions=True)
_NIMPL_PARSER = Lark(_NIMPL_GRAMMAR, parser="lalr", propagate_positions=True)
_MAP_PARSER = Lark(_MAP_GRAMMAR, parser="lalr", propagate_positions=True)


class ParseError(DiagnosticError):
    """Raised when source text cannot be parsed."""


def _location(path: Path | None, token: Token) -> SourceLocation:
    return SourceLocation(path, token.line or 1, token.column or 1)


def _text(token: Token) -> str:
    return str(token)


@v_args(inline=True)
class _NodeTransformer(Transformer[Token, object]):
    def __init__(self, path: Path | None = None) -> None:
        super().__init__()
        self._path = path

    def module_decl(self, name: Token) -> tuple[str, SourceLocation]:
        return (_text(name), _location(self._path, name))

    def field(self, name: Token, *type_parts: Token) -> Field:
        type_name = _text(type_parts[-1])
        modifiers = {part.type for part in type_parts[:-1]}
        return Field(
            name=_text(name),
            type_name=type_name,
            multiple="STAR" in modifiers,
            optional="OPTIONAL" in modifiers,
            fixed="FIXED" in modifiers,
            location=_location(self._path, name),
            type_location=_location(self._path, type_parts[-1]),
        )

    def trait_list(self, *names: Token) -> tuple[str, ...]:
        return tuple(map(_text, names))

    def all_trait_list(self, *names: Token) -> tuple[str, ...]:
        return tuple(map(_text, names))

    def node_def(self, name: Token, *parts: Field | tuple[str, ...]) -> Node:
        traits = next((part for part in parts if isinstance(part, tuple)), ())
        fields = tuple(part for part in parts if isinstance(part, Field))
        return Node(
            name=_text(name),
            fields=fields,
            traits=traits,
            location=_location(self._path, name),
        )

    def trait_def(self, name: Token, *fields: Field) -> Trait:
        return Trait(name=_text(name), fields=tuple(fields), location=_location(self._path, name))

    def flexible_option_list(self, *names: Token) -> tuple[str, ...]:
        return tuple(map(_text, names))

    def choice_option_list(self, names: tuple[str, ...]) -> tuple[str, ...]:
        return names

    def choice_def(self, name: Token, *parts: tuple[str, ...]) -> Choice:
        if len(parts) == 1:
            traits: tuple[str, ...] = ()
            alternatives = parts[0]
        else:
            traits, alternatives = parts
        return Choice(
            name=_text(name),
            alternatives=alternatives,
            all_traits=traits,
            location=_location(self._path, name),
        )

    def enum_def(self, name: Token, values: tuple[str, ...]) -> Enum:
        return Enum(name=_text(name), values=values, location=_location(self._path, name))

    def start(
        self, module_data: tuple[str, SourceLocation], *definitions: Definition
    ) -> Module:
        module_name, location = module_data
        return Module(name=module_name, definitions=tuple(definitions), location=location)


@v_args(inline=True)
class _ImplementationTransformer(Transformer[Token, object]):
    def __init__(self, path: Path | None = None) -> None:
        super().__init__()
        self._path = path

    def implementation_decl(self, name: Token) -> tuple[str, SourceLocation]:
        return (_text(name), _location(self._path, name))

    def added_field(
        self, owner: Token, name: Token, *type_parts: Token
    ) -> ImplementationField:
        type_name = type_parts[-1]
        modifiers = {part.type for part in type_parts[:-1]}
        location = _location(self._path, owner)
        return ImplementationField(
            owner_name=_text(owner),
            field=Field(
                name=_text(name),
                type_name=_text(type_name),
                multiple="STAR" in modifiers,
                optional="OPTIONAL" in modifiers,
                transient=True,
                fixed="FIXED" in modifiers,
                traversal_skip=True,
                location=_location(self._path, name),
                type_location=_location(self._path, type_name),
            ),
            location=location,
        )

    def add_fields(self, *fields: ImplementationField) -> tuple[ImplementationField, ...]:
        return fields

    def field_reference(self, owner: Token, name: Token) -> FieldReference:
        return FieldReference(
            owner_name=_text(owner),
            field_name=_text(name),
            location=_location(self._path, owner),
        )

    def policy_application(
        self, *parts: Token | FieldReference
    ) -> PolicyApplication:
        policies = tuple(_text(part) for part in parts if isinstance(part, Token))
        fields = tuple(part for part in parts if isinstance(part, FieldReference))
        return PolicyApplication(policies=policies, fields=fields)

    def start(
        self,
        module_data: tuple[str, SourceLocation],
        *sections: tuple[ImplementationField, ...] | PolicyApplication,
    ) -> Implementation:
        module_name, location = module_data
        added_fields = tuple(
            field
            for section in sections
            if isinstance(section, tuple)
            for field in section
        )
        policy_applications = tuple(
            section for section in sections if isinstance(section, PolicyApplication)
        )
        return Implementation(
            module_name=module_name,
            added_fields=added_fields,
            policy_applications=policy_applications,
            location=location,
        )


@v_args(inline=True)
class _MappingTransformer(Transformer[Token, object]):
    def __init__(self, path: Path | None = None) -> None:
        super().__init__()
        self._path = path

    def include(self, spelling: Token) -> str:
        return _text(spelling)

    def mapping(self, source_type: Token, cpp_type: Token) -> TypeMapping:
        return TypeMapping(
            source_type=_text(source_type),
            cpp_type=_text(cpp_type).strip(),
            location=_location(self._path, source_type),
        )

    def start(self, *entries: TypeMapping | str) -> CppBackendConfig:
        return CppBackendConfig(
            type_mappings=tuple(entry for entry in entries if isinstance(entry, TypeMapping)),
            includes=tuple(entry for entry in entries if isinstance(entry, str)),
        )


def parse_definitions(source: str, path: Path | None = None) -> Module:
    """Parse the contents of one .ndef file."""
    result = _NodeTransformer(path).transform(_NDEF_PARSER.parse(_terminated(source)))
    assert isinstance(result, Module)
    return result


def parse_implementation(source: str, path: Path | None = None) -> Implementation:
    """Parse the contents of one .nimpl file."""
    result = _ImplementationTransformer(path).transform(
        _NIMPL_PARSER.parse(_terminated(source))
    )
    assert isinstance(result, Implementation)
    return result


def parse_type_mappings(source: str) -> tuple[TypeMapping, ...]:
    """Parse the contents of one .map file."""
    return parse_cpp_backend_config(source).type_mappings


def parse_cpp_backend_config(
    source: str, path: Path | None = None
) -> CppBackendConfig:
    """Parse mappings and include directives from backend_cpp.map content."""
    result = _MappingTransformer(path).transform(_MAP_PARSER.parse(_terminated(source)))
    assert isinstance(result, CppBackendConfig)
    return result


def parse_definition_file(path: Path) -> ParsedDefinitionFile:
    """Parse a .ndef file, its optional sibling .nimpl, and its backend map."""
    if path.suffix != ".ndef":
        raise ValueError(f"definition file must use the .ndef suffix: {path}")

    mapping_path = path.parent / "backend_cpp.map"
    implementation_path = path.with_suffix(".nimpl")
    definition_source = path.read_text(encoding="utf-8")
    try:
        module = parse_definitions(definition_source, path)
    except UnexpectedInput as error:
        raise _parse_error(path, definition_source, error) from error

    mapping_source = mapping_path.read_text(encoding="utf-8")
    try:
        backend = parse_cpp_backend_config(mapping_source, mapping_path)
    except UnexpectedInput as error:
        raise _parse_error(mapping_path, mapping_source, error) from error
    implementation = None
    if implementation_path.exists():
        implementation_source = implementation_path.read_text(encoding="utf-8")
        try:
            implementation = parse_implementation(
                implementation_source, implementation_path
            )
        except UnexpectedInput as error:
            raise _parse_error(
                implementation_path, implementation_source, error
            ) from error
    return ParsedDefinitionFile(
        module=module,
        type_mappings=backend.type_mappings,
        backend_includes=backend.includes,
        implementation=implementation,
    )


def _terminated(source: str) -> str:
    """Normalize the grammar's line-oriented input terminator."""
    return source if source.endswith(("\n", "\r")) else f"{source}\n"


def _parse_error(path: Path, source: str, error: UnexpectedInput) -> ParseError:
    line = error.line if error.line is not None else 1
    column = error.column if error.column is not None else 1
    return ParseError(
        ErrorCode.SYNTAX_ERROR,
        "invalid syntax",
        SourceLocation(path, line, column),
        context=error.get_context(source),
    )
