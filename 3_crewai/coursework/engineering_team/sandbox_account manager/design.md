# 设计说明：重构 `app.py` 前端，保留 `accounts.py` 后端逻辑不变

## 目标

在**不修改 `accounts.py` 后端业务逻辑**的前提下，仅重构 `app.py` 前端，解决以下两个体验问题：

1. **消除重复输入用户名**
   - 使用 `gr.State` 保存当前选中的 `active_username`
   - 页面顶部增加「创建新账户 / 选择已有账户」区域
   - 一旦创建或选中账户，后续所有操作都自动作用于该当前账户
   - 充值、提现、买入、卖出、查看资产、查看交易记录不再要求用户重复输入用户名

2. **去掉原始 JSON 展示，改为易读报表**
   - 禁止使用 `gr.JSON`
   - 禁止把 `dict/list` 直接塞进 `Textbox`
   - 资产汇总与盈亏：使用格式化文本/指标卡片展示
   - 持仓报表与交易记录：先转换为 `pandas.DataFrame`，再用 `gr.Dataframe` 展示
   - 金额统一格式化为 `$1,234.56`
   - 百分比统一格式化为 `+5.20%` / `-2.10%`
   - 每次存取款、买卖股票或切换账户后，自动刷新资产汇总、持仓表和交易记录表

---

# 文件分工

由于所有文件都在同一目录下，建议采用以下文件结构：

- `accounts.py`
  - **保持现有后端逻辑不变**
  - 如当前已有函数，前端按现有函数签名适配调用

- `app.py`
  - Gradio 前端 Blocks 应用
  - 账户选择/创建区域
  - 操作表单
  - 汇总报表、持仓表、交易记录表
  - 事件联动与自动刷新

- `test_accounts.py`
  - 后端单元测试
  - 验证 `accounts.py` 的现有行为不变
  - 验证前端依赖的返回结构/字段可被正确消费

---

# Gradio 6 API 约束与指导（前端必须遵守）

以下为前端工程师必须遵守的 Gradio 6 约定：

## 1) 使用 `gr.Blocks()`
推荐使用 `Blocks` 进行复杂布局，而不是 `Interface`。

## 2) 使用 `gr.State`
- `gr.State(...)` 用于会话级状态
- 适合保存当前账户名 `active_username`
- 在同一浏览器会话中跨多个交互保持状态

### 示例模式
- 输入：`[selected_username, active_username_state]`
- 输出：`[active_username_state, ...other_outputs]`

## 3) 使用事件链 `change` / `click` / `submit`
- 账户选择建议用 `Dropdown.change(...)`
- 创建账户建议用 `Button.click(...)`
- 存取款/交易建议用 `Button.click(...)`
- 输入框回车可用 `Textbox.submit(...)`，但不是必须

## 4) 返回多个输出时可用“按组件映射的字典”
Gradio 6 支持返回字典，键为输出组件对象本身。适用于只更新部分输出的场景。

但为了前端可读性和可维护性，建议：
- 简单场景直接返回按输出顺序排列的 tuple/list
- 复杂场景可返回 dict 更新部分组件

## 5) `gr.Dataframe` 用于展示表格
- 不要用 `gr.JSON`
- 不要把 `dict/list` 直接塞进 `Textbox`
- 持仓和交易记录应转成 `pandas.DataFrame`
- `gr.Dataframe` 显示时建议非交互模式：
  - `interactive=False`
- 如果需要样式，可传 `pandas.Styler`
- 若只展示数据，不编辑，`interactive=False` 更合适

## 6) 资产汇总建议用 `gr.Markdown`
Gradio 6 中，汇总指标最适合通过 `gr.Markdown` 或多个 `gr.Markdown` 组件展示，避免原始 JSON。

---

# 后端不变前提下的适配原则

`accounts.py` 逻辑保持不变，因此前端只能做“适配层”：

- 前端负责管理当前账户名
- 前端负责把当前账户名传给后端函数
- 前端负责将后端返回的原始结构整理成可视化报表
- 前端负责触发刷新，不改动业务规则

如果后端当前函数签名已经支持 `username` 作为第一个参数，则前端直接复用；
如果某些函数返回的是原始 `dict/list`，则前端需要在本地进行格式化和结构化转换。

---

