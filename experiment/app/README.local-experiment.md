# ProbWeightingApp local experiment README

本文件是本地说明文件，已加入 `.gitignore`，不会作为正式仓库 README 上传。

本文档按当前代码实现整理，主要对应：

- 前端：`frontend/src` 和 `frontend/public/pwf`
- 后端：`backend`
- 分析脚本：`../results/analyze_prelec_results.py` 及相关可视化脚本

术语说明：从现在起，本文档把原来的 `utility-curvature 模块` 称为 **PWF 模块**，因为它主要用于构造 implied PWF 并估计/控制 utility curvature；把原来的 `Probability Weighting / PW 模块` 称为 **CI 模块**，因为它的核心用途是用 Step 4 检查 Compound Invariance 是否成立。当前代码路径、storage key、API endpoint、数据库表名和 CSV 字段都统一使用 PWF / CI 名称。

## 1. 模块、模式、处置

当前实验流程包含两个主要模块：

| 顺序 | 模块 | 被试是否都做 | 主要目的 | 当前 active time pressure |
|---:|---|---|---|---|
| 1 | PWF 模块 | 每人只做 3 个 block 中的 1 个 | 构造 implied PWF，并估计/控制 utility curvature | 有。按 task-level 固定数量随机分配，记录为 `task_mode` |
| 2 | CI 模块 | 每人都做 | 用 Step 4 检查 Compound Invariance；Step 1-3 同时提供金额 tradeoff 约束 | 无。`experiment_mode` 当前固定为 `normal`，`time_pressure_seconds=0` |

### 模式

| 模式 | 进入方式 | PWF 模块 | CI 模块 | UI 显示 |
|---|---|---|---|---|
| formal / full | 默认 URL | 与 pilot 相同 | 按学籍番号分到 `N=2` 或 `N=3`，5 trial | `PWF実験` |
| pilot | `?mode=pilot`、`?study_mode=pilot` 或 `?pilot=1` | 与 formal 相同 | 只保留 `N=2`，5 trial | `PWF実験(パイロット)` 和 pilot badge |

### CI 模块 N 与金额水准分配

formal / full 模式下，CI 模块不再包含 `N=1`。每个被试只做一个 N 的 5 个 trial，N 由学籍番号 deterministic 分配：

CI 模块还有低金额和高金额两个金额水准，按 7 位学籍番号尾号奇偶分配：

| 学籍番号最后两位 `mod 4` | 学籍番号尾号 | CI N | 金额水准 | `amount_multiplier` |
|---:|---|---:|---|---:|
| 0 | 偶数 | 2 | `high` | 100 |
| 1 | 奇数 | 2 | `low` | 1 |
| 2 | 偶数 | 3 | `high` | 100 |
| 3 | 奇数 | 3 | `low` | 1 |

金额水准只作用于 CI 模块的 `x` 和 `x_prime`。pilot 模式固定为 `N=2`，但金额水准仍按尾号奇偶分配。

### PWF block 分配

PWF 模块用 7 位学籍番号的后三位分配 block：

\[
\text{block index} = \text{last three digits} \bmod 3.
\]

因此每个学生只进入一个 PWF block。数据中会记录：

| 字段 | 含义 |
|---|---|
| `assignment_group` | 1 到 3 的分组编号 |
| `assignment_modulus` | 当前为 3 |
| `student_id_last3` | 学号后三位 |
| `assigned_block_id` | 被分配到的 block |

### PWF 模块金额

PWF 模块不做低/高金额水准分配，所有被试看到相同的 PWF 金额表。金额水准处置只在 CI 模块中实施。

### PWF 模块的 CP / TP / Number memory 规则

PWF 模块的 cognitive pressure (CP) 是 task-level 处置。当前 CP 包含两种：time pressure (TP) 和 Number memory。每个 block 固定 12 个正式 task，其中 mode 数量固定如下：

| `task_mode` | 题数 | 当前实现 |
|---|---:|---|
| `normal` | 6 | 无时间限制、无记忆负荷 |
| `time_pressure` | 5 | Abdellaoui block 为 18 秒时间限制，其余 block 为 12 秒时间限制 |
| `number_memory` | 1 | 题目前显示随机 5 位数 5 秒，题目前后各输入一次 |

