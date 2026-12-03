import re

import pytest

from silwright import (
    Choice,
    Enum,
    Field,
    FieldReference,
    Implementation,
    ImplementationField,
    Module,
    Node,
    ParsedDefinitionFile,
    PolicyApplication,
    SemanticError,
    Trait,
    TypeMapping,
    analyze,
    generate_cpp,
    generate_dump_cpp,
    generate_visitor_cpp,
)


def test_analysis_builds_shared_generator_metadata() -> None:
    parsed = ParsedDefinitionFile(
        Module(
            "syntax",
            (
                Trait("Location", (Field("location", "index"),)),
                Node("Leaf", (Field("value", "number"),)),
                Choice("Expr", ("Leaf", "Branch")),
                Node(
                    "Branch",
                    (Field("child", "Expr"),),
                    traits=("Location",),
                ),
            ),
        ),
        (TypeMapping("index", "std::size_t"), TypeMapping("number", "long")),
    )

    validated = analyze(parsed)

    assert tuple(validated.declarations) == ("Location", "Leaf", "Expr", "Branch")
    assert validated.mappings == {"index": "std::size_t", "number": "long"}
    assert validated.node_fields["Branch"] == (
        Field("location", "index"),
        Field("child", "Expr"),
    )
    assert tuple(item.name for item in validated.ordered_choices) == ("Expr",)
    assert validated.repeated_pointer_choices == ()
    assert {"Expr", "Leaf", "Branch"} <= validated.visitable_names


def test_analysis_applies_implementation_fields_and_policies() -> None:
    parsed = ParsedDefinitionFile(
        Module(
            "syntax",
            (
                Node("Child"),
                Node("Parent", (Field("child", "Child"),)),
            ),
        ),
        (TypeMapping("scope", "scope_type"),),
        implementation=Implementation(
            "syntax",
            (
                ImplementationField(
                    "Parent",
                    Field(
                        "scope",
                        "scope",
                        transient=True,
                        traversal_skip=True,
                    ),
                ),
            ),
            (
                PolicyApplication(
                    ("storage:value", "traversal:skip"),
                    (FieldReference("Parent", "child"),),
                ),
            ),
        ),
    )

    validated = analyze(parsed)

    parent = validated.declarations["Parent"]
    assert isinstance(parent, Node)
    assert parent.fields == (
        Field("child", "Child", by_value=True, traversal_skip=True),
        Field("scope", "scope", transient=True, traversal_skip=True),
    )
    header = generate_cpp(validated, "syntax.hpp").header
    assert "child child;" in header
    assert "scope_type scope;" in header


@pytest.mark.parametrize(
    ("implementation", "message"),
    (
        (
            Implementation("other"),
            "implementation targets module 'other', but the NDEF module is 'syntax'",
        ),
        (
            Implementation(
                "syntax",
                policy_applications=(
                    PolicyApplication(
                        ("storage:unknown",),
                        (FieldReference("Parent", "child"),),
                    ),
                ),
            ),
            "unknown implementation policy 'storage:unknown'",
        ),
        (
            Implementation(
                "syntax",
                policy_applications=(
                    PolicyApplication(
                        ("storage:value",),
                        (FieldReference("Parent", "missing"),),
                    ),
                ),
            ),
            "unknown implementation field Parent.missing",
        ),
        (
            Implementation(
                "syntax",
                policy_applications=(
                    PolicyApplication(
                        ("storage:value",),
                        (FieldReference("Missing", "child"),),
                    ),
                ),
            ),
            "unknown implementation field owner 'Missing'",
        ),
    ),
)
def test_analysis_rejects_invalid_implementation(
    implementation: Implementation, message: str
) -> None:
    parsed = ParsedDefinitionFile(
        Module(
            "syntax",
            (Node("Child"), Node("Parent", (Field("child", "Child"),))),
        ),
        (),
        implementation=implementation,
    )

    with pytest.raises(SemanticError, match=re.escape(message)):
        analyze(parsed)


def test_value_storage_currently_requires_skipped_traversal() -> None:
    parsed = ParsedDefinitionFile(
        Module(
            "syntax",
            (Node("Child"), Node("Parent", (Field("child", "Child"),))),
        ),
        (),
        implementation=Implementation(
            "syntax",
            policy_applications=(
                PolicyApplication(
                    ("storage:value",),
                    (FieldReference("Parent", "child"),),
                ),
            ),
        ),
    )

    with pytest.raises(
        SemanticError,
        match="value field 'child' in Parent must currently use the traversal:skip policy",
    ):
        analyze(parsed)