# 建议的模块职责

## 1) `accounts.py`（后端，保持不变）

### 职责
- 创建账户
- 查询账户是否存在
- 处理充值/提现
- 处理买入/卖出
- 获取资产信息
- 获取持仓信息
- 获取交易记录

### 预期可被前端调用的函数签名
> 以下仅为设计签名，具体实现以现有 `accounts.py` 为准，不要求改动逻辑。

```python
def create_account(username: str) -> object
def deposit(username: str, amount: float) -> object
def withdraw(username: str, amount: float) -> object
def buy_stock(username: str, symbol: str, quantity: int, price: float | None = None) -> object
def sell_stock(username: str, symbol: str, quantity: int, price: float | None = None) -> object
def get_asset_summary(username: str) -> object
def get_positions(username: str) -> object
def get_transactions(username: str) -> object
def list_accounts() -> list[str]
```

> 如果现有函数名不同，前端应通过适配层封装，不修改业务逻辑。

---

## 2) `app.py`（前端，重点重构）

### 职责拆分
1. 构建页面布局
2. 管理 `active_username` 会话状态
3. 实现账户选择/创建
4. 实现充值、提现、买入、卖出表单
5. 调用后端函数并接收返回值
6. 将后端结果整理为报表显示
7. 在每次账户变化或资金/交易变化时自动刷新

---

# 前端设计详情

## 页面布局建议

### 顶部区域：账户控制栏
包含：
- 新建账户输入框 `username_input`
- 创建按钮 `create_account_btn`
- 已有账户下拉选择 `account_dropdown`
- 当前账户展示 `active_account_md`

目标：
- 用户可以创建新账户
- 用户可以切换已有账户
- 一旦选择/创建成功，更新 `gr.State(active_username)`

---

### 中部区域：操作区
采用 Tabs 或 Cards 分区：

- `充值`
- `提现`
- `买入`
- `卖出`

每个表单只需要与交易相关的输入项，不再输入用户名。

#### 示例字段
- 充值：金额
- 提现：金额
- 买入：股票代码、数量、价格（如后端需要）
- 卖出：股票代码、数量、价格（如后端需要）

---

### 下部区域：报表区
分为三部分：

1. **资产汇总**
   - 总资产
   - 现金余额
   - 总盈亏金额
   - 总盈亏百分比

2. **持仓报表**
   - `gr.Dataframe` 展示
   - 格式化金额与百分比

3. **交易记录**
   - `gr.Dataframe` 展示
   - 格式化金额与百分比

---

# 前端内部函数设计

以下函数建议全部放在 `app.py` 中，作为前端适配层和 UI 事件处理层。

---

## A. 账户状态管理

### 1) 初始化账户列表
```python
def load_account_options() -> list[str]
```

#### 职责
- 从后端获取已有账户列表
- 返回给下拉框使用

#### 输出
- `list[str]`

---

### 2) 设置当前账户
```python
def set_active_account(username: str) -> tuple[str, str]
```

#### 职责
- 将选中的用户名写入 `gr.State`
- 返回当前账户展示文本
- 触发刷新

#### 返回
- 更新后的 `active_username`
- 当前账户展示 Markdown 文本

---

### 3) 创建账户并设为当前账户
```python
def create_and_activate_account(username: str) -> tuple[str, str, list[str]]
```

#### 职责
- 调用后端创建账户
- 成功后将其设为 `active_username`
- 刷新账户下拉选项
- 更新当前账户展示

#### 返回
- `active_username`
- 当前账户 Markdown
- 账户列表选项

---

## B. 后端动作调用封装

### 4) 充值
```python
def handle_deposit(amount: float, active_username: str) -> object
```

#### 职责
- 读取当前账户
- 调用后端充值
- 返回操作结果或统一刷新所需数据

---

### 5) 提现
```python
def handle_withdraw(amount: float, active_username: str) -> object
```

---

### 6) 买入
```python
def handle_buy(symbol: str, quantity: int, price: float | None, active_username: str) -> object
```

---

### 7) 卖出
```python
def handle_sell(symbol: str, quantity: int, price: float | None, active_username: str) -> object
```

---

## C. 报表刷新

### 8) 获取并整理资产报表
```python
def build_summary_view(active_username: str) -> str
```

