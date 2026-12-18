import asyncio

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from conftest import SCRIPT


# --- 1.1 Server-Hinweise ----------------------------------------------------

def test_instructions_name_tools_and_replaced_command(pk):
    text = pk.mcp.instructions
    assert text
    assert "check_port" in text
    assert "lsof" in text
    assert "kill_port" in text
    assert "ausdrücklich" in text


# --- 1.2 instructions beim echten Verbindungsaufbau -------------------------

def test_initialize_result_contains_instructions():
    async def initialize():
        # Start wie in Claude Code eingebunden: uv löst die PEP-723-Abhängigkeiten selbst auf.
        params = StdioServerParameters(command="uv", args=["run", str(SCRIPT)])
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                return await session.initialize()

    result = asyncio.run(asyncio.wait_for(initialize(), timeout=30))
    assert result.instructions
    assert "check_port" in result.instructions


# --- 2.1 Tool-Beschreibung von check_port -----------------------------------

def test_check_port_description_names_use_case(pk):
    tools = {tool.name: tool for tool in asyncio.run(pk.mcp.list_tools())}
    description = tools["check_port"].description

    assert description.startswith("Prüft, ob auf einem lokalen TCP-Port ein Prozess lauscht (LISTEN).")
    assert "was läuft auf Port" in description
    assert "belegt" in description
    assert "lsof" in description
