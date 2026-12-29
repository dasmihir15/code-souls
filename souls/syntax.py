"""Small Tree-sitter adapters for the constructs used by the composer.

Keep syntax-specific wrappers here. The music engine deals in operands, calls
and state transitions, independent of the spelling of a language or function.
"""

FUNCTIONS = {
    "function_declaration",
    "generator_function_declaration",
    "method_definition",
    "arrow_function",
    "function_expression",
    "generator_function",
    "function_item",
    "closure_expression",
    "method_declaration",
    "constructor_declaration",
    "function_definition",
    "local_function_statement",
}
LOOPS = {
    "for_in_statement",
    "for_statement",
    "while_statement",
    "do_statement",
    "for_expression",
    "while_expression",
    "loop_expression",
    "enhanced_for_statement",
    "foreach_statement",
    "for_range_loop",
    "repeat_while_statement",
}
BRANCHES = {
    "if_statement",
    "if_expression",
    "ternary_expression",
    "switch_statement",
    "match_expression",
    "try_statement",
    "catch_clause",
    "conditional_expression",
    "guard_statement",
    "switch_expression",
    "expression_switch_statement",
    "type_switch_statement",
}
ASSIGNMENTS = {
    "assignment_expression",
    "variable_declarator",
    "let_declaration",
    "short_var_declaration",
    "assignment_statement",
    "var_spec",
    "init_declarator",
    "property_declaration",
    "assignment",
}
CALLS = {"call_expression", "method_invocation", "invocation_expression"}
IGNORE = {"comment", "line_comment", "block_comment", "multiline_comment", "value_argument_label"}
IDS = {"identifier", "simple_identifier"}
NUMBERS = {
    "integer_literal",
    "number",
    "float_literal",
    "int_literal",
    "number_literal",
    "decimal_integer_literal",
    "hex_integer_literal",
    "octal_integer_literal",
    "binary_integer_literal",
    "decimal_floating_point_literal",
    "hex_floating_point_literal",
    "hex_literal",
    "oct_literal",
    "bin_literal",
    "real_literal",
}
SUBSCRIPTS = {
    "index_expression",
    "subscript_expression",
    "array_access",
    "element_access_expression",
}


def nodes(root, scope=False):
    stack = [(root, 0, None)]
    while stack:
        node, depth, loop = stack.pop()
        if node.type in IGNORE or (scope and node.type in FUNCTIONS):
            continue
        yield node, depth, loop
        if node.type in LOOPS:
            loop = node
        if node.type in LOOPS or node.type in BRANCHES:
            depth += 1
        stack.extend((child, depth, loop) for child in reversed(node.named_children))


def text(node):
    return node.text.decode() if node else ""


def field(node, *keys):
    if node:
        for key in keys:
            value = node.child_by_field_name(key)
            if value is not None:
                return value


def children(node):
    return [c for c in node.named_children if c.type not in IGNORE] if node else []


def unwrap(node):
    """Remove a grammar wrapper, never collapse a multi-value expression."""
    while node and node.type in (
        "parenthesized_expression",
        "expression_list",
        "argument",
        "value_argument",
        "directly_assignable_expression",
        "pattern",
    ):
        values = children(node)
        if len(values) != 1:
            break
        node = values[0]
    return node


def declarator(node):
    """Walk through pointers, references, and qualified C/C++ names."""
    while node and node.type not in IDS | {
        "field_identifier",
        "operator_name",
        "destructor_name",
        "operator_cast",
    }:
        node = field(node, "declarator", "name") or (
            node.named_child(0) if node.named_child_count else None
        )
    return node


def signature(fn):
    if fn.type == "function_definition":
        decl = field(fn, "declarator")
        if decl:
            return next((n for n, _, _ in nodes(decl) if n.type == "function_declarator"), fn)
    return fn