#### 职责
- 调用后端获取资产信息
- 提取：
  - 总资产
  - 现金余额
  - 总盈亏金额
  - 总盈亏百分比
- 格式化为 Markdown 文本

#### 输出
- Markdown 字符串，适合 `gr.Markdown`

---

### 9) 获取并整理持仓表
```python
def build_positions_table(active_username: str):
```

#### 职责
- 调用后端获取持仓数据
- 转换为 `pandas.DataFrame`
- 格式化金额/百分比
- 返回给 `gr.Dataframe`

#### 输出建议
- `pd.DataFrame` 或 `pd.Styler`

#### 建议列
- `symbol`
- `quantity`
- `avg_cost`
- `market_price`
- `market_value`
- `unrealized_pnl`
- `unrealized_pnl_pct`

---

### 10) 获取并整理交易记录表
```python
def build_transactions_table(active_username: str):
```

#### 职责
- 调用后端获取交易记录
- 转换为 `pandas.DataFrame`
- 格式化金额/百分比
- 返回给 `gr.Dataframe`

---

### 11) 刷新所有报表
```python
def refresh_dashboard(active_username: str) -> tuple[str, object, object]
```

#### 职责
- 统一刷新：
  - 汇总 Markdown
  - 持仓表
  - 交易记录表

#### 返回
- 汇总文本
- 持仓表数据
- 交易记录表数据

---

# 统一格式化工具函数

这些工具函数用于避免在 UI 里出现原始数字。

## 1) 金额格式化
```python
def format_currency(value: float | int | None) -> str
```

### 规则
- `1234.56` -> `$1,234.56`
- `-98.7` -> `-$98.70`
- 空值 -> `-`

---

## 2) 百分比格式化
```python
def format_percent(value: float | int | None) -> str
```

### 规则
- `0.052` 或 `5.2` 的输入需统一约定
- 推荐内部统一为“小数比例”，即 `0.052` 表示 `5.2%`
- 输出：
  - `0.052` -> `+5.20%`
  - `-0.021` -> `-2.10%`
- 空值 -> `-`

---

## 3) 原始后端结果解析
```python
def normalize_asset_summary(raw: object) -> dict[str, float | str]
def normalize_positions(raw: object) -> "pd.DataFrame"
def normalize_transactions(raw: object) -> "pd.DataFrame"
```

### 职责
- 将后端可能返回的 `dict/list/object` 统一转换成前端所需的结构
- 兼容现有后端返回格式差异
- 保证 UI 输出稳定

---

# 资产汇总展示设计

## 建议展示格式
使用 `gr.Markdown` 显示为简洁报表，例如：

- 总资产：`$123,456.78`
- 现金余额：`$12,345.67`
- 总盈亏：`+$1,234.56 (+1.01%)`

## 对应函数
```python
def render_summary_markdown(summary: dict[str, float | str]) -> str
```

### 输出约定
- 使用标题和列表或表格式 Markdown
- 保持易读、简洁、对齐清晰

---

# 持仓报表设计

## 数据源
持仓数据应先转成 `pandas.DataFrame`，不直接展示原始 list/dict。

## 建议字段
- `证券代码`
- `数量`
- `平均成本`
- `最新价格`
- `市值`
- `浮动盈亏`
- `浮动盈亏率`

## 格式化建议
- 金额列统一转成 `$1,234.56`
- 比例列统一转成 `+5.20%` / `-2.10%`

## 对应函数
```python
def render_positions_dataframe(raw_positions: object):
    ...
```

---

# 交易记录报表设计

## 数据源
交易记录同样先整理成 `pandas.DataFrame`。

## 建议字段
- `时间`
- `类型`
- `证券代码`
- `数量`
- `成交价`
- `成交额`
- `账户余额变化`
- `备注`

## 格式化建议
- 金额列统一格式化
- 保留时间可读性
- 不展示 raw JSON

## 对应函数
```python
def render_transactions_dataframe(raw_transactions: object):
    ...
```

---

# Gradio 事件联动设计

## 1) 创建账户
```python
create_account_btn.click(
    fn=create_and_activate_account,
    inputs=[username_input],
    outputs=[active_username_state, active_account_md, account_dropdown]
)
```

### 行为
- 创建成功后立即激活
- 更新下拉列表
- 刷新所有报表

