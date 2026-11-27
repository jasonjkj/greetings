# greetings — 通用定时投递引擎

## 1. 定位

**Host-agnostic scheduled-delivery engine**：一个与宿主零耦合的「定时投递引擎」
（Pure stdlib，Python >= 3.10）。四件套：

- **注册表（registry）** — 原子（atom）声明式清单，内置 + 外置用户原子合并，同 id 覆盖。
- **原子协议（atom protocol）** — 每个投递单元是一个 `build(ctx) -> dict | None` handler；
  时点用 `schedule`（精确）/ `window`（区间，含端点、跨零点）声明。
- **池子 DSL（pool DSL）** — `类别[-小类]|内容` 行（兼容旧 `时段|类别|内容`），
  按时段过滤 → 去重 → 加权随机挑选。
- **渲染管线（render pipeline）** — 类别格式化注册表 + 信息包 + 收尾，统一输出契约
  （≤1800 UTF-8 字节 + `[MIRROR_SESSION:1]` 标记）。

引擎**不 import 宿主**：所有宿主能力（活跃守卫 / 情绪 / 待办 / 抽签 / LLM / 生图 / 体检）经
`greetings.slots.Slots` 注入；所有数据路径经环境变量 `GREET_HOME`。机制进仓、内容与宿主全部外置。

## 2. 安装

```bash
# 本地开发（editable）
pip install -e ".[dev]"           # 开发模式（仅 pytest）
pip install -e ".[lunar,dev]"     # 附带可选 lunar-python
```

按 git tag 锁定版本（不发 PyPI）：

```bash
pip install "greetings @ git+https://github.com/jasonjkj/greetings.git@v0.1.2"
```

要求 Python >= 3.10，纯 stdlib，**无运行时依赖**；可选依赖仅 `lunar-python`（黄历）、
dev 仅 `pytest`。安装后 console 脚本 `greetings` 绑定 `greetings.engine:main`
（`python -m greetings` 等价）。

## 3. 用法 / CLI

```bash
# 跑一次定时投递（按 delivery 配置分派：体检/早安/信息包/睡前待办/晚安/池子问候）
python -m greetings --cron
# 指定时刻投递（ISO8601；测试/补投用，不改变缺省时点）
python -m greetings --cron --now 2026-10-14T08:30
# 指定外置配置（缺省读 $GREET_HOME/references/pool-config.json，再回落包内副本）
python -m greetings --cron --config /path/to/pool-config.json
# 喂料：跑 provider 更新池子动态区 + 当日快照 + reset 去重
python -m greetings --update
# 直投：按注册表投一个原子（未命中/禁用 → 静默 0）
python -m greetings --deliver <atom_id>
# 列出注册表已注册原子（id / handler / on-off）
python -m greetings --list-atoms
# 安装后可简写：
greetings --cron
```

最小示例：

```bash
# 空数据根下跑真入口（fail-soft：无输出也算通过，退出码恒 0）
GREET_HOME=/tmp/greet-demo python -m greetings --list-atoms
GREET_HOME=/tmp/greet-demo python -m greetings --cron --now 2026-10-15T08:30   # 早安包
GREET_HOME=/tmp/greet-demo python -m greetings --update                        # 喂料
```

| 参数 | 行为 |
| --- | --- |
| `--cron` | 定时投递一次：按 `delivery` 配置分派（体检/早安/信息包/睡前待办/晚安/池子问候） |
| `--now <ISO8601>` | 覆盖"当前时刻"（缺省 `datetime.now()`；只影响本次路由，不改配置缺省时点） |
| `--config <path>` | 指定外置 `pool-config.json`（缺省 `$GREET_HOME/references/pool-config.json`，无则包内副本） |
| `--update` | 喂料：provider 更新 `pool.txt` 动态区 + `data/snapshots/<date>.json` + reset used |
| `--deliver <id>` | 直投：按注册表投一个原子（未启用/未命中 → 静默 0） |
| `--list-atoms` | 打印注册表原子（id/handler/on-off） |
| （无参数 / `--help`） | 打印帮助，返回 0 |

投递输出为待投递文本（UTF-8，单条 ≤1800 字节），末尾带 `[MIRROR_SESSION:1]`
标记（投递层消费并剥离，写回会话上下文）。

## 4. API / 模块参考

### 4.1 模块地图

