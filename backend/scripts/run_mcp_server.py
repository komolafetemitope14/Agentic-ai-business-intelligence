from pathlib import Path

import pandas as pd

from backend.app.services.mcp.server import (
    build_mcp_server,
)


PROJECT_ROOT = Path(
    __file__
).resolve().parents[2]


def main() -> None:
    """Start a local demonstration MCP server."""

    dataset_path = (
        PROJECT_ROOT
        / "data"
        / "samples"
        / "sales.csv"
    )

    dataframe = pd.read_csv(
        dataset_path
    )

    server = build_mcp_server(
        dataset_id="sample-sales",
        dataframe=dataframe,
        allow_external_ai=False,
        allow_knowledge=False,
    )

    server.run(
        transport="stdio"
    )


if __name__ == "__main__":

    main()
