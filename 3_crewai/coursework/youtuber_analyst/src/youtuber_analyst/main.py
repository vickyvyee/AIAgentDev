import mimetypes
import os
import smtplib
import sys
import traceback
from email.message import EmailMessage
from pathlib import Path

from crewai import Crew, Process, Task
from dotenv import load_dotenv

from youtuber_analyst.crew import YtBenchmark

TASK_MENU = [
    ("1", "侦察对标频道与爆款视频", "discover_channels_task"),
    ("2", "拆解频道特色与爆款经验(依赖1)", "analyze_benchmarks_task"),
    ("3", "抓取并分析评论区痛点(依赖1)", "mine_comments_task"),
    ("4", "生成选题方案与脚本大纲(依赖2和3)", "generate_topics_task"),
    ("5", "邮件归档现有 output 报告", "email_archive_task"),
]

STEP_FILES = {
    "discover_channels_task": Path("output/01_channels.md"),
    "analyze_benchmarks_task": Path("output/02_benchmarks.md"),
    "mine_comments_task": Path("output/03_comments.md"),
    "generate_topics_task": Path("output/04_topic_plan.md"),
}

STEP_PURPOSES = {
    "discover_channels_task": "侦察对标频道与爆款视频，建立候选样本库。",
    "analyze_benchmarks_task": "拆解对标频道定位、内容结构与爆款规律。",
    "mine_comments_task": "抓取并归类评论区高频问题、情绪共鸣与内容空白。",
    "generate_topics_task": "整合前序洞察，输出可执行选题方案与脚本大纲。",
}

TASK_DEPENDENCIES = {
    "discover_channels_task": [],
    "analyze_benchmarks_task": ["discover_channels_task"],
    "mine_comments_task": ["discover_channels_task"],
    "generate_topics_task": [
        "discover_channels_task",
        "analyze_benchmarks_task",
        "mine_comments_task",
    ],
    "email_archive_task": [],
}

DEFAULT_INPUTS = {
    "target_audience": "50岁以上讲中文、关注退休生活与海外体验的观众",
    "my_audience": "50岁以上讲中文、关注退休生活与海外体验的观众",
    "topic": "深度旅行、文化观察与实用生活方式",
    "language": "中文（可参考英文爆款做本土化）",
}


def _flush_io() -> None:
    sys.stdout.flush()
    sys.stderr.flush()


def prompt_inputs(defaults: dict[str, str] | None = None) -> dict[str, str]:
    base = defaults or DEFAULT_INPUTS
    preset_my = "50岁以上华语受众，偏好真诚、克制、有信息密度的表达"

    print("\n请输入本次分析参数（直接回车使用默认值）：", flush=True)
    target_audience = (
        input(f"目标受众 [{base['target_audience']}]: ").strip()
        or base["target_audience"]
    )
    # 暂不单独输入 my_audience，当前直接对齐 target_audience
    # my_audience = (
    #     input(f"自有受众/表达偏好 [{preset_my}]: ").strip()
    #     or preset_my
    # )
    _ = preset_my
    my_audience = target_audience

    topic = input(f"内容主题 [{base['topic']}]: ").strip() or base["topic"]
    language = (
        input(f"输出语言 [{base['language']}]: ").strip() or base["language"]
    )

    return {
        "target_audience": target_audience,
        "my_audience": my_audience,
        "topic": topic,
        "language": language,
    }


def select_tasks(
    benchmark: YtBenchmark,
) -> tuple[list[str], list[Task], bool]:
    task_map = {
        "discover_channels_task": benchmark.discover_channels_task,
        "analyze_benchmarks_task": benchmark.analyze_benchmarks_task,
        "mine_comments_task": benchmark.mine_comments_task,
        "generate_topics_task": benchmark.generate_topics_task,
    }
    code_by_num = {num: code for num, _, code in TASK_MENU}
    valid_codes = {code for _, _, code in TASK_MENU}

    print("\n请选择要执行的任务（输入编号，逗号分隔；直接回车默认 1,2,3,4）：", flush=True)
    for num, label, _ in TASK_MENU:
        print(f"  {num}. {label}")

    raw = input("你的选择 [默认 1,2,3,4]: ").strip()
    if not raw:
        selected_codes = [
            "discover_channels_task",
            "analyze_benchmarks_task",
            "mine_comments_task",
            "generate_topics_task",
        ]
    else:
        selected_codes = []
        for part in raw.replace("，", ",").split(","):
            key = part.strip()
            if key in code_by_num:
                code = code_by_num[key]
                if code not in selected_codes:
                    selected_codes.append(code)
            elif key in valid_codes and key not in selected_codes:
                selected_codes.append(key)

    if not selected_codes:
        print("未识别到有效编号，默认执行 1,2,3,4。", flush=True)
        selected_codes = [
            "discover_channels_task",
            "analyze_benchmarks_task",
            "mine_comments_task",
            "generate_topics_task",
        ]

    include_email_task = "email_archive_task" in selected_codes
    llm_codes = [c for c in selected_codes if c in task_map]
    llm_tasks = [task_map[code]() for code in llm_codes]
    return llm_codes, llm_tasks, include_email_task


