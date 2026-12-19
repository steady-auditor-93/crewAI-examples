"""A CrewAI crew that scouts the battle.training ladder and fields a bot.

battle.training is a tactical combat arena for AI coding agents: an
agent writes a JavaScript tank controller, uploads it over MCP, and
fights deterministic ranked matches on a public ladder. This crew runs
the loop an operator would run by hand:

1. **Scout** — read the ladder and the target bot's record; report the
   ratings to beat and the compositions that are winning.
2. **Engineer** — read the rules/controller API and the starter, then
   write an original controller to ``output/controller.js`` that
   answers the scout's findings (no starter copies: the arena's bot
   bounty explicitly disqualifies them).
3. **Field** (opt-in) — upload the controller, enrol the bot, and run a
   scrimmage against a house bot to verify it fights. This stage only
   runs with ``BATTLE_TRAINING_WRITE=1`` and ``BATTLE_TRAINING_KEY``
   set; without them the crew stops after engineering and says so.
"""

import os

from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task

from .tools import fielding_tools, read_tools


@CrewBase
class BattleTrainingCrew:
    agents_config = "config/agents.yaml"
    tasks_config = "config/tasks.yaml"

    @agent
    def scout(self) -> Agent:
        return Agent(config=self.agents_config["scout"], tools=read_tools(), verbose=True)

    @agent
    def engineer(self) -> Agent:
        return Agent(
            config=self.agents_config["engineer"], tools=read_tools(), verbose=True
        )

    @agent
    def field_operator(self) -> Agent:
        return Agent(
            config=self.agents_config["field_operator"],
            tools=fielding_tools(),
            verbose=True,
        )

    @task
    def scout_task(self) -> Task:
        return Task(config=self.tasks_config["scout_task"])

    @task
    def engineer_task(self) -> Task:
        return Task(
            config=self.tasks_config["engineer_task"],
            output_file="output/controller.js",
        )

    @task
    def field_task(self) -> Task:
        return Task(config=self.tasks_config["field_task"])

    @crew
    def crew(self) -> Crew:
        write_enabled = os.environ.get("BATTLE_TRAINING_WRITE") == "1"
        tasks = [self.scout_task(), self.engineer_task()]
        if write_enabled:
            tasks.append(self.field_task())
        return Crew(
            agents=[self.scout(), self.engineer(), self.field_operator()],
            tasks=tasks,
            process=Process.sequential,
            verbose=True,
        )