| 模块 | 职责 |
| --- | --- |
| `greetings.engine` | CLI 入口 + 时段路由（`main`，console script 目标） |
| `greetings.atoms` | 原子协议：`load_registry` 合并 / `resolve_handler` 解析 / `due_atoms` 到期查询 |
| `greetings.pool` | 池子 DSL：`parse_line` / `current_slot` / 去重 / `pick` 加权挑选 |
| `greetings.render` | 格式化注册表 `FORMATTERS` + 信息包 + `compose_ending` + `truncate_utf8` |
| `greetings.slots` | 宿主注入槽 `Slots`（15 个 callable 字段）+ `default_slots()` |
| `greetings.config` | `delivery`/`chances`/`counts` 内置默认 + 逐键合并 + `OWNED_IDS` |
| `greetings.paths` | `GREET_HOME` 路径解析（`pool_path`/`config_path`/`used_path`/`registry_path`） |
| `greetings.state` | 原子落盘：`write_json_atomic` / `write_text_atomic`（同目录 tmp + `os.replace`） |
| `greetings.net` | `http_get`（stdlib urllib；失败/超时/非 200 → None） |
| `greetings.llm` | OpenAI 兼容客户端 + `auto_polish_slots`（默认不启用） |
| `greetings.templates` | 文案模板外置 + 键级深合并 |
| `greetings.todo` | `todo.md` 解析（供 morning / evening_todo） |
| `greetings.builtins.*` | 7 个内置原子 |
| `greetings.providers.*` | 内容 provider（`fetch` / `pool_lines` 双出口） |

### 4.2 宿主注入槽 `Slots`（完整字段契约）

引擎**唯一**的宿主耦合面收敛到 `greetings.slots.Slots`（dataclass，字段全部为 callable）。
引擎只认这 15 个字段；宿主用 `slots.default_slots()` 取缺省实现后覆写需要的字段。
字段名即对外契约，增删改名会静默破坏宿主接线。

| 字段 | 类型（签名） | 语义 | `default_slots()` 缺省 | 宿主覆写 |
| --- | --- | --- | --- | --- |
| `mood_prefix` | `() -> str` | 情绪前缀（emoji 独立行） | `""` | ✅ |
| `mood_tail` | `() -> str` | 心情询问尾巴（`chances.mood_tail` 概率） | 内置轮换文案 | 复用包内 |
| `poem_tail` | `() -> str` | 每日一诗尾巴（`chances.poem_tail`，按季节） | 内置诗池 | 复用包内 |
| `ending` | `() -> list[str]` | 早安能力菜单（游标防重取 3 条） | 内置菜单 | 复用包内 |
| `scenario_invite` | `() -> tuple[str, bool]` | 扮演邀约（`chances.invite` 概率）→ `(text, hit)` | `("", False)` | ✅ |
| `llm_polish` | `(str) -> str` | LLM 润色（事实/信息类跳过） | 回退原文（恒等） | ✅ |
| `llm_generate` | `(list[dict]) -> str \| None` | LLM 生成（收尾起话题） | `None` | 复用包内 |
| `should_send` | `(now, atom_id) -> bool` | 此刻能否投递（活跃/忙碌守卫；返回 False = 不能） | `True` | ✅ |
| `divination_roll` | `() -> dict \| None` | 抽签 → `{"ok":true,"sign":...}` / `None` | `None` | ✅ |
| `profession_rec` | `(tags: list[str], top_n: int) -> list[str]` | 节日扮演引导行（→ 推荐列表） | `[]` | ✅ |
| `todo_items` | `() -> list[dict]` | 待办 `[{"prio","id","text"}]`（morning/evening_todo 用） | 读 `data/todo.md` | ✅ |
| `nickname` | `() -> str` | 昵称（早安祝福称呼） | 读 `data/profile.json` | ✅ |
| `mood_state` | `() -> dict` | 情绪状态 `{"mood","emoji"}`（晚安锚点） | 读 `data/mood.json`，否则中性 | ✅ |
| `cron_health` | `() -> list` | 各 cron 健康探测结果（体检原子用） | `[]` | ✅ |
| `morning_image` | `() -> str \| None` | 早安生图文案（命中 `chances.morning_image` 时整条替换） | `None` | ✅ |