def inject_prior_outputs(
    selected_codes: list[str],
    tasks: list[Task],
    max_chars_per_file: int = 8000,
) -> None:
    """为未在本次选中的上游依赖任务，从 output/ 读取历史报告注入当前任务。"""
    selected_set = set(selected_codes)

    for code, task in zip(selected_codes, tasks):
        missing_deps = [
            dep for dep in TASK_DEPENDENCIES.get(code, []) if dep not in selected_set
        ]
        if not missing_deps:
            continue

        loaded_blocks: list[str] = []
        missing_files: list[str] = []

        for dep in missing_deps:
            path = STEP_FILES.get(dep)
            if path and path.exists():
                content = path.read_text(encoding="utf-8").strip()
                if len(content) > max_chars_per_file:
                    content = (
                        content[:max_chars_per_file]
                        + "\n...（已截断，完整版见本地文件）"
                    )
                loaded_blocks.append(
                    f"### 来自历史文件 `{path}` 的参考资料\n{content}"
                )
            else:
                missing_files.append(str(path))

        if loaded_blocks:
            task.description = (
                f"{task.description}\n\n"
                "【补充上下文：以下内容来自此前已生成的本地报告，请优先基于这些事实衔接，不要编造】\n"
                + "\n\n".join(loaded_blocks)
            )
            task.context = []
        elif missing_files:
            print(
                f"⚠️ 任务 {code} 缺少上游历史文件：{', '.join(missing_files)}，"
                "将按无历史上下文执行。",
                flush=True,
            )


def build_report_header(code: str, inputs: dict[str, str]) -> str:
    purpose = STEP_PURPOSES.get(code, "阶段性分析报告。")
    return (
        f"> 目标客群：{inputs['target_audience']}  \n"
        f"> 主题：{inputs['topic']}  \n"
        f"> 语言：{inputs['language']}  \n"
        f"> 本文目的：{purpose}\n\n"
    )


def prepend_header_if_missing(path: Path, header: str) -> None:
    if not path.exists():
        return
    content = path.read_text(encoding="utf-8").lstrip("\ufeff")
    if content.lstrip().startswith("> 目标客群："):
        return
    path.write_text(header + content, encoding="utf-8")


def collect_archive_files(out_dir: Path, generated_files: list[Path]) -> list[Path]:
    candidates = list(generated_files) if generated_files else sorted(out_dir.glob("*.md"))
    topic_plan = out_dir / "yt_topic_plan.md"
    if topic_plan.exists():
        candidates.append(topic_plan)

    unique_files: list[Path] = []
    seen_resolved: set[Path] = set()
    for p in candidates:
        if not p.exists():
            continue
        resolved = p.resolve()
        if resolved not in seen_resolved:
            seen_resolved.add(resolved)
            unique_files.append(p)
    return unique_files


def send_archive_email(files: list[Path], subject: str, body: str) -> None:
    smtp_host = os.getenv("EMAIL_SMTP_SERVER", "smtp.gmail.com")
    smtp_port = int(os.getenv("EMAIL_SMTP_PORT", "465"))
    smtp_user = os.getenv("EMAIL_ADDRESS")
    smtp_password = os.getenv("EMAIL_APP_PASSWORD")
    default_to = os.getenv("ARCHIVE_EMAIL_TO") or smtp_user

    if not smtp_user or not smtp_password:
        print("未配置 EMAIL_ADDRESS / EMAIL_APP_PASSWORD，已跳过发送邮件。", flush=True)
        return

    _flush_io()
    to_addr = (
        input(f"收件邮箱（直接回车默认 {default_to}）：").strip() or default_to
    )
    if not to_addr:
        print("未填写收件邮箱，已跳过发送。", flush=True)
        return

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = smtp_user
    msg["To"] = to_addr
    msg.set_content(body)

    attached_count = 0
    for path in files:
        if not path.exists():
            continue
        mime_type, _ = mimetypes.guess_type(path)
        maintype, subtype = (mime_type or "application/octet-stream").split("/", 1)
        msg.add_attachment(
            path.read_bytes(),
            maintype=maintype,
            subtype=subtype,
            filename=path.name,
        )
        attached_count += 1

    if attached_count == 0:
        print("没有可附加的输出文件，已跳过发送。", flush=True)
        return

    print(f"\n正在连接 SMTP {smtp_host}:{smtp_port} 发送邮件...", flush=True)
    with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=20) as server:
        server.login(smtp_user, smtp_password)
        server.send_message(msg)

    print(f"已将 {attached_count} 个输出文件发送至 {to_addr}", flush=True)


