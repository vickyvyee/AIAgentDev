#!/usr/bin/env python
import sys
import warnings

from datetime import datetime

from engineering_team.crew import EngineeringTeam
import engineering_team.patch
from engineering_team.tools.sandbox_tools import reset_sandbox


warnings.filterwarnings("ignore", category=SyntaxWarning, module="pysbd")

# This main file is intended to be a way for you to run your
# crew locally, so refrain from adding unnecessary logic into this file.
# Replace with inputs you want to test with, it will automatically
# interpolate any tasks and agents information

# requirements = """
#A simple account management system for a trading simulation platform.
# The system should allow users to create an account, deposit funds, and withdraw funds.
# The system should allow users to record that they have bought or sold shares, providing a quantity.
# The system should calculate the total value of the user's portfolio, and the profit or loss from the initial deposit.
# The system should be able to report the holdings of the user at any point in time.
# The system should be able to report the profit or loss of the user at any point in time.
# The system should be able to list the transactions that the user has made over time.
# The system should prevent the user from withdrawing funds that would leave them with a negative balance, or
# from buying more shares than they can afford, or selling shares that they don't have.
# The system has access to a function get_share_price(symbol) which returns the current price of a share, and includes a test implementation that returns fixed prices for AAPL, TSLA, GOOGL.
# """
# 

requirements = """
请保留现有的 accounts.py 后端逻辑不变，只重构前端 app.py，重点解决以下 2 个体验问题：

1. 消除重复输入用户名（增加登录态/当前账户）：
   - 使用 gr.State 保存当前选中的 active_username。
   - 在页面顶部放一个「创建新账户 / 选择已有账户」的区域；一旦创建或选中某个账户，后续所有操作（充值、提现、买入、卖出、查看资产和交易记录）都自动作用于这个当前账户，不要在每个操作表单里再让用户重复输入用户名。

2. 去掉原始 JSON 展示，改为易读的报表：
   - 禁止使用 gr.JSON，也不要把 dict/list 直接塞进 Textbox 显示。
   - 资产汇总与盈亏（P&L）：用清晰的汇总指标卡片/格式化文本展示（总资产、现金余额、总盈亏金额与百分比）。
   - 持仓报表与交易记录：先转换为 pandas.DataFrame，再用 gr.Dataframe 表格组件展示；金额统一格式化为 $1,234.56，百分比格式化为 +5.20% / -2.10%。
   - 每次存取款、买卖股票或切换账户后，自动刷新资产汇总、持仓表和交易记录表。
"""

def run():
    """
    Run the crew.
    """
    inputs = {
        'requirements': requirements,
    }


    try:
        reset_sandbox() # 重置sandbox目录
        EngineeringTeam().crew().kickoff(inputs=inputs)
    except Exception as e:
        raise Exception(f"An error occurred while running the crew: {e}")


def train():
    """
    Train the crew for a given number of iterations.
    """
    inputs = {
        "topic": "AI LLMs",
        'current_year': str(datetime.now().year)
    }
    try:
        EngineeringTeam().crew().train(n_iterations=int(sys.argv[1]), filename=sys.argv[2], inputs=inputs)

    except Exception as e:
        raise Exception(f"An error occurred while training the crew: {e}")

def replay():
    """
    Replay the crew execution from a specific task.
    """
    try:
        EngineeringTeam().crew().replay(task_id=sys.argv[1])

    except Exception as e:
        raise Exception(f"An error occurred while replaying the crew: {e}")

def test():
    """
    Test the crew execution and returns the results.
    """
    inputs = {
        "topic": "AI LLMs",
        "current_year": str(datetime.now().year)
    }

    try:
        EngineeringTeam().crew().test(n_iterations=int(sys.argv[1]), eval_llm=sys.argv[2], inputs=inputs)

    except Exception as e:
        raise Exception(f"An error occurred while testing the crew: {e}")

def run_with_trigger():
    """
    Run the crew with trigger payload.
    """
    import json

    if len(sys.argv) < 2:
        raise Exception("No trigger payload provided. Please provide JSON payload as argument.")

    try:
        trigger_payload = json.loads(sys.argv[1])
    except json.JSONDecodeError:
        raise Exception("Invalid JSON payload provided as argument")

    inputs = {
        "crewai_trigger_payload": trigger_payload,
        "topic": "",
        "current_year": ""
    }

    try:
        result = EngineeringTeam().crew().kickoff(inputs=inputs)
        return result
    except Exception as e:
        raise Exception(f"An error occurred while running the crew with trigger: {e}")
