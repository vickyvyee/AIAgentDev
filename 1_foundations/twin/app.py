from openai import OpenAI
from context import TWIN_SYSTEM_PROMPT #从context.py中导入TWIN_SYSTEM_PROMPT
from tools import tools, handle_tool_calls #从tools.py中导入tools和handle_tool_calls
from styles import CSS, JS, EXAMPLES #从styles.py中导入CSS, JS和EXAMPLES
from dotenv import load_dotenv
import gradio as gr

load_dotenv(override=True)

MODEL_NAME = "gpt-5.4-mini"

openai = OpenAI()

system = [{"role": "system", "content": TWIN_SYSTEM_PROMPT}] #用list传递字典类型组合参数。Role可以是system，user，tool，assistant


def chat(message, history):
    messages = system + history + [{"role": "user", "content": message}]
    response = openai.chat.completions.create(model=MODEL_NAME, messages=messages, tools=tools)
    while response.choices[0].finish_reason == "tool_calls":
        message = response.choices[0].message
        tool_calls = message.tool_calls
        results = handle_tool_calls(tool_calls)
        messages.append(message)
        messages.extend(results)
        response = openai.chat.completions.create(model=MODEL_NAME, messages=messages, tools=tools)
    return response.choices[0].message.content


if __name__ == "__main__": # 主函数，用于启动Gradio应用
    gr.ChatInterface(
        chat, # 聊天函数，用于处理用户输入和生成回复
        examples=EXAMPLES, # 示例问题，用于显示在聊天界面中，提示用户可以问这些问题
        cache_examples=False, # 是否缓存示例问题，用于提高聊天性能
        title="Digital Twin", # 聊天界面标题
        description="Talk to my AI twin about my career", # 聊天界面描述
        chatbot=gr.Chatbot(show_label=False), # 聊天界面，用于显示聊天记录
    ).launch(css=CSS, js=JS, theme=gr.themes.Base()) # 启动Gradio应用，用于显示聊天界面，用CSS/JS设置样式，使用Base主题
