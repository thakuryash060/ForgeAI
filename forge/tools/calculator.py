"""Tool 2: calculator — Safe AST-evaluated mathematical expression calculator."""

from __future__ import annotations

import ast
import operator

MAX_EXPONENT = 12
MAX_BASE_FOR_POW = 1e6


def _safe_pow(base: float, exp: float) -> float:
    if abs(exp) > MAX_EXPONENT:
        raise ValueError(f"Exponent {exp} exceeds maximum allowed magnitude ({MAX_EXPONENT}).")
    if abs(base) > MAX_BASE_FOR_POW and abs(exp) > 2:
        raise ValueError(f"Base {base} is too large for exponentiation.")
    return float(operator.pow(base, exp))


_ALLOWED_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: _safe_pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _eval_ast_node(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_ast_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_OPERATORS:
        left = _eval_ast_node(node.left)
        right = _eval_ast_node(node.right)
        return float(_ALLOWED_OPERATORS[type(node.op)](left, right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_OPERATORS:
        operand = _eval_ast_node(node.operand)
        return float(_ALLOWED_OPERATORS[type(node.op)](operand))
    raise ValueError(f"Unsupported arithmetic expression node: {type(node).__name__}")


def run_calculator(expression: str) -> str:
    """Safely evaluate an arithmetic expression such as '4 * 1250 * 0.92'."""
    cleaned = expression.strip().replace("$", "").replace(",", "")
    try:
        parsed = ast.parse(cleaned, mode="eval")
        val = _eval_ast_node(parsed)
        if val.is_integer():
            return f"{int(val)}"
        return f"{round(val, 2):.2f}"
    except Exception as exc:
        return f"calculator error evaluating '{expression}': {exc}"
