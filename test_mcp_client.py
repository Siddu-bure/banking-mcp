"""Async MCP client test — connects to the running SSE server and exercises every tool."""
import asyncio, json
from mcp import ClientSession
from mcp.client.sse import sse_client

URL = "http://localhost:8080/sse"


def show(title, result):
    text = result.content[0].text if result.content else "<empty>"
    try:
        text = json.dumps(json.loads(text), indent=2)
    except Exception:
        pass
    print(f"\n=== {title} ===\n{text}")


async def main():
    async with sse_client(URL) as (read, write):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            print(f"Connected to: {init.serverInfo.name} v{init.serverInfo.version}")

            tools = await session.list_tools()
            print(f"\nTools exposed ({len(tools.tools)}):")
            for t in tools.tools:
                print(f"  - {t.name}: {t.description}")

            show("customer_accounts (Amit Sharma)",
                 await session.call_tool("tool_get_customer_accounts", {"customer_name": "Amit Sharma"}))
            show("account_transactions (ACC-2022-0001)",
                 await session.call_tool("tool_get_account_transactions", {"account_number": "ACC-2022-0001"}))
            show("customer_loans (Amit Sharma)",
                 await session.call_tool("tool_get_customer_loans", {"customer_name": "Amit Sharma"}))
            show("customer_cards (Priya Nair)",
                 await session.call_tool("tool_get_customer_cards", {"customer_name": "Priya Nair"}))
            show("customer_360 (Amit Sharma)",
                 await session.call_tool("tool_get_customer_360", {"customer_name": "Amit Sharma"}))
            show("not-found case",
                 await session.call_tool("tool_get_customer_accounts", {"customer_name": "Nobody"}))

            print("\n All MCP calls completed successfully.")


if __name__ == "__main__":
    asyncio.run(main())