第 1 个正式 task 固定为 `normal`。剩余 11 个 task 中随机抽 5 个设为 `time_pressure`，再随机抽 1 个设为 `number_memory`，其余为 `normal`。

Number memory 的流程如下：

| 步骤 | 内容 |
|---:|---|
| 1 | 每个 Number memory task 前随机生成一个 5 位数，展示 5 秒 |
| 2 | 展示结束后立即要求输入刚刚的 5 位数 |
| 3 | 不论答对或答错，都进入正式题目；不显示正误反馈 |
| 4 | 该题完成后再次询问同一个 5 位数 |
| 5 | pre/post 输入、正误和反应时间与该 task 同行保存 |

相关数据字段包括 `task_mode`, `time_limit_seconds`, `timed_out`, `time_over_seconds`, `response_time_ms`, `has_memory_task`, `memory_number`, `memory_input_pre`, `memory_pre_correct`, `memory_input_post`, `memory_post_correct`, `memory_pre_response_time_ms`, `memory_post_response_time_ms`。

注意：后端 session API 里也有 `pwf_experiment_mode` 的返回值，但当前嵌入式 PWF iframe 的分析以每题记录的 `task_mode` 为准。

## 2. 不同模式下每个模块多少题

这里的“题”按当前实现中的一个保存记录 / 一个 trial 计算。MPL 或 switching list 内部会有多行，但保存为一个 task record。

### session-level 题量

| 模式 | PWF 模块 | CI trial 数 | CI 屏幕步骤数 | 备注 |
|---|---:|---:|---:|---|
| formal / full | 取决于被分到的 block，见下表 | 5 | 20 | 按学籍番号分到 `N=2` 或 `N=3`，每个 trial 有 Step 1-4 |
| pilot | 取决于被分到的 block，见下表 | 5 | 20 | 只做 `N=2` 的 5 trial，每个 trial 有 Step 1-4 |

### PWF block 题量

formal 和 pilot 的 PWF 模块题量相同。

| block | 总 task record | `normal` | `time_pressure` | `number_memory` | 内部回答形式 |
|---|---:|---:|---:|---:|---|
| Choi et al. (2022) Study 2 | 12 | 6 | 5 | 1 | 12 个 31 行 MPL |
| Abdellaoui (2000) | 12 | 6 | 5 | 1 | 8 个金额 bisection + 4 个概率 bisection |
| Bruhin et al. (2010) | 12 | 6 | 5 | 1 | 12 个 20 行 MPL |

## 3. PWF 模块各 block 的问题设置

本节表格中的金额是低金额组金额。高金额组中，所有金额、CE list、bisection candidate range 和 Abdellaoui probability bisection 的 baseline 都统一乘以 100。当前版本已经移除 common anchor。

### Choi et al. (2022) Study 2

Choi block 是 12 个 CE/MPL list。每个 list 有 31 行，学生选择 lottery 和 certain amount 的切换行。

| task_id | lottery | certain amount range | 行数 |
|---|---|---:|---:|
| `choi-risk-1` | 50% 2000 円，50% 0 円 | 2000 到 0 | 31 |
| `choi-risk-2` | 25% 4000 円，75% 0 円 | 4000 到 0 | 31 |
| `choi-risk-3` | 75% 2000 円，25% 0 円 | 2000 到 0 | 31 |
| `choi-risk-4` | 50% 4000 円，50% 1000 円 | 4000 到 1000 | 31 |
| `choi-risk-5` | 10% 10000 円，90% 0 円 | 10000 到 0 | 31 |
| `choi-risk-6` | 90% 1500 円，10% 0 円 | 1500 到 0 | 31 |
| `choi-risk-7` | 33% 6000 円，67% 0 円 | 6000 到 0 | 31 |
| `choi-risk-8` | 67% 3000 円，33% 500 円 | 3000 到 500 | 31 |
| `choi-risk-9` | 40% 5000 円，60% 0 円 | 5000 到 0 | 31 |
| `choi-risk-10` | 60% 2500 円，40% 0 円 | 2500 到 0 | 31 |
| `choi-risk-11` | 20% 12000 円，80% 0 円 | 12000 到 0 | 31 |
| `choi-risk-12` | 80% 1800 円，20% 0 円 | 1800 到 0 | 31 |

分析时用 power utility \(u(x)=x^\alpha\)，把 MPL 得到的 CE 与 objective probability 下的 expected utility 对齐，最小化误差来估 \(\alpha\)。

