import os
from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task

from crewai_tools import (
    ApifyActorsTool,
    SerperDevTool,
    YoutubeChannelSearchTool,
    YoutubeVideoSearchTool,
)


def _build_optional_yt_comments_tool():
    """仅在配置了 APIFY_API_TOKEN 且开启开关时创建 YouTube 评论抓取工具。"""
    apify_token = os.getenv("APIFY_TOKEN") or os.getenv("APIFY_API_TOKEN")
    if apify_token and os.getenv("ENABLE_APIFY_YT", "false").lower() == "true":
        actor_name = os.getenv("APIFY_YT_COMMENTS_ACTOR", "streamers/youtube-comments-scraper")
        return ApifyActorsTool(actor_name=actor_name)
    return None


@CrewBase
class YtBenchmark:
    """YouTube 对标博主调研、爆款拆解与选题生成 Crew。"""

    agents_config = "config/agents.yaml"
    tasks_config = "config/tasks.yaml"

    def __init__(self) -> None:
        self.search_tool = SerperDevTool()
        self.yt_channel_tool = YoutubeChannelSearchTool()
        self.yt_video_tool = YoutubeVideoSearchTool()
        self.yt_comments_tool = _build_optional_yt_comments_tool()

    @agent
    def yt_scout(self) -> Agent:
        return Agent(
            config=self.agents_config["yt_scout"],
            tools=[self.search_tool],
            verbose=True,
        )

    @agent
    def yt_channel_analyst(self) -> Agent:
        return Agent(
            config=self.agents_config["yt_channel_analyst"],
            tools=[self.yt_channel_tool, self.yt_video_tool],
            verbose=True,
        )

    @agent
    def yt_audience_miner(self) -> Agent:
        tools = [self.yt_comments_tool] if self.yt_comments_tool is not None else []
        return Agent(
            config=self.agents_config["yt_audience_miner"],
            tools=tools,
            verbose=True,
        )

    @agent
    def yt_strategist(self) -> Agent:
        return Agent(
            config=self.agents_config["yt_strategist"],
            verbose=True,
        )

    @task
    def discover_channels_task(self) -> Task:
        return Task(
            config=self.tasks_config["discover_channels_task"],
            output_file="output/01_channels.md",
        )

    @task
    def analyze_benchmarks_task(self) -> Task:
        return Task(
            config=self.tasks_config["analyze_benchmarks_task"],
            context=[self.discover_channels_task()],
            output_file="output/02_benchmarks.md",
        )

    @task
    def mine_comments_task(self) -> Task:
        return Task(
            config=self.tasks_config["mine_comments_task"],
            context=[self.discover_channels_task()],
            output_file="output/03_comments.md",
        )

    @task
    def generate_topics_task(self) -> Task:
        return Task(
            config=self.tasks_config["generate_topics_task"],
            context=[
                self.discover_channels_task(),
                self.analyze_benchmarks_task(),
                self.mine_comments_task(),
            ],
            output_file="output/04_topic_plan.md",
        )

    @crew
    def crew(self) -> Crew:
        return Crew(
            agents=self.agents,
            tasks=self.tasks,
            process=Process.sequential,
            verbose=True,
        )