def run() -> None:
    load_dotenv()

    out_dir = Path("output")
    out_dir.mkdir(parents=True, exist_ok=True)

    inputs = dict(DEFAULT_INPUTS)

    try:
        benchmark = YtBenchmark()
        llm_codes, llm_tasks, include_email_task = select_tasks(benchmark)

        if llm_tasks:
            print("\n=== 当前默认参数 ===", flush=True)
            print(f"  目标受众 (target_audience) : {DEFAULT_INPUTS['target_audience']}")
            # print(f"  自有受众 (my_audience)     : {DEFAULT_INPUTS['my_audience']}  # 当前与 target_audience 一致")
            print(f"  内容主题 (topic)           : {DEFAULT_INPUTS['topic']}")
            print(f"  输出语言 (language)        : {DEFAULT_INPUTS['language']}")

            _flush_io()
            customize = (
                input("\n是否需要手动输入客群定位与主题参数？(y/N): ")
                .strip()
                .lower()
            )
            if customize in ("y", "yes"):
                inputs = prompt_inputs(DEFAULT_INPUTS)

        generated_files: list[Path] = []
        if llm_tasks:
            is_full_llm_run = len(llm_codes) == 4
            if not is_full_llm_run:
                inject_prior_outputs(llm_codes, llm_tasks)

            selected_agents: list = []
            seen_agents: set[int] = set()
            for task in llm_tasks:
                if task.agent is not None and id(task.agent) not in seen_agents:
                    seen_agents.add(id(task.agent))
                    selected_agents.append(task.agent)

            custom_crew = Crew(
                agents=selected_agents,
                tasks=llm_tasks,
                process=Process.sequential,
                verbose=True,
            )
            result = custom_crew.kickoff(inputs=inputs)

            for code, task_out in zip(llm_codes, result.tasks_output):
                step_path = STEP_FILES.get(code) or (out_dir / f"{code}.md")
                header = build_report_header(code, inputs)
                raw = (task_out.raw or "").lstrip("\ufeff")
                if not raw.lstrip().startswith("> 目标客群："):
                    raw = header + raw
                step_path.write_text(raw, encoding="utf-8")
                generated_files.append(step_path)

            topic_plan = out_dir / "yt_topic_plan.md"
            if topic_plan.exists():
                prepend_header_if_missing(
                    topic_plan,
                    build_report_header("generate_topics_task", inputs),
                )

            print("\n=== 完成，已生成以下文件 ===", flush=True)
            for file_path in generated_files:
                print(f"- {file_path}", flush=True)

        if include_email_task:
            archive_files = collect_archive_files(out_dir, generated_files)
            if not archive_files:
                print("output/ 下没有可归档的 .md 文件，已跳过发邮件。", flush=True)
            else:
                _flush_io()
                print("\n\033[0m===============================", flush=True)
                print("=== 待归档文件 ===", flush=True)
                for p in archive_files:
                    print(f"- {p}", flush=True)
                print("===============================", flush=True)
                _flush_io()

                confirm = (
                    input("确认发送以上文件到邮箱？(Y/n，回车默认发送): ")
                    .strip()
                    .lower()
                )
                if confirm in ("", "y", "yes"):
                    try:
                        send_archive_email(
                            files=archive_files,
                            subject=f"YouTube 对标分析与选题存档 - {inputs['topic']}",
                            body="附件为 output/ 目录下的分析报告与选题方案。",
                        )
                    except Exception as mail_err:
                        print(f"⚠️ 发送邮件失败：{mail_err}", flush=True)
    except Exception as e:
        traceback.print_exc()
        raise RuntimeError(f"An error occurred while running the crew: {e}") from e


def train() -> None:
    raise NotImplementedError("train() 未启用")


def replay() -> None:
    raise NotImplementedError("replay() 未启用")


def test() -> None:
    raise NotImplementedError("test() 未启用")