### Abdellaoui (2000)

Abdellaoui block 包含 8 个金额 bisection 和 4 个 gain-domain probability bisection。

金额 bisection 每题 5 轮。第 \(k\) 题比较：

\[
A=(p_H,a_H;p_L,a_L),\quad B=(p_H,m;p_L,b_L).
\]

| task_id | \(p_H\) | \(p_L\) | \(a_H\) | \(a_L\) | \(b_L\) | candidate range |
|---|---:|---:|---:|---:|---:|---:|
| `abdellaoui-1` | 2/3 | 1/3 | 1000 | 500 | 0 | 1000 到 6000 |
| `abdellaoui-2` | 2/3 | 1/3 | 2000 | 1000 | 0 | 2000 到 8000 |
| `abdellaoui-3` | 1/2 | 1/2 | 3000 | 1000 | 0 | 3000 到 9000 |
| `abdellaoui-4` | 1/2 | 1/2 | 4000 | 2000 | 0 | 4000 到 12000 |
| `abdellaoui-5` | 1/3 | 2/3 | 6000 | 1000 | 0 | 6000 到 16000 |
| `abdellaoui-6` | 1/3 | 2/3 | 8000 | 2000 | 0 | 8000 到 20000 |
| `abdellaoui-7` | 3/4 | 1/4 | 3000 | 1000 | 0 | 3000 到 9000 |
| `abdellaoui-8` | 1/4 | 3/4 | 10000 | 2000 | 0 | 10000 到 26000 |

概率 bisection 每题 6 轮，候选概率用整数百分比二分。每题形式是：

\[
\text{sure amount} \sim (p, \text{high amount}; 1-p, 1000).
\]

| task_id | sure amount 来源 | high amount 来源 | baseline | nominal weight target |
|---|---|---|---:|---:|
| `abdellaoui-p1` | `abdellaoui-1` 的估计金额 | `abdellaoui-6` 的估计金额 | 1000 | 1/6 |
| `abdellaoui-p2` | `abdellaoui-2` 的估计金额 | `abdellaoui-6` 的估计金额 | 1000 | 2/6 |
| `abdellaoui-p3` | `abdellaoui-3` 的估计金额 | `abdellaoui-6` 的估计金额 | 1000 | 3/6 |
| `abdellaoui-p4` | `abdellaoui-4` 的估计金额 | `abdellaoui-6` 的估计金额 | 1000 | 4/6 |

### Bruhin et al. (2010)

Bruhin block 是 12 个 gain-domain MPL table。每个 table 有 20 行，学生选择切换行。当前版本保留原始编号，因此中间有一个编号空位。

| task_id | lottery | certain amount range | 行数 |
|---|---|---:|---:|
| `bruhin-sheet-1` | 75% 2000 円，25% 0 円 | 2000 到 0 | 20 |
| `bruhin-sheet-2` | 25% 4000 円，75% 0 円 | 4000 到 0 | 20 |
| `bruhin-sheet-3` | 50% 3000 円，50% 0 円 | 3000 到 0 | 20 |
| `bruhin-sheet-4` | 10% 10000 円，90% 0 円 | 10000 到 0 | 20 |
| `bruhin-sheet-5` | 90% 1500 円，10% 0 円 | 1500 到 0 | 20 |
| `bruhin-sheet-6` | 50% 5000 円，50% 1000 円 | 5000 到 1000 | 20 |
| `bruhin-sheet-7` | 20% 8000 円，80% 500 円 | 8000 到 500 | 20 |
| `bruhin-sheet-9` | 33% 6000 円，67% 0 円 | 6000 到 0 | 20 |
| `bruhin-sheet-10` | 67% 2500 円，33% 0 円 | 2500 到 0 | 20 |
| `bruhin-sheet-11` | 40% 5000 円，60% 0 円 | 5000 到 0 | 20 |
| `bruhin-sheet-12` | 60% 2500 円，40% 500 円 | 2500 到 500 | 20 |
| `bruhin-sheet-13` | 15% 12000 円，85% 0 円 | 12000 到 0 | 20 |

## 4. CI 模块的问题设置

CI 模块由后端在 session start 时生成 trial。

### 参数网格

