import gradio as gr
from dotenv import load_dotenv
from research_manager import ResearchManager

load_dotenv(override=True)


async def run(query: str): # run 函数响应用户的查询，然后返回进展和最终报告
    async for status_update in ResearchManager().run(query):
        yield status_update


with gr.Blocks() as ui:
    query_textbox = gr.Textbox(label="What topic would you like to research?")
    run_button = gr.Button("Run", variant="primary")
    report = gr.Markdown(label="Report")
    
    run_button.click(run, inputs=query_textbox, outputs=report) # 点击按钮时，调用run函数，输入query_textbox，输出report
    query_textbox.submit(run, inputs=query_textbox, outputs=report) # 输入框提交/回车时，触发同样的操作

ui.launch(theme=gr.themes.Default(primary_hue="sky")) # 启动UI，主题为sky

