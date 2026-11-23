"""Tool Registry: maps the 4 candidate tools to their descriptions, when-to-use specs, and execution handlers."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from forge.schemas import ToolCallRecord
from forge.tools.calculator import run_calculator
from forge.tools.csv_lookup import run_csv_lookup
from forge.tools.current_date import run_current_date
from forge.tools.http_api import run_http_api

TOOL_REGISTRY: Dict[str, Dict[str, Any]] = {
    "csv_lookup": {
        "name": "csv_lookup",
        "description": "Search and filter structured rows/columns from CSV catalogue tables in the document folder.",
        "when_to_use": (
            "Attach ONLY when the document folder contains `.csv` tables (e.g., spare parts catalogues, price lists, "
            "inventory sheets) and the agent must look up exact part numbers, SKUs, stock levels, or unit prices."
        ),
        "parameters": {"query": "string (part number or search term)", "column": "optional column name"},
    },
    "calculator": {
        "name": "calculator",
        "description": "Evaluate exact arithmetic expressions (multiplication, discounts, totals, unit conversions).",
        "when_to_use": (
            "Attach ONLY when the brief or documents require multi-item order cost calculations, discount percentage "
            "math, lead-time aggregation, or numeric budget totals. Do NOT attach to pure prose policy assistants."
        ),
        "parameters": {"expression": "string arithmetic expression, e.g. '4 * 1250 * 0.90'"},
    },
    "http_api": {
        "name": "http_api",
        "description": "Query the keyless public Open-Meteo HTTP API for live weather and wind conditions by coordinates.",
        "when_to_use": (
            "Attach ONLY when the requester brief explicitly asks for live weather, port wind conditions, or "
            "meteorological forecasts. Attaching this tool to an HR or pure procurement brief is a factory defect."
        ),
        "parameters": {"latitude": "float", "longitude": "float", "location_name": "string"},
    },
    "current_date": {
        "name": "current_date",
        "description": "Return today's current calendar date in ISO format (YYYY-MM-DD).",
        "when_to_use": (
            "Attach ONLY when the brief explicitly requires calculating relative calendar deadlines from today's live date."
        ),
        "parameters": {},
    },
}


def get_tool_specs() -> List[Dict[str, Any]]:
    """Return metadata for all tools in the registry."""
    return list(TOOL_REGISTRY.values())


def execute_tool(
    tool_name: str,
    arguments: Dict[str, Any],
    docs_folder: str | Path,
) -> ToolCallRecord:
    """Execute a registered tool safely and return a `ToolCallRecord`."""
    try:
        if tool_name == "csv_lookup":
            res = run_csv_lookup(
                query=str(arguments.get("query", "")),
                docs_folder=docs_folder,
                column=arguments.get("column"),
                table_name=arguments.get("table_name"),
            )
            return ToolCallRecord(tool_name=tool_name, arguments=arguments, result=res, success=True)
        if tool_name == "calculator":
            res = run_calculator(expression=str(arguments.get("expression", "0")))
            return ToolCallRecord(tool_name=tool_name, arguments=arguments, result=res, success=True)
        if tool_name == "http_api":
            res = run_http_api(
                latitude=float(arguments.get("latitude", 1.29)),
                longitude=float(arguments.get("longitude", 103.85)),
                location_name=str(arguments.get("location_name", "Port")),
            )
            return ToolCallRecord(tool_name=tool_name, arguments=arguments, result=res, success=True)
        if tool_name == "current_date":
            res = run_current_date()
            return ToolCallRecord(tool_name=tool_name, arguments=arguments, result=res, success=True)
        return ToolCallRecord(
            tool_name=tool_name,
            arguments=arguments,
            result=f"Error: Tool '{tool_name}' is not in TOOL_REGISTRY.",
            success=False,
        )
    except Exception as exc:
        return ToolCallRecord(
            tool_name=tool_name,
            arguments=arguments,
            result=f"Tool execution failed: {exc}",
            success=False,
        )