def test_analysis_applies_weak_storage_to_added_backlink() -> None:
    parsed = ParsedDefinitionFile(
        Module("syntax", (Node("Child"), Node("Parent"))),
        (),
        implementation=Implementation(
            "syntax",
            (
                ImplementationField(
                    "Child",
                    Field(
                        "parent",
                        "Parent",
                        transient=True,
                        traversal_skip=True,
                    ),
                ),
            ),
            (
                PolicyApplication(
                    ("storage:weak",),
                    (FieldReference("Child", "parent"),),
                ),
            ),
        ),
    )

    validated = analyze(parsed)

    child = validated.declarations["Child"]
    assert isinstance(child, Node)
    assert child.fields == (
        Field(
            "parent",
            "Parent",
            transient=True,
            traversal_skip=True,
            weak_pointer=True,
        ),
    )
    assert "parent* parent = nullptr;" in generate_cpp(
        validated, "syntax.hpp"
    ).header


@pytest.mark.parametrize(
    ("field", "policies", "message"),
    (
        (
            Field("child", "Child"),
            ("storage:weak",),
            "weak field 'child' in Parent must currently use the traversal:skip policy",
        ),
        (
            Field("value", "number", traversal_skip=True),
            ("storage:weak",),
            "weak field 'value' in Parent must reference a node or choice",
        ),
        (
            Field("child", "Child", traversal_skip=True),
            ("storage:value", "storage:weak"),
            "field 'child' in Parent cannot use both storage:value and storage:weak",
        ),
    ),
)
def test_analysis_rejects_invalid_weak_storage(
    field: Field, policies: tuple[str, ...], message: str
) -> None:
    mappings = (TypeMapping("number", "long"),) if field.type_name == "number" else ()
    parsed = ParsedDefinitionFile(
        Module("syntax", (Node("Child"), Node("Parent", (field,)))),
        mappings,
        implementation=Implementation(
            "syntax",
            policy_applications=(
                PolicyApplication(policies, (FieldReference("Parent", field.name),)),
            ),
        ),
    )

    with pytest.raises(SemanticError, match=re.escape(message)):
        analyze(parsed)


def test_all_generators_accept_one_validated_model() -> None:
    validated = analyze(
        ParsedDefinitionFile(Module("syntax", (Node("Leaf"),)), ())
    )

    assert "struct leaf" in generate_cpp(validated, "syntax.hpp").header
    assert "const leaf&" in generate_dump_cpp(
        validated, "syntax.hpp", "syntax_dump.hpp", "syntax_dump.ipp"
    ).header
    assert "void visit(leaf&" in generate_visitor_cpp(
        validated, "syntax.hpp", "syntax_visitor.hpp"
    ).header


def test_choice_allwith_traits_apply_transitively_and_are_deduplicated() -> None:
    parsed = ParsedDefinitionFile(
        Module(
            "syntax",
            (
                Trait("Location", (Field("location", "index"),)),
                Trait("Attributes", (Field("attributes", "index"),)),
                Node("Leaf", traits=("Location",)),
                Node("Other"),
                Choice("Atom", ("Leaf", "Other"), all_traits=("Location",)),
                Choice(
                    "Expr",
                    ("Atom",),
                    all_traits=("Location", "Attributes", "Attributes"),
                ),
            ),
        ),
        (TypeMapping("index", "std::size_t"),),
    )

    validated = analyze(parsed)

    assert validated.node_traits == {
        "Leaf": ("Location", "Attributes"),
        "Other": ("Location", "Attributes"),
    }
    header = generate_cpp(validated, "syntax.hpp").header
    assert "struct leaf : public location, public attributes" in header
    assert "struct other : public location, public attributes" in header


def test_nested_choice_does_not_create_another_direct_node_membership() -> None:
    parsed = ParsedDefinitionFile(
        Module(
            "syntax",
            (
                Node("Leaf"),
                Choice("Inner", ("Leaf",)),
                Choice("Outer", ("Inner",)),
            ),
        ),
        (),
    )

    validated = analyze(parsed)

    assert tuple(choice.name for choice in validated.ordered_choices) == (
        "Inner",
        "Outer",
    )


