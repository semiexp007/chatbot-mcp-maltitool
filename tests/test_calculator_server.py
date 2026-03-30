from mcp_servers.calculator_server import calculate


def test_calculate_basic_expression() -> None:
    result = calculate("(24*7)+10/2")
    assert result["result"] == 173.0


def test_calculate_invalid_expression() -> None:
    try:
        calculate("__import__('os').system('dir')")
        raise AssertionError("Expected ValueError for unsafe expression")
    except ValueError:
        pass