- **`default_slots(rng=None, chances=None)`**：`rng` 缺省全局 `random`（测试可注入定种子）；
  `chances` 缺省 = 内置概率（`mood_tail`/`poem_tail` 0.2）。`engine` 会把配置的 `chances` 传入。
- **消费方分工**：`pool_send` 由引擎消费，`morning_image` 由 `morning` 原子消费，
  `invite` 由宿主 `scenario_invite` 自持。
- **全程 fail-soft**：任一槽抛异常都不炸 cron；默认槽 = 中性行为。宿主仅需把
  `should_send` / `scenario_invite` / `mood_*` / `todo_items` 等接回宿主数据即恢复定制体感。
- **`Slots()` 裸构造缺省** 全是中性（`mood_prefix→""`、`llm_polish→恒等`、
  `scenario_invite→("",False)`、`should_send→True` …）；`default_slots()` 在此之上给
  `mood_tail`/`poem_tail`/`ending`/`todo_items`/`nickname`/`mood_state` 装配了读文件/轮换实现。

### 4.3 Provider 接口（内容源）

凡走 `--update` 喂料链路的内容源实现**双出口**：

- `fetch(ctx) -> 结构化数据` — 结构化数据（如 `weather.fetch` → `{temp,code,wind,uv}`）。
- `pool_lines(ctx) -> list[str]` — 产出池子行 `类别[-小类]|内容`。

例外按实现记：`calendar` 用 `fetch_events(ctx)` / `today_festival(ctx)`（另有 `pool_lines`）；
`divination` 用 `roll(ctx, category=None, seed=None, avoid=None)`；`vocab` 用 `pick(ctx, dry_run=False)`。

约定：

- **门控**：每个 provider 读 `references/pool-config.json` 的 `sources.<name>.enabled`；禁用即跳过。
- **数据外置优先**：`GREET_HOME/data/...` 存在即用，否则包内 `greetings/data/...` 兜底，都无 → 空返回。
- **网络只走 `net.http_get`**（stdlib urllib），失败/超时/非 200 → None/[]（fail-soft）。
- **零宿主 import**：provider 不 import 宿主模块；扮演引导行经 `ctx.slots.profession_rec(tags, top_n)` 注入。
- **新增 provider 必须手动接进 `providers/update.py`** 的 import 与 `_collect`，否则 `--update` 不产出它。

`--update` 依序喂料：`weather → hot_search → ai_hot → lunar → calendar → trivia → history`
（7 个 provider）+ `ending` 能力菜单；**不含 vocab**。每次产出后写
`references/pool.txt` 动态区 + `data/snapshots/<date>.json` + reset `cron/chitchat-used.json`。

### 4.4 LLM 插槽接口（opt-in，默认关闭）

`greetings/llm.py` 提供 stdlib OpenAI 兼容客户端，**默认不启用**（`default_slots` 的
`llm_polish` 仍恒等）。宿主显式注入带 LLM 的 `Slots`，或用以下 env 取 `llm_polish` 实现：

- `llm.chat(messages, *, base_url, api_key_env, model, timeout=20) -> str | None`
  —— POST `{base_url}/v1/chat/completions`；api_key 只从 `api_key_env` 指定的环境变量读，
  **绝不落盘**；非 2xx/超时/异常 → `None`。
- `llm.auto_polish_slots(env=None) -> Callable[[str], str]` —— 三件套齐备才真调外网，
  否则返回恒等（回退原文）。

三件套缺任一或调用失败 → 恒等返回原文（fail-soft）。

### 4.5 原子协议 / `registry.json` schema

注册表条目（内置 `greetings/data/registry.builtin.json`，外置 `$GREET_HOME/registry.json`
后加载，同 id 覆盖）：

| 字段 | 必填 | 类型 | 说明 |
| --- | --- | --- | --- |
| `id` | ✅ | str | 原子唯一 id（合并键） |
| `group` | ✅ | list[str] | 分组（`resolve` 时按 `group` 过滤） |
| `handler` | ✅ | str | `"module:func"` 或 `"relative/path.py:func"`（相对 `GREET_HOME`） |
| `weight` | | float | 权重（默认 1.0） |
| `schedule` | | `"HH:MM"` | 精确到分钟触发（B 段 `due_atoms`） |
| `window` | | `["HH:MM","HH:MM"]` | 区间（含端点，跨零点可用；`s > e` 时判跨零点） |
| `polish` | | bool | 是否走 LLM 润色 |
| `enabled` | | bool | 默认 true；禁用即跳过 |
| `category` | | str | 扩展字段（`category_deliver` 用：指定直投类别） |

