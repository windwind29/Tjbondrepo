from graphlib import CycleError, TopologicalSorter

from .data_model import MunicipalContext, _context, _identifier, _object, _versioned, read_date
from .municipal import municipal_details, price_municipal
from .treasury import OPERATIONS as TREASURY_OPERATIONS


OPERATIONS = {
    **TREASURY_OPERATIONS,
    "muni.price": (price_municipal, ()),
    "muni.details": (municipal_details, ("muni.price",)),
}


def default_graph() -> dict:
    """Return a fresh graph containing all Treasury analytics operations."""
    return {
        "schemaVersion": 1,
        "nodes": [
            {"id": name, "operation": operation, "dependsOn": dependencies}
            for name, operation, dependencies in (
                ("pricing", "treasury.price", []),
                ("risk", "treasury.risk", ["pricing"]),
                ("invoice", "treasury.invoice", ["pricing"]),
                ("spread", "treasury.spread", ["pricing"]),
                ("priceYieldCurve", "treasury.priceYieldCurve", ["pricing"]),
                ("cashFlows", "treasury.cashFlows", []),
            )
        ],
    }


def _execution_plan(graph: dict) -> list[tuple[str, str, list[str]]]:
    nodes = _versioned(graph, "Graph").get("nodes")
    if not isinstance(nodes, list) or not nodes:
        raise ValueError("Graph requires a nonempty nodes array.")
    definitions = {}
    for value in nodes:
        node = _object(value, "Graph node")
        name = _identifier(node.get("id"), "Graph node id")
        operation = _identifier(node.get("operation"), f"Node {name} operation")
        dependencies = node.get("dependsOn", [])
        if name in definitions:
            raise ValueError(f"Duplicate node ID: {name}.")
        if operation not in OPERATIONS:
            raise ValueError(f"Unknown operation: {operation}.")
        if not isinstance(dependencies, list) or not all(isinstance(key, str) for key in dependencies):
            raise ValueError(f"Node {name} dependsOn must be an array of node IDs.")
        definitions[name] = (operation, dependencies)

    sorter = TopologicalSorter()
    for name, (_, dependencies) in definitions.items():
        missing = [key for key in dependencies if key not in definitions]
        if missing:
            raise ValueError(f"Node {name} refers to unknown node {missing[0]}.")
        sorter.add(name, *dependencies)
    try:
        ordered = list(sorter.static_order())
    except CycleError:
        raise ValueError("Graph contains a dependency cycle.") from None

    for name in ordered:
        operation, dependencies = definitions[name]
        expected = OPERATIONS[operation][1]
        actual = [definitions[key][0] for key in dependencies]
        if sorted(actual) != sorted(expected):
            raise ValueError(f"Node {name} requires dependencies of type {', '.join(expected) or 'none'}.")
    return [(name, *definitions[name]) for name in ordered]


def execute(input_document: dict, graph_document: dict) -> dict:
    """Execute an analytics graph for each position and return a JSON-ready document."""
    data = _versioned(input_document, "Input")
    config = _object(data.get("runConfig"), "runConfig")
    settlement = read_date(config.get("settlementDate"), "runConfig.settlementDate")
    market_data = _object(data.get("marketData", {}), "marketData")
    quotes = _object(market_data.get("quotes", {}), "marketData.quotes")
    benchmarks = _object(market_data.get("benchmarks", {}), "marketData.benchmarks")
    positions = data.get("positions")
    if not isinstance(positions, list) or not positions:
        raise ValueError("Input requires a nonempty positions array.")
    plan = _execution_plan(graph_document)

    results = {}
    for value in positions:
        position = _object(value, "Position")
        position_id = _identifier(position.get("positionId"), "Position positionId")
        if position_id in results:
            raise ValueError(f"Duplicate position ID: {position_id}.")
        try:
            context = _context(position, settlement, quotes.get(position_id), benchmarks.get(position_id))
            operations = {}
            node_results = {}
            for name, operation, dependencies in plan:
                if operation.startswith("muni.") != isinstance(context, MunicipalContext):
                    raise ValueError(f"{operation} does not support {position['instrumentType']}.")
                inputs = {operations[key]: node_results[key] for key in dependencies}
                node_results[name] = OPERATIONS[operation][0](context, inputs)
                operations[name] = operation
        except (ValueError, RuntimeError, ArithmeticError) as error:
            raise ValueError(f"Position {position_id}: {error}") from error
        results[position_id] = node_results
    return {"schemaVersion": 1, "results": results}