@pytest.mark.parametrize(
    ("parsed", "message"),
    (
        (
            ParsedDefinitionFile(Module("bad", (Node("Same"), Node("Same"))), ()),
            "duplicate definition: Same",
        ),
        (
            ParsedDefinitionFile(
                Module("bad", (Node("Item", (Field("field", "Missing"),)),)), ()
            ),
            "unknown field type 'Missing' in Item",
        ),
        (
            ParsedDefinitionFile(Module("bad", (Choice("Item", ("Missing",)),)), ()),
            "unknown choice alternative 'Missing' in Item",
        ),
        (
            ParsedDefinitionFile(
                Module("bad", (Node("Item"),)),
                (TypeMapping("number", "long"), TypeMapping("number", "int")),
            ),
            "duplicate C++ backend mapping: number",
        ),
        (
            ParsedDefinitionFile(Module("bad", (Enum("Op", ("Add", "Add")),)), ()),
            "duplicate enum entry 'Add' in Op",
        ),
        (
            ParsedDefinitionFile(
                Module("bad", (Node("Leaf"), Choice("Item", ("Leaf", "Leaf")))), ()
            ),
            "duplicate choice alternative 'Leaf' in Item",
        ),
        (
            ParsedDefinitionFile(
                Module(
                    "bad",
                    (
                        Node("Leaf"),
                        Choice("First", ("Leaf",)),
                        Choice("Second", ("Leaf",)),
                    ),
                ),
                (),
            ),
            "node 'Leaf' is a member of multiple choices ('First' and 'Second')",
        ),
        (
            ParsedDefinitionFile(
                Module(
                    "bad",
                    (
                        Node(
                            "Item",
                            (Field("values", "number", multiple=True, optional=True),),
                        ),
                    ),
                ),
                (TypeMapping("number", "long"),),
            ),
            "field 'values' in Item cannot be multiple and optional",
        ),
        (
            ParsedDefinitionFile(
                Module("bad", (Node("Item", (Field("value", "number", fixed=True),)),)),
                (TypeMapping("number", "long"),),
            ),
            "field 'value' in Item cannot be fixed without being multiple",
        ),
        (
            ParsedDefinitionFile(Module("bad-name", (Node("Item"),)), ()),
            "module generates invalid C++ identifier 'bad-name'",
        ),
        (
            ParsedDefinitionFile(Module("bad", (Node("Class"),)), ()),
            "definition 'Class' generates reserved C++ keyword 'class'",
        ),
        (
            ParsedDefinitionFile(
                Module("bad", (Node("HTTPServer"), Node("HttpServer"))), ()
            ),
            "C++ name collision: 'HTTPServer' and 'HttpServer' both generate 'http_server'",
        ),
        (
            ParsedDefinitionFile(
                Module("bad", (Enum("Op", ("Add",)), Node("OpT"))), ()
            ),
            "C++ name collision: 'Op' and 'OpT' both generate 'op_t'",
        ),
        (
            ParsedDefinitionFile(
                Module(
                    "bad",
                    (
                        Node("Leaf"),
                        Choice("Expr", ("Leaf",)),
                        Node("ExprList"),
                        Node("Block", (Field("body", "Expr", multiple=True),)),
                    ),
                ),
                (),
            ),
            "generated list alias for 'Expr' conflicts with 'ExprList' as 'expr_list'",
        ),
        (
            ParsedDefinitionFile(
                Module(
                    "bad",
                    (
                        Node("Child"),
                        Trait(
                            "Metadata",
                            (Field("child", "Child", by_value=True),),
                        ),
                    ),
                ),
                (),
            ),
            "trait field 'child' in Metadata cannot contain a node or choice by value",
        ),
        (
            ParsedDefinitionFile(
                Module("bad", (Node("Item", traits=("Missing",)),)), ()
            ),
            "unknown trait 'Missing' on Item",
        ),
        (
            ParsedDefinitionFile(
                Module("bad", (Node("Base"), Node("Item", traits=("Base",)))), ()
            ),
            "'Base' on Item is not a trait",
        ),
        (
            ParsedDefinitionFile(
                Module("bad", (Node("Item", (Field("class", "number"),)),)),
                (TypeMapping("number", "long"),),
            ),
            "field 'class' in Item generates reserved C++ keyword 'class'",
        ),
        (
            ParsedDefinitionFile(Module("namespace", (Node("Item"),)), ()),
            "module generates reserved C++ keyword 'namespace'",
        ),
    ),
)
def test_analysis_rejects_invalid_models(
    parsed: ParsedDefinitionFile, message: str
) -> None:
    with pytest.raises(SemanticError, match=re.escape(message)):
        analyze(parsed)


def test_choice_allwith_rejects_unknown_and_non_trait_names() -> None:
    with pytest.raises(SemanticError, match="unknown trait 'Missing' on Expr"):
        analyze(
            ParsedDefinitionFile(
                Module("bad", (Node("Leaf"), Choice("Expr", ("Leaf",), ("Missing",)))),
                (),
            )
        )

    with pytest.raises(SemanticError, match="'Leaf' on Expr is not a trait"):
        analyze(
            ParsedDefinitionFile(
                Module("bad", (Node("Leaf"), Choice("Expr", ("Leaf",), ("Leaf",)))),
                (),
            )
        )


def test_choice_allwith_participates_in_field_collision_validation() -> None:
    with pytest.raises(SemanticError, match="duplicate field 'location' in Leaf"):
        analyze(
            ParsedDefinitionFile(
                Module(
                    "bad",
                    (
                        Trait("Location", (Field("location", "index"),)),
                        Node("Leaf", (Field("location", "index"),)),
                        Choice("Expr", ("Leaf",), ("Location",)),
                    ),
                ),
                (TypeMapping("index", "int"),),
            )
        )