```json
{
  "id": "my_atom",
  "group": ["日常"],
  "weight": 1.0,
  "schedule": "09:00",
  "window": ["21:00", "22:59"],
  "handler": "my_module:build",
  "polish": false,
  "enabled": true
}
```

handler 契约：签名 `build(ctx) -> dict | None`，返回 `{"title", "content", "tail"}`；
任何异常/非 dict/None 一律 fail-soft 返回 `None`（决不影响本次 cron 成功）。

```python
from greetings.atoms import AtomContext

def build(ctx: AtomContext):
    # ctx: now(datetime) / atom_id / group / home(Path) / rng / slots / cfg(可选 dict)
    return {"title": "标题", "content": "正文", "tail": None}
```

- `greetings.atoms.due_atoms(reg, now, group=None)` 做到期查询（`enabled` + group 交集 +
  `schedule` 精确 / `window` 含端点）。
- 内置原子：`greeting_pool` / `info_pack` / `souljournal` / `morning`（早安出门包）/
  `evening_todo`（睡前待办对账）/ `health_check`（问候体检，边沿触发）/ `category_deliver`
  （直投挂载点，默认关闭）。
- `--cron` 分派时，A 段四个原子（`morning`/`evening_todo`/`health_check`/`souljournal`）
  经 `delivery` 时点触发；其余带 `schedule`/`window` 的原子走 B 段 `due_atoms`。
  原子的 `ctx` 额外带 `cfg`（合并后的配置 dict，可读 `delivery`/`chances`/`counts`）。

### 4.6 池子配置 `pool-config.json` schema

读取顺序：`--config` 显式路径 > `$GREET_HOME/references/pool-config.json` > 包内
`greetings/data/pool-config.json`；解析失败返回 `{}`（fail-soft）。

| 段 | 键 | 说明 |
| --- | --- | --- |
| `time_slots` | `白天/晚上/静默` → `{start,end}` | 时段划分（小时，`s > e` 判跨零点） |
| `categories` | 类别 → `{fixed, weight, slots}` | `fixed=true` 走固定时段不进随机池；`slots` 白名单；`weight` 权重 |
| `sources` | provider → `{enabled, ...}` | provider 门控（另含 url/lat/lon/limit 等实现参数） |
| `activity_guard` | `{enabled, idle_seconds}` | 主动问候活跃守卫（宿主经 `should_send` 注入判定） |
| `info_pack` | `{enabled, hour, hot_limit, ai_limit}` | 9 点信息包开关与条数 |
| `delivery` | 原子 id → `{at:"HH:MM"}` / `{hour:int}` / `{hours:[int]}` | 投递时点（缺键回落内置默认） |
| `chances` | `pool_send`（**跳过概率**）/`invite`/`mood_tail`/`poem_tail`/`morning_image` | 各处概率（缺键回落默认） |
| `counts` | `info_hot/info_ai/souljournal_min/souljournal_max/morning_dedup_days` | 条数/轮换（缺键回落默认） |

`delivery`/`chances`/`counts` 任一键缺失 → 该键用 `greetings/config.py` 内置默认（逐键合并，不崩）。

> ⚠️ `chances.pool_send` 是**跳过概率**（`random() < pool_send` 即不发），不是发送概率。
> 想做到「更热络就多发」，必须在外层先决定、再传确定值（`0` = 发、`1` = 跳过）。

### 4.7 渲染管线 / 输出契约

- `render.FORMATTERS`：类别 → 格式化函数（`天气/热搜/AI/黄历/节日/星座/生图/冷知识/历史`）；
  未注册类别（故事/温柔/盼头/养生等）原样返回，由 `build_text` 兜底。
- 多行输出补 `类别：` 微信冒号标题行（标题 ≤24 UTF-8 字节）；AI 类别聚合为列表输出。
- 全文按 **UTF-8 字节**截断到 ≤1800（`render.truncate_utf8`，勿按字符数切，避免半个字符）。
- 一律追加 `\n[MIRROR_SESSION:1]`（`render.MIRROR_SESSION_MARKER`）写回标记。