---

## 2) 切换账户
```python
account_dropdown.change(
    fn=set_active_account,
    inputs=[account_dropdown],
    outputs=[active_username_state, active_account_md]
)
```

### 行为
- 更新当前账户
- 自动刷新资产、持仓、交易记录

---

## 3) 充值/提现/买入/卖出
每个动作建议完成后：
- 返回操作提示
- 触发刷新报表

示意：

```python
deposit_btn.click(
    fn=handle_deposit,
    inputs=[deposit_amount, active_username_state],
    outputs=[status_md]
).then(
    fn=refresh_dashboard,
    inputs=[active_username_state],
    outputs=[summary_md, positions_df, transactions_df]
)
```

同理适用于提现、买入、卖出。

---

# 推荐的 `app.py` 组件设计

## 状态组件
```python
active_username_state = gr.State("")
```

## 顶部账户控制组件
```python
username_input = gr.Textbox(label="新账户名")
create_account_btn = gr.Button("创建新账户")
account_dropdown = gr.Dropdown(choices=[], label="选择已有账户")
active_account_md = gr.Markdown()
```

## 操作区组件
### 充值
```python
deposit_amount = gr.Number(label="充值金额", precision=2)
deposit_btn = gr.Button("充值")
deposit_status_md = gr.Markdown()
```

### 提现
```python
withdraw_amount = gr.Number(label="提现金额", precision=2)
withdraw_btn = gr.Button("提现")
withdraw_status_md = gr.Markdown()
```

### 买入
```python
buy_symbol = gr.Textbox(label="股票代码")
buy_quantity = gr.Number(label="数量", precision=0)
buy_price = gr.Number(label="价格（可选）", precision=2)
buy_btn = gr.Button("买入")
buy_status_md = gr.Markdown()
```

### 卖出
```python
sell_symbol = gr.Textbox(label="股票代码")
sell_quantity = gr.Number(label="数量", precision=0)
sell_price = gr.Number(label="价格（可选）", precision=2)
sell_btn = gr.Button("卖出")
sell_status_md = gr.Markdown()
```

## 报表区组件
### 汇总
```python
summary_md = gr.Markdown()
```

### 持仓
```python
positions_df = gr.Dataframe(interactive=False)
```

### 交易记录
```python
transactions_df = gr.Dataframe(interactive=False)
```

---

# 初始化流程

## 页面加载时
建议在 `app.py` 中提供初始化函数：

```python
def initialize_dashboard() -> tuple[str, object, object, list[str], str]:
```

### 行为
- 加载账户列表
- 如果已有账户，默认选中第一个
- 初始化 `active_username`
- 构建汇总/持仓/交易记录初始视图

### 返回
- 当前账户
- 汇总 Markdown
- 持仓表
- 交易记录表
- 账户下拉 options
- 当前账户展示文本

---

# 错误处理设计

## 统一错误提示函数
```python
def render_error(message: str) -> str
```

### 使用场景
- 未选择账户
- 输入为空
- 金额非法
- 股票代码为空
- 数量非法
- 后端返回失败

### 推荐展示方式
- `gr.Markdown` 显示红色或醒目提示
- 不建议把错误塞进 `Textbox`

---

# 后端单元测试设计：`test_accounts.py`

## 测试目标

测试后端逻辑不被前端重构破坏，重点验证：

1. 创建账户
2. 重复账户名处理
3. 充值/提现
4. 买入/卖出
5. 资产汇总结构
6. 持仓结构
7. 交易记录结构
8. 关键边界条件

---

## 建议测试函数签名

```python
def test_create_account_success() -> None
def test_create_account_duplicate() -> None
def test_deposit_updates_balance() -> None
def test_withdraw_reduces_balance() -> None
def test_buy_stock_records_position_and_transaction() -> None
def test_sell_stock_updates_position_and_transaction() -> None
def test_get_asset_summary_schema() -> None
def test_get_positions_schema() -> None
def test_get_transactions_schema() -> None
def test_invalid_withdraw_fails() -> None
```

---

## 测试原则

- 只测试后端 `accounts.py`
- 不测试 Gradio UI 本身
- 若后端已有持久化机制，测试前后应清理状态或使用隔离账户名
- 如后端返回字典，验证关键字段存在
- 如后端返回对象，验证可序列化字段和数值语义

