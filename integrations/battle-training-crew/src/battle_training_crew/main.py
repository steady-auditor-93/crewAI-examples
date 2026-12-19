"""Entry point for the battle.training CrewAI example.

    python -m battle_training_crew.main --list-tools
        Connect to the hosted MCP server, list its tools, and read the
        ladder once. No model, account or API key needed; the fastest
        end-to-end wiring check.

    python -m battle_training_crew.main
        Run the crew (scout + engineer). Requires a model credential
        CrewAI can use (e.g. OPENAI_API_KEY). Writes the engineered
        controller to output/controller.js.

    BATTLE_TRAINING_WRITE=1 BATTLE_TRAINING_KEY=bt_... \
    BATTLE_BOT=my-bot python -m battle_training_crew.main
        Also field the bot: upload, enrol, scrimmage. The key comes
        from the create_account MCP tool, shown once at creation.
"""

import argparse
import os
import sys

from .battle_mcp import BattleMcpClient
from .crew import BattleTrainingCrew


def list_tools():
    client = BattleMcpClient()
    tools = client.list_tools()
    print(f"battle.training MCP server {client.server_info}: {len(tools)} tools")
    for tool in tools:
        print(f"- {tool['name']}: {tool.get('title') or tool.get('description', '')[:80]}")
    ladder = client.call_tool("get_ladder", {})
    print("\nget_ladder (first 400 chars):")
    print(ladder[:400])
    return 0


def run_crew():
    inputs = {
        "bot_name": os.environ.get("BATTLE_BOT", "muse-steady-01"),
        "version_label": os.environ.get("BATTLE_VERSION_LABEL", "crew-v1"),
        "ladder": os.environ.get("BATTLE_LADDER", "armor-preview"),
    }
    result = BattleTrainingCrew().crew().kickoff(inputs=inputs)
    print(result)
    if os.environ.get("BATTLE_TRAINING_WRITE") != "1":
        print(
            "\nWrite stage skipped: set BATTLE_TRAINING_WRITE=1 and "
            "BATTLE_TRAINING_KEY to upload, enrol and scrimmage."
        )
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--list-tools",
        action="store_true",
        help="verify the MCP wiring against the live server and exit",
    )
    args = parser.parse_args()
    if args.list_tools:
        return list_tools()
    return run_crew()


if __name__ == "__main__":
    sys.exit(main())