def function_name(fn):
    if fn.type == "function_definition":
        return declarator(field(signature(fn), "declarator"))
    name = field(fn, "name")
    if (
        not name
        and fn.parent
        and fn.parent.type
        in (
            "variable_declarator",
            "let_declaration",
            "pair",
            "public_field_definition",
        )
    ):
        name = field(fn.parent, "name", "pattern", "key")
    return name


def parameters(fn):
    param = field(fn, "parameter")
    if param:
        return [text(param)]
    params = field(signature(fn), "parameters")
    if not params:
        # Swift parameters are siblings of the body, and may have an external label.
        return [text(field(c, "name")) for c in fn.named_children if c.type == "parameter"]
    result = []
    for item in children(params):
        if decl := field(item, "declarator"):
            result.append(text(declarator(decl)))
        elif names := item.children_by_field_name("name"):
            # Go groups parameters of the same type.
            result.extend(text(n) for n in names)
        else:
            pattern = field(item, "pattern") or item
            result.extend(text(n) for n, _, _ in nodes(pattern) if n.type in IDS)
    return result


def receivers(fn):
    names = {"this", "self"}
    if receiver := field(fn, "receiver"):
        names.update(text(field(item, "name")) for item in children(receiver))
    parent = fn.parent
    while parent:
        if parent.type in {
            "class_declaration",
            "struct_declaration",
            "class_specifier",
            "struct_specifier",
        }:
            names.add(text(field(parent, "name")))
            break
        parent = parent.parent
    return names


def number(node):
    if not node or node.type not in NUMBERS:
        return None
    raw = text(node).replace("_", "").rstrip("uUlL")
    try:
        return int(raw, 0)
    except ValueError:
        try:
            return float(raw.rstrip("fF"))
        except ValueError:
            return None


def operator(node):
    if node.type in ("pointer_expression", "field_expression"):
        return ""
    if node.type in ("inc_statement", "dec_statement", "update_expression"):
        return next((c.type for c in node.children if c.type in ("++", "--")), "")
    return text(field(node, "operator", "op"))


def operands(node):
    return unwrap(field(node, "left", "lhs", "target")), unwrap(
        field(node, "right", "rhs", "result")
    )


def assignments(node):
    dst = unwrap(field(node, "left", "target", "name", "pattern", "declarator"))
    src = unwrap(field(node, "right", "result", "value"))
    if not src and node.type == "variable_declarator" and node.child_count >= 3:
        # C# has no field name for the initializer.
        src = unwrap(node.named_child(node.named_child_count - 1))
    if not dst or not src:
        return
    if dst.type in (
        "array_pattern",
        "tuple_expression",
        "tuple_pattern",
        "expression_list",
    ) and src.type in (
        "array",
        "tuple_expression",
        "expression_list",
    ):
        yield from zip(children(dst), children(src))
    else:
        yield dst, src


def argument_list(node):
    args = field(node, "arguments")
    if not args and node.type == "call_expression":
        # Swift uses the same node for calls and subscripts.
        suffix = next((c for c in node.named_children if c.type == "call_suffix"), None)
        args = next((c for c in children(suffix) if c.type == "value_arguments"), None)
    return args


def subscript(node):
    if node.type in SUBSCRIPTS:
        return True
    if node.type == "call_expression":
        args = argument_list(node)
        return bool(
            args and args.type == "value_arguments" and args.child(0) and args.child(0).type == "["
        )
    return False


def callee(node):
    """Return an optional receiver and method name without looking up imports."""
    if node.type == "method_invocation":
        return field(node, "object"), field(node, "name")
    fn = field(node, "function") or (node.named_child(0) if node.named_child_count else None)
    if not fn:
        return None, None
    if fn.type in IDS:
        return None, fn
    if fn.type == "template_function":
        return None, field(fn, "name")
    if fn.type == "navigation_expression":
        return field(fn, "target"), field(field(fn, "suffix"), "suffix")
    receiver = field(fn, "object", "argument", "operand", "expression", "scope")
    if receiver:
        return receiver, field(fn, "property", "field", "name")
    return None, None