---

# 交付给三位工程师的任务拆分

## backend_engineer
### 任务
- 保持 `accounts.py` 逻辑不变
- 如当前后端函数命名与前端设计不一致，可补充轻量适配函数，但不得改变业务规则
- 保证以下能力可被前端消费：
  - 创建/选择账户
  - 充值/提现
  - 买入/卖出
  - 查询资产、持仓、交易记录
  - 列出账户列表

### 交付物
- `accounts.py`（如需最小改动，仅限兼容性修复）
- 保证接口稳定、返回结构清晰

---

## frontend_engineer
### 任务
- 仅重构 `app.py`
- 使用 `gr.State` 保存 `active_username`
- 顶部添加账户创建/选择区域
- 去掉所有重复用户名输入
- 去掉 `gr.JSON`
- 把持仓和交易记录转成 `pandas.DataFrame`
- 资产汇总改为 Markdown 指标展示
- 实现自动刷新联动

### 必须遵守的 Gradio 6 规则
- 使用 `gr.Blocks`
- 使用 `gr.State`
- `gr.Dataframe(interactive=False)`
- 用 `change/click/submit` 绑定事件
- 不要展示原始 JSON
- 不要将 `dict/list` 直接塞入 `Textbox`

### 交付物
- `app.py`

---

## test_engineer
### 任务
- 编写 `accounts.py` 的单元测试
- 验证后端业务逻辑无回归
- 覆盖正常流程和异常流程

### 交付物
- `test_accounts.py`

---

# 验收标准

系统完成后应满足以下条件：

1. 用户无需在每个操作表单中重复输入用户名
2. 页面顶部可以创建或切换账户
3. 创建/切换账户后，当前账户状态立即生效
4. 充值/提现/买入/卖出只作用于当前账户
5. 资产汇总以易读 Markdown 显示，不出现 JSON
6. 持仓和交易记录以 `gr.Dataframe` 表格展示
7. 金额、百分比格式统一且可读
8. 每次交易或账户切换后，报表自动刷新
9. `accounts.py` 后端逻辑保持不变
10. 后端单元测试覆盖核心功能并可执行

---

# 建议的最终函数清单汇总

## `app.py`
```python
def load_account_options() -> list[str]
def set_active_account(username: str) -> tuple[str, str]
def create_and_activate_account(username: str) -> tuple[str, str, list[str]]
def handle_deposit(amount: float, active_username: str) -> object
def handle_withdraw(amount: float, active_username: str) -> object
def handle_buy(symbol: str, quantity: int, price: float | None, active_username: str) -> object
def handle_sell(symbol: str, quantity: int, price: float | None, active_username: str) -> object
def normalize_asset_summary(raw: object) -> dict[str, float | str]
def normalize_positions(raw: object) -> "pd.DataFrame"
def normalize_transactions(raw: object) -> "pd.DataFrame"
def format_currency(value: float | int | None) -> str
def format_percent(value: float | int | None) -> str
def render_summary_markdown(summary: dict[str, float | str]) -> str
def build_summary_view(active_username: str) -> str
def build_positions_table(active_username: str)
def build_transactions_table(active_username: str)
def refresh_dashboard(active_username: str) -> tuple[str, object, object]
def initialize_dashboard() -> tuple[str, object, object, list[str], str]
def render_error(message: str) -> str
```

## `test_accounts.py`
```python
def test_create_account_success() -> None
def test_create_account_duplicate() -> None
def test_deposit_updates_balance() -> None
def test_withdraw_reduces_balance() -> None
def test_buy_stock_records_position_and_transaction() -> None
def test_sell_stock_updates_position_and_transaction() -> None
def test_get_asset_summary_schema() -> None
def test_get_positions_schema() -> None
def test_get_transactions_schema() -> None
def test_invalid_withdraw_fails() -> None
```

---

# 结论

本次重构的核心是：**用 `gr.State` 抽象“当前账户”，并将所有显示层从原始 JSON 改造成可读报表**。  
在不改动 `accounts.py` 后端核心逻辑的前提下，仅通过 `app.py` 的 UI 与适配层重构，即可消除重复用户名输入问题，并让资产、持仓、交易记录更符合用户的实际使用习惯。