## 5. 投递分派与配置

`--cron` 由 `pool-config.json` 的 `delivery` 段驱动分派（默认时点如下）：

```jsonc
{
  "delivery": {
    "health_check": {"at": "07:05"},      // 问候体检（边沿触发，出问题才说）
    "morning":      {"at": "08:30"},      // 早安出门包
    "info_pack":    {"hour": 9},          // 9:00 信息包（无数据回落池子问候）
    "greetings":    {"hours": [11, 14, 17, 20]},  // 池子问候时点
    "evening_todo": {"at": "22:00"},      // 睡前待办对账
    "souljournal":  {"at": "22:30"}       // 晚安 SoulJournal
  },
  "chances": {                            // 各处概率（默认如下）
    "pool_send": 0.5,                  // 跳过概率：random() < 0.5 即不发
    "invite": 0.1, "mood_tail": 0.2,
    "poem_tail": 0.2, "morning_image": 0.15
  },
  "counts": {                             // 条数/轮换（默认如下）
    "info_hot": 5, "info_ai": 5,
    "souljournal_min": 2, "souljournal_max": 3, "morning_dedup_days": 3
  }
}
```

- **一次 `--cron` 只出一条**：命中顺序 `health_check → morning → info_pack →
  evening_todo → souljournal → 池子问候`，首个命中即返回。
- **A 段（免守卫）**：体检 / 早安 / 睡前待办 / 晚安 按时点精确命中，不受活跃守卫影响。
- **守卫仅包 9 点信息包 + 池子问候**：`activity_guard.enabled` 且活跃/忙碌时跳过
  （不打断对话）；9 点信息包无数据 → 回落池子问候保底。
- **B 段（到期原子）**：注册表里带 `schedule`/`window` 的原子（外置用户原子为主）全部纳入，
  但剔除由 `delivery` 独家管理的内置 id（`greeting_pool`/`info_pack`/`souljournal`/
  `morning`/`evening_todo`/`health_check`），避免双真相源导致窗口内重复命中。
- **逐键回落**：`delivery`/`chances`/`counts` 任一键缺失 → 该键用内置默认（fail-soft，不崩）。

## 6. 集成方式

引擎 host-agnostic，集成只需三步：

1. **安装**：在宿主环境按 tag 安装（见 §2）。
2. **数据根**：设 `GREET_HOME` 指向数据目录（缺省 `~/.greetings`）；落地文件见附录 C。
3. **敲钟**：由宿主调度器（cron / 任务系统）调 `python -m greetings --cron`，
   stdout 即投递文本，末行带 `[MIRROR_SESSION:1]` 标记供投递层剥离。

需要定制行为时，宿主自行实现 `make_slots(...)` 覆写 §4.2 的 host-coupled 槽
（`should_send`/`scenario_invite`/`llm_polish`/`mood_prefix`/`mood_state`/`todo_items`/
`nickname`/`cron_health`/`morning_image`/`divination_roll`/`profession_rec`），其余复用
`default_slots`。引擎本身不感知宿主布局。

可选：在 `$GREET_HOME/registry.json` 启用内置 `category_deliver` 行并指定 `category`，
即「每天直接投一条」（见附录 B）。

## 7. env 变量表

| 环境变量 | 作用 | 缺省 |
| --- | --- | --- |
| `GREET_HOME` | 数据根目录（所有读写路径的基） | `~/.greetings` |
| `GREETINGS_LLM_BASE_URL` | LLM 接口根地址（拼 `/v1/chat/completions`） | 未设（LLM 关闭） |
| `GREETINGS_LLM_API_KEY_ENV` | 存放 API key 的**环境变量名**（key 只从环境读，绝不落盘） | 未设 |
| `GREETINGS_LLM_MODEL` | LLM 模型名 | 未设 |
| `PYTHONIOENCODING` | Windows 下由 `__main__` 兜底设为 `utf-8` | 平台默认 |

`GREETINGS_LLM_*` 三件套缺任一 → `llm.auto_polish_slots()` 返回恒等（fail-soft）。

## 8. 测试

无 lint / formatter / typecheck / CI / pre-commit 配置；验证即为「单测 + 入口黑盒冒烟」。

