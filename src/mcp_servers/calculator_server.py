from __future__ import annotations

import ast
import operator
from typing import Any

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("calculator")

OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _eval_expr(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and type(node.op) in OPS:
        return OPS[type(node.op)](_eval_expr(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        left = _eval_expr(node.left)
        right = _eval_expr(node.right)
        return OPS[type(node.op)](left, right)
    raise ValueError("Unsupported expression")


@mcp.tool()
def calculate(expression: str) -> dict[str, Any]:
    """Safely evaluate arithmetic expression, e.g. (24*7)+10/2."""
    parsed = ast.parse(expression, mode="eval")
    result = _eval_expr(parsed.body)
    return {"expression": expression, "result": result}


if __name__ == "__main__":
    mcp.run()
