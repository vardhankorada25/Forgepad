"""Optional local MCP server. Only exposes ranked filenames and Python symbols."""
import argparse
from forgepad.core import Project, clean
from forgepad.index import ranked


def lookup(root, query):
    if not query.strip() or len(query) > 100:
        raise ValueError("Search for a short identifier")
    project = Project(root)
    try:
        return [clean(f"{name}  {symbols}")[:350] for _, name, symbols, _ in ranked(project, query)]
    finally:
        project.db.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--allow-symbols", action="store_true", required=True)
    args = parser.parse_args()
    from mcp.server.fastmcp import FastMCP
    server = FastMCP("Forgepad local symbols")

    @server.tool()
    def search_symbols(query: str) -> list[str]:
        """Search names and definitions in the selected trusted local workspace."""
        return lookup(args.root, query)

    server.run(transport="stdio")


if __name__ == "__main__":
    main()