```bash
# ① 单测全绿（纯 stdlib，无需网络；仓根执行）
python -m pytest -q
python -m pytest tests/test_provider_protocol.py -q        # 单文件

# ② 入口存活（帮助打印、退出码 0）
python -m greetings --help
python -m greetings                 # 无参数 = 打印帮助，返回 0

# ③ E2E 冒烟（清零空数据根下跑真入口，验证 fail-soft 不崩；绝不碰 ~/.greetings）
rm -rf /tmp/greet_smoke
export GREET_HOME=/tmp/greet_smoke
python -m greetings --list-atoms    # 期望：列出 7 个内置原子，exit 0
python -m greetings --cron          # 空数据：可能无输出，exit 0
python -m greetings --cron --now 2026-10-15T08:30   # 早安时点：出投递文本 + MIRROR 标记，exit 0
python -m greetings --update        # 喂料：写 pool.txt / 当日快照，exit 0
python -m greetings --deliver greeting_pool          # 空池：无输出，exit 0
python -m greetings --deliver category_deliver       # 默认 disabled：无输出，exit 0
```

**预期**：

- `python -m pytest -q` 全绿，**0 failed**（本仓基线：`198 passed`）。
- 单测覆盖：`Slots` 15 字段契约；provider 双出口 + 原子 schema/handler 契约；
  CLI 入口（console script 绑定 / `--help` / `--list-atoms` / `--config` / 非法 `--now`）。
- 冒烟 ①②③ 逐条 **退出码 0**（退出码 0 是唯一硬门槛；任何非 0 = 冒烟失败，禁止提交）。
- `--list-atoms` 输出 7 个内置原子：`greeting_pool / info_pack / souljournal /
  category_deliver / morning / evening_todo / health_check`（`category_deliver` 默认 off）。
- `--cron --now 2026-10-15T08:30` 出投递文本且末尾含 `[MIRROR_SESSION:1]`。
- `--update` 打印 `[update] ... 快照 <date>`，并在 `$GREET_HOME` 落地
  `references/pool.txt` + `data/snapshots/<date>.json`。

## 9. 边界 / 已知缺口

- **网络类 provider**（weather/hot_search/ai_hot/trivia/history）依赖实时外部接口，结果**不确定**；
  离线/被墙时 fail-soft 空返回。测试只验退出码 0 + 不崩，**不做内容断言**。
- **`lunar` 源**依赖可选 `lunar-python`，未装时空返回（默认基线即未装）；真跑需
  `pip install lunar-python`（或 `.[lunar]`）。
- **LLM 插槽默认关闭**：`default_slots` 恒等；`GREETINGS_LLM_*` 三件套齐备才真调外网。
- **`vocab` 不在 `--update` 链路**，经注册表 / `--deliver` 或宿主接线单独启用；
  词表 `data/vocab.md` 无内置兜底。
- **一次 `--cron` 只出一条**：单次冒烟无法覆盖全天，需要时用 `--now` 逐点补投。
- **`lunar`/`network` 之外**：`ending` 游标、`souljournal` 问题轮换、`used` 去重均读写
  `$GREET_HOME`，测试用 `tmp_path` 隔离。
- 本仓无 CI、无 lint/typecheck；**冒烟全绿才允许提交**。

---

## 附录 A：Provider 体系（内容源）

`--update` 依序跑 7 个 provider（**不含 vocab**）：weather →
hot_search → ai_hot → lunar → calendar（含节日/扮演行）→ trivia → history。
每个 provider 双出口：`fetch(ctx)` 结构化数据、`pool_lines(ctx)` 池子行；
数据一律「**外置优先、缺省兜底**」，网络类走 `greetings/net.py`（纯 stdlib）。

| provider | 数据/接口 | 依赖 |
| --- | --- | --- |
| `weather` | open-meteo 天气 + 优先提醒 | stdlib（网络） |
| `hot_search` | 百度实时热搜（本地关键词分类） | stdlib（网络） |
| `ai_hot` | AI 热点标题 | stdlib（网络） |
| `lunar` | 黄历/农历/星座/节日 | `lunar-python`（**可选**，缺则空返回） |
| `calendar` | 节日/节气/中国假日 | 本地数据（`GREET_HOME/data/calendar/`） |
| `divination` | 抽签（当日确定性，一天一签） | 本地数据 |
| `trivia` | 英文冷知识 + 翻译 | stdlib（网络） |
| `history` | 历史上的今天 | stdlib（网络） |
| `vocab` | 每日单词（review_count 写回） | 本地词表 `data/vocab.md` |