| 参数 | 当前取值 |
|---|---|
| \(p,q,r\) | 从 0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80 中抽取 |
| \(x,x'\) | 低金额组从 10, 20, ..., 100 中抽取；高金额组为对应金额乘以 100 |
| 约束 | \(p>q\)，且 \(p^N \ge 0.05\), \(q^N \ge 0.05\), \(r^N \ge 0.05\) |
| formal N | 按学籍番号分到 2 或 3 |
| pilot N | 2 |
| 每个 N 的 trial 数 | 5 |

### 每个 CI trial 的 4 个步骤

| Step | 被试输入 / 选择 | 目标关系 | 保存字段 |
|---:|---|---|---|
| 1 | 输入金额 \(y\) | \((p,x) \sim (q,y)\) | `y` |
| 2 | 输入概率 \(s\) | \((r,x) \sim (s,y)\) | `s` |
| 3 | 输入金额 \(y'\) | \((p^N,x') \sim (q^N,y')\) | `y_prime` |
| 4 | 在 X、ほとんど無差別、Y 中选择 | \(X=(r^N,x')\), \(Y=(s^N,y')\) | `choice`, `ci_satisfied` |

其中：

\[
pN=p^N,\quad qN=q^N,\quad rN=r^N,\quad sN=s^N.
\]

当前代码把 Step 4 选择 `Indifferent` 记为 `ci_satisfied=true`。选择 `X` 或 `Y` 则记为 `ci_satisfied=false`。

## 5. 收集的数据

### 内部命名

| 类型 | 当前名称 |
|---|---|
| PWF 静态资源路径 | `frontend/public/pwf` |
| PWF iframe URL | `/pwf/index.html` |
| PWF 浏览器断点 key | `pwf-research-app` |
| session table | `experiment_sessions` |
| CI result table | `ci_results` |
| PWF result table | `pwf_results` |
| CI API | `/api/ci-results` |
| PWF API | `/api/pwf-results` |
| PWF 完成状态 API | `/api/session/{session_id}/pwf-complete` |
| CI CSV 下载 | `/api/ci-results/{student_id}/csv` |
| PWF CSV 下载 | `/api/pwf-results/{student_id}/csv` |
| PWF trial 顺序字段 | `pwf_trial` |

### session 数据

session start 时会生成并保存：

| 字段 | 含义 |
|---|---|
| `session_id` | UUID |
| `student_id` | 学籍番号 |
| `name` | 当前实现里 PWF iframe 用学号作为 name |
| `study_mode` | `full` 或 `pilot` |
| `experiment_mode` | CI 模块模式，当前为 `normal` |
| `time_pressure_seconds` | CI 模块时间限制，当前为 0 |
| `trials` | CI 模块预生成 trial JSON |

### PWF 模块数据

每个 PWF 模块 task 保存一行，主要字段包括：

| 字段 | 含义 |
|---|---|
| `pwf_trial` | 当前 PWF 模块内的保存顺序。字段名使用当前 PWF 名称 |
| `student_id`, `participant` | 学籍番号 |
| `study_mode` | `full` 或 `pilot` |
| `assignment_group`, `student_id_last3`, `assigned_block_id` | block 分配信息 |
| `student_id_last_digit`, `amount_level`, `amount_multiplier` | 兼容字段；当前 PWF 模块不使用金额水准，保存为标准金额/1倍 |
| `block_id`, `block_title` | 实际 block |
| `task_id`, `task_type`, `task_index`, `is_anchor` | 题目信息。当前 active task 中 `is_anchor=false` |
| `task_mode` | `normal`, `time_pressure`, `number_memory` |
| `time_limit_seconds`, `timed_out`, `time_over_seconds` | TP 相关字段 |
| `has_memory_task`, `memory_digits`, `memory_seconds`, `memory_number` | Number memory 设置与目标数字 |
| `memory_input_pre`, `memory_pre_correct`, `memory_pre_response_time_ms` | 题目前数字回忆输入、正误和反应时间 |
| `memory_input_post`, `memory_post_correct`, `memory_post_response_time_ms` | 题目后数字回忆输入、正误和反应时间 |
| `response_type` | 当前 active block 中主要为 `mpl`, `bisection`, `probability_bisection` |
| `estimate` | CE、bisection estimate、输入金额或输入概率 |
| `switch_lower`, `switch_upper`, `switch_row`, `switch_status` | MPL / bisection 的切换与区间信息 |
| `response_time_ms` | 反应时间 |
| `payload_json` | 每种题型的完整原始 payload |

### CI trial 数据

每个 CI trial 保存一行，主要字段包括：

| 字段 | 含义 |
|---|---|
| `session_id`, `student_id`, `name`, `study_mode` | session 和被试信息 |
| `trial`, `block`, `N` | trial 编号与 N block |
| `student_id_last_digit`, `amount_level`, `amount_multiplier` | CI 金额水准。尾号偶数为 `high` 且金额乘以 100，尾号奇数为 `low` |
| `p`, `q`, `r`, `x`, `x_prime` | 生成的原始参数；`x` 和 `x_prime` 已经反映金额水准 |
| `y`, `s`, `y_prime` | Step 1-3 的回答 |
| `pN`, `qN`, `rN`, `sN` | compound 后概率 |
| `choice` | Step 4 的选择：`X`, `Indifferent`, `Y`, `Timeout` |
| `ci_satisfied` | Step 4 是否选择 `Indifferent` |
| `response_time_ms`, `timed_out` | Step 4 反应时间和 timeout |

## 6. 分析时的数据处理

### ID 过滤和重复作答

当前分析脚本采用以下规则：

| 步骤 | 规则 |
|---|---|
| 学号过滤 | 只保留 7 位数字，且不是 7 位都相同的 ID |
| 异常 ID | 例如 `1`, `11`, `1111111` 等会被排除 |
| CI 重复 session | 同一学生只保留最早 session |
| PWF 模块重复 session | 优先匹配该学生被保留的 CI session；如果没有匹配，则保留最早 PWF 模块 session |

### PWF 模块中的 utility curvature 估计

主分析使用 power utility：

\[
u(x)=x^\alpha.
\]

不同 block 的 \(\alpha\) 来源如下：

| block | 当前估计方法 |
|---|---|
| Choi | 用 CE/MPL lottery equations 拟合 \(\alpha\)，objective probabilities assumed |
| Bruhin | 同 Choi，但只使用可转成非负 monetary utility equations 的题 |
| Abdellaoui | 用金额 bisection 题的等价金额方程拟合 \(\alpha\) |

如果某个学生没有可用的 individual estimate，当前代码用样本中可估计 \(\alpha\) 的 median 作为 `sample_median_fallback`。输出中会记录：

| 字段 | 含义 |
|---|---|
| `utility_alpha` | individual estimate，如果可估计 |
| `utility_alpha_rmse` | utility fit 的误差 |
| `utility_alpha_source` | 估计来源 |
| `alpha_for_pwf` | PWF 分析实际使用的 alpha |
| `alpha_for_pwf_source` | `individual` 或 `sample_median_fallback` |

### CI 模块中的 Prelec PWF 约束与 CI 判断

主分析用 CI 模块的 indifference steps 构造 log-ratio constraints。给定 \(\alpha\)，三步必用约束是：

\[
\log\frac{w(p)}{w(q)}=\alpha\log\frac{y}{x},
\]

\[
\log\frac{w(r)}{w(s)}=\alpha\log\frac{y}{x},
\]

\[
\log\frac{w(p^N)}{w(q^N)}=\alpha\log\frac{y'}{x'}.
\]

如果 Step 4 选择 `Indifferent`，还会加入一个半权重约束：

\[
\log\frac{w(r^N)}{w(s^N)}=\alpha\log\frac{y'}{x'}.
\]

PWF 使用 two-parameter Prelec form：

\[
w(p)=\exp\{-\delta(-\log p)^\gamma\}.
\]

脚本输出包括：

| 文件 | 含义 |
|---|---|
| `clean_ci_results.csv` | 清洗和去重后的 CI 模块数据。文件名使用当前 PWF/CI 名称 |
| `clean_pwf_results.csv` | 清洗和去重后的 PWF 模块数据。文件名使用当前 PWF/CI 名称 |
| `student_parameter_estimates.csv` | 每个学生的 \(\alpha\)、Prelec \(\gamma,\delta\) 等 |
| `pwf_ratio_constraints.csv` | 实际用于拟合 PWF 的 log-ratio constraints |
| `step4_choice_predictions.csv` | 用 fitted PWF 预测 Step 4 选择的结果 |

### TP/no TP implied PWF 可视化

`analyze_time_pressure_pwf.py` 和 `analyze_pwf_by_block_and_tp.py` 用 PWF 模块的 task-level `task_mode` 来看 TP/no TP 差异。当前新版本还会产生 `number_memory` mode；如果只比较 TP/no TP，需要明确是否把 `number_memory` 排除或单独分析。

它们把 CE/MPL 和 probability bisection 转成 implied PWF 点：

\[
w(p)=\frac{u(CE)-u(low)}{u(high)-u(low)}.
\]

这里的 \(u\) 使用 `alpha_for_pwf`。然后分别按 `task_mode=normal` 和 `task_mode=time_pressure` 拟合 Prelec curve，并画出点和汇总曲线。

### CI 分析

CI 模块中 `ci_satisfied` 直接来自 Step 4 是否选择 `Indifferent`。当前 CI 模块没有 active TP variation，因此如果要做 TP 与 CI 的 2x2 Fisher exact test，不能把 CI 表里的 `experiment_mode` 当成有效 TP 处置。PWF 模块的 TP 是 task-level，主要用于 implied PWF 可视化和相关拟合。

## 7. 本地测试记录清理方法

本地测试时，输入过的学籍番号和作答进度可能保存在两个地方：

| 位置 | 保存内容 | 什么时候需要清理 |
|---|---|---|
| 浏览器 `localStorage` | PWF iframe 的断点进度，key 为 `pwf-research-app` | 刷新/重新输入学号后还恢复到旧进度 |
| 后端 storage | session、CI result、PWF 模块 result | 同一个学籍番号被判断为已经开始或已经完成 |

### 1. 先确认当前后端 storage

```bash
curl -s 'http://127.0.0.1:5173/api/health'
```

如果返回里是：

```json
{"status":"ok","storage":"memory", "...": "..."}
```

说明当前是本地 memory storage。重启 backend 就会清空 session 和 result 记录。

如果 `storage` 不是 `memory`，例如连到 Neon/Postgres，则不要用重启来假设数据已清空；需要在数据库里删除对应测试记录，或者换回 `ALLOW_MEMORY_STORAGE=1` 的本地测试模式。

### 2. 清理浏览器里的断点记录

方法 A：在浏览器 DevTools Console 执行：

```js
localStorage.removeItem("pwf-research-app");
location.reload();
```

方法 B：如果不方便直接操作浏览器 storage，可以修改：

```text
frontend/public/pwf/app.js
```

把 `DESIGN_VERSION` 改成新的字符串，例如：

```js
const DESIGN_VERSION = "2026-07-03-debug-clear-local";
```

旧的 `localStorage` 记录里保存的是旧版本号，版本不一致时 app 会忽略旧断点。这个方法等价于让本地旧记录失效，但不会物理删除浏览器 storage。

### 3. 清理 memory backend 里的 session / result 记录

先看当前本地端口对应的进程：

```bash
lsof -iTCP:5173 -sTCP:LISTEN -n -P
lsof -iTCP:8001 -sTCP:LISTEN -n -P
lsof -iTCP:8000 -sTCP:LISTEN -n -P
```

当前常用本地组合是：

| 端口 | 服务 |
|---:|---|
| 5173 | Vite frontend |
| 8001 | FastAPI backend，配合 `VITE_API_PROXY_TARGET=http://127.0.0.1:8001` |
| 8000 | 旧/默认 FastAPI backend，可能也在运行 |

如果 `5173/api/health` 代理到 `8001`，就停止 `8001` 上的 backend：

```bash
kill <8001 上的 backend PID>
```

然后重新启动一个干净的 memory backend：

```bash
ALLOW_MEMORY_STORAGE=1 .venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port 8001
```

如果 frontend 没有运行，另开一个 terminal 启动：

```bash
VITE_API_PROXY_TARGET=http://127.0.0.1:8001 npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173
```

### 4. 验证已经清空

```bash
curl -s 'http://127.0.0.1:5173/api/health'
curl -s 'http://127.0.0.1:5173/api/ci-results/summary'
```

清理成功时，`summary` 至少应显示：

```json
{"total_trials":0,"ci_rate_overall":null,"by_experiment_mode":{},"by_block":{},"by_N":{},"by_trial":{}}
```

注意：`/api/ci-results/summary` 主要汇总 CI result。如果只是测试到 PWF 模块中途，还要同时确认浏览器 `localStorage` 已删除或 `DESIGN_VERSION` 已更新。