- 门控：每个 provider 读 `references/pool-config.json` 的 `sources.<name>.enabled`；禁用即跳过。
- 数据外置优先：`GREET_HOME/data/...` 存在即用之，否则包内 `greetings/data/...` 缺省，都无 → 空返回（不崩）。
  外置覆盖示例：`data/calendar/holidays_china.json`、`data/calendar/themes/theme_calendar.yaml`、
  `data/divination-pool.yaml`（推荐 JSON；YAML 仅支持本仓数据用到的子集）、`data/vocab.md`。
- `lunar-python` 可选依赖安装：`pip install greetings[lunar]` 或 `pip install lunar-python`；
  未安装时 lunar 源 fail-soft 返回空，其余 provider 不受影响。
- 离线/全部网络失败：`--update` 仍成功（写静态区 + 空快照，exit 0）。
- `vocab` **不在 `--update` 链路**，经注册表 / `--deliver` 或宿主接线单独启用。

## 附录 B：直投挂载点 `category_deliver`

内置注册表已声明 `category_deliver`（默认 `enabled:false`）。在
`$GREET_HOME/registry.json` 里启用同一行并指定 `category` 即可「每天直接投一条」，
无需改引擎：

```json
{
  "id": "category_deliver",
  "group": ["日常"],
  "handler": "greetings.builtins.category_deliver:build",
  "category": "冷知识",
  "polish": true,
  "enabled": true
}
```

`category` 取值映射当日快照键：天气/热搜/AI/黄历/星座/节日/冷知识/历史；内容经
`render.build_text` 同款格式化。`--deliver category_deliver` 会读 `--update` 写下的
当日快照，按类别组装并打印。

## 附录 C：数据目录 `GREET_HOME`

所有读写路径由环境变量 `GREET_HOME` 决定，缺省 `~/.greetings`：

| 文件 | 用途 |
| --- | --- |
| `references/pool.txt` | 池子行（`类别[-小类]\|内容`；`时段\|类别\|内容` 兼容旧格式） |
| `references/pool-config.json` | 时段/类别权重/信息包开关（缺省用包内副本） |
| `cron/chitchat-used.json` | 去重状态（键 = `big\|sub\|content`） |
| `data/ending-cursor.json` | 早安能力菜单游标 |
| `data/souljournal-state.json` | 晚安问题轮换状态 |
| `data/todo.md` | 待办清单（`todo.load_todo` 解析，供 morning/evening_todo） |
| `data/profile.json` | 用户名/昵称等（外置优先） |
| `data/mood.json` | 情绪状态（外置；经 `slots.mood_state()` 注入更佳） |
| `data/templates.json` | 文案模板覆盖（外置优先，键级深合并到内置默认） |
| `data/snapshots/<date>.json` | `--update` 当日快照（供 `category_deliver` 直投） |
| `data/vocab.md` | vocab 词表（外置，无内置缺省） |
| `data/calendar/...` | calendar 节日/节气数据（外置优先） |
| `data/divination-pool.yaml` | divination 签文池（外置优先） |
| `data/health-state.json` | 体检边沿状态（`health_check` 读写） |
| `data/morning-mentioned.json` | 早安待办去重窗口状态 |
| `registry.json` | 外置原子注册表（可选，叠加在内置之上，同 id 覆盖） |

把 `GREET_HOME` 指向任意数据目录即可复用同一引擎，引擎本身不感知具体布局。

## 附录 D：行为对齐（可复现）

- 池子挑选：时段过滤 → 去重用尽清空重开 → `rng.choices` 加权随机；AI 类别聚合列表模式。
- 发送门 50%，邀约 10%，心情尾巴 20%，诗句尾巴 20%。
- 事实/信息类（黄历/天气/星座/节日/提问）不过润色。
- 多行输出补 `类别：` 微信冒号标题行（标题 ≤24 UTF-8 字节）；全文 ≤1800 UTF-8 字节截断。
- 一律追加 `[MIRROR_SESSION:1]` 写回标记。
- 全程无日志、出错静默，适合 cron。
- 随机与时序全部可注入（`rng` / `now` 参数），测试用 `random.Random(seed)` 与固定
  `datetime` 保证确定性。
