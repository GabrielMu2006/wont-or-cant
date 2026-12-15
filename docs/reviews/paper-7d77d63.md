# Won’t or Can’t? | 14 页论文审稿意见与数据核验

**建议交稿前优先修订地形泛化、统计显著性和四样本演示的表述。** 最可靠的结果是同输入下，软后验监督降低了推断误差。现有数据也支持 IS 在 Qwen3-4B 的四档预算下都有较低的测试集 D。需要重写的是地形迁移、独有机制、跨模型显著性和闭环优势。现有结果足以完成这轮修订，无需重训。

审阅对象为 2026 年 12 月 15 日的 [主干论文 PDF](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/paper/main.pdf)（`7d77d63`，正文 12 页、参考文献 2 页）。实验记录指向 `623adcb877`，数据版本为 `data-v1-prelim`。以下页码以仓库 PDF 为准，行号链接固定到本次审阅版本。IS、RS、MS 分别表示干预均衡、随机采样、难度匹配的软标签组。IH、RH 是前两者的硬标签对照。D、KL、Brier、Update 越低越好，闭环效用 U 越高越好。

> 本文为对 #40 合入版本的审稿意见，供作者逐项讨论。文中的补充计算用于检查结论的适用范围，未改动论文或锁定实验结果。

## 1 优先修改清单

|优先级|页码和源文|问题与改法|
|---|---|---|
|必改|第 1、10–12 页 [地形结果](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/paper/experiments.tex#L175-L205)|补均匀预测基线。地形上 D 为 **0.1250**，优于表 5 所有模型。IS 的 0.2206 只能说在表 5 所列策略中均值最低。删除“所有模型误差都上升”，把“方差低 15 倍”改为“RS 的样本标准差约为 IS 的 14.8 倍”。|
|必改|第 1、11–12 页 [跨模型比较](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/paper/experiments.tex#L210-L238)|七个均值可以排序。六条相邻比较只存档了三条。将 fully significant hierarchy 改为五组列明的对照在 **3B、seed 17、test** 的四个推断指标上均得到不含零的区间。|
|必改|第 1、7–8、12 页 [更新解读](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/paper/experiments.tex#L89-L112)|删掉 only、uniquely、exactly matches。MS 也接近参考更新，且 RS 的整体 Update 更低。fewshot4 只报告了 AL 上的 ΔP(A)，无法断言它两个方向都失败。|
|必改|第 4 页 [演示样本](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/paper/method.tex#L73)|4 个演示确实均来自训练池，真实状态为 **AL、AL、AH、BL**，缺 BH。去掉覆盖全部四状态的说法。补原始示例顺序、提示词及答案格式，保留本次结果。|
|必改|第 4、12 页 [数据划分](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/paper/method.tex#L44-L48)|完整布局去重成立。去掉未显示的车位置后，少量训练和测试文本相同。披露计数，限定无泄漏的含义，避免承诺所有可见输入均互斥。|
|必改|第 9–10 页 [表 4 注脚及正文](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/paper/experiments.tex#L150-L159)|剔除 RS 的 seed 17 后比较了不同的种子集合。主分析保留全部三对，敏感性分析统一用 23、42 两对，将 D、Update 降幅改为 **61.6% 和 79.5%**，显著性分母改成 2。|
|必改|第 1、10–12 页 [闭环结果](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/paper/experiments.tex#L164-L171)|0.8925 仅为 seed 17 的八策略扫描最高点。默认成本下多种策略同为 100%，由成本反推各组均未直接替人搬箱。删掉用零错误搬箱证明模型更擅长选箱的暗示。|
|建议改|第 5–10 页 [统计方法](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/paper/experiments.tex#L6-L21)|把跨种子标准差、各自的配对区间、区间不含零的次数分开写。各区间最外端点构成的范围不能作为总体 95% 置信区间。标注未进行多重比较校正，避免把 3/3 说成跨种子检验。|
|建议改|第 1、6–9、12 页 [摘要](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/paper/main.tex#L40-L43) 与 [结论](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/paper/limitations.tex#L18-L21)|把 Q1 的方向、Q2 的控制变量和 Q3 的饱和写清。缩短摘要，补充失败边界。|

## 2 核验范围与证据强度

本次审阅逐页查看仓库 PDF，用 Tectonic 从同一提交重新编译，仍为 14 页。编译未见缺失引用、未定义交叉引用或 overfull 警告。两种编译器生成的 PDF 在连字符和字体处理上有差异，逐页小数数值序列一致。正文使用自定义单栏 article 样式，是否满足课程格式需以课程要求为准。

|对象|核验结果|边界|
|---|---|---|
|表 1 和训练|逐项检查 5 个条件、配置、完整训练池及实际截断前缀，核对 38 组训练统计与记录|没有重训或加载模型权重|
|表 2–6|按均值、样本标准差和显著性计数分别计数，共 **324 项**。321 项按展示精度一致，3 项只差末位|fewshot4 只存 6 位小数摘要，不能从逐条推断重新评分|
|汇总文件|主汇总、配对、预算、跨模型四份 CSV 分别比对 913、1,188、336、232 个非空值，合计 **2,669 项**，按各自源精度均一致|预算表先将各次结果舍入到 6 位再汇总。跨模型表的 4B 列为三种子均值，3B 列为单种子|
|单次结果|13 个实验目录 × 3 个评测集，另查 fewshot4。192 个模型与数据集组合，从九个时间格重算 D、Brier、KL，从四状态重算 Update，从分箱重算 ECE，核对 KL 链式分解、熵差和位置偏差|重算使用归档的分组结果。并非所有原始预测都在仓库中|
|统计区间|核对 **1,176** 条比较的均值差和区间是否含零。用失败清单和每族 4 回合重建 **120** 条成功率配对区间，均一致。用 IS 的六位小数明细重建 **156** 条按状态划分的 ΔP(A) 区间，端点最大偏差小于 0.00000015|未归档所有模型的逐族 D、KL、Brier、Update 和逐回合成本，无法独立重抽所有区间。Q1 只可核验已有区间与方向|
|图 1–5|7 个图件与锁定文件逐字节一致。图 1、2、3、5 的 6 个 PDF 由 CSV 重画后也逐字节一致。图 4 从矢量坐标反算 24 个均值、48 个带端点，最大绝对差小于 0.00000006|图件数据准确，若干图注把范围说得过大|
|模拟器复核|按相同配置重建数据，manifest 与仓库一致。所有 39 组 IS 更新文件的逐族参考边际均与复建结果相符。独立计算均匀基线，重放 oracle_ref 和 always_offer 各 480 回合|正式训练机没有提供原始数据逐文件哈希。下文的文本重合、基线和几何统计均标为本次复建结果|

底稿来自 [锁定结果目录](https://github.com/tansir2024-coder/wont-or-cant/tree/7d77d63abf4da67499c47790dca6fb548a85da94/results/final_v1)、[模拟配置](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/configs/sim_v1.yaml)、[参照数据清单](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/results/final_v1/data_manifest.json)、[按族计分](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/src/woc/eval/metrics.py#L38-L157) 及 [bootstrap 实现](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/src/woc/eval/bootstrap.py#L10-L54)。本次新增的诊断均为事后审稿核验，不计入预先计划的检验。

## 3 第 1–5 页　问题、方法与数据划分

### 第 1–3 页　研究问题和机制边界

引言以“朝轻箱走”引出偏好与能力混淆，和 Q1–Q3、闭环动机一致。相关工作对规划、可辨识性、后验监督和辅助决策的衔接基本完整。建议在引言末加一句实际发现，尤其指出 Q1 预期的“过度推断偏好 B”在 direct 上方向相反。现有摘要一次列出四档预算、两套模型、几组排名和多项次要指标，掩盖了该结论。

[方法式 (1)–(4)](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/paper/method.tex#L6-L39) 的状态顺序、7×7 网格、回报 9.5/3.0、移动和拿车成本各 0.5、轻箱 0.4、重箱 0.8/9.0、β=5.5 与代码一致。额外举重成本 8.6 大于偏好奖励差 6.5，算术正确。建议把“exact”统一限定为给定规划器、已知干预和均匀先验下对四状态枚举的参考后验。

**需要补充的可辨识性边界。** 本次复建发现，test 的 4,320 个前缀、terrain 的 2,160 个前缀、rewrite 的 4,320 个前缀中，`q(BL)=q(BH)` 均在 10⁻¹² 内成立。模型可学到 B 条件下应保留对强度的不确定性。不能据此声称四个真实状态都能由行为区分。应强调评价的是后验恢复，尤其是 A 偏好下的能力推断。

### 第 4 页　表 1 和实际训练覆盖

[表 1](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/paper/method.tex#L52-L68) 标明截断前，内容正确。每池 240 × 4 × 3 × 3 = 8,640 个候选前缀。随机组的 75% / 12.5% / 12.5% 是抽样概率。按 [截断代码](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/src/woc/modeling/train.py#L21-L38) 和存档样本数重建 4B 的 800k 输入后，得到以下实际覆盖。

|组别|训练行数|实际 token|不同文本|可见延迟递车的第 3 步|覆盖四状态的族|覆盖全部 12 种状态与车时机的族|
|---|---:|---:|---:|---:|---:|---:|
|IS / IH|3,907|799,857|3,487|442|239/240|29/240|
|RS / RH|3,988|799,944|3,884|159|190/240|0/240|
|MS|3,938|799,978|3,846|361|226/240|0/240|

IS 与 IH、RS 与 RH 分别共享有序文本与选项，适合讨论标签监督。IS 与 RS 还同时改变可见干预数、重复率、状态覆盖和优化步数（489 对 499），因而只能归因于整体采样方案。MS 的前 3,907 条与 IS 的真实状态、步数及八档熵分箱吻合，另多 31 条。建议在表 1 加一列实际样本数，在正文中注明覆盖是训练池设计。

**数据重合范围。** 完整布局签名包含初始车位置，[实现见这里](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/src/woc/sim/world.py#L77-L92)。训练与测试完整签名重合为 0。无车画面不显示该位置，忽略它后，120 个测试族中有 2 个与训练族的起点及 A、B 坐标直接相同，允许旋转反射后为 13 个，再允许 A/B 对换为 32 个。后两个数字表示几何相似，不能当成文本重复率。

- 逐字符比较含选项的可见输入，IS/IH 各有 **4/4,320** 行命中（3 种文本），RS/RH 和 MS 各有 **2/4,320** 行命中（1 种文本）。所有精确命中集中在测试族 `fam0472`。例如训练 `fam0144_BL_delayed_t1` 与测试 `fam0472_BL_none_t1` 同文，参考后验相同。
- 只比较候选项之前的观察历史，IS、RS、MS 分别命中 25、27、26 个测试行。命中统计以测试行去重。未发现由此证明标签外泄或人为接触测试集的证据，也无法直接估计性能影响。
- 保留全部锁定样本。将“防止几何泄漏”限定为完整布局去重，并披露可见前缀重合。若归档方能提供逐族分数，可另报排除 `fam0472` 的敏感性分析，同时保留完整主结果。

**演示和输入。** [demo_ids.json](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/results/final_v1/fewshot4_s17/demo_ids.json) 对应训练池第 8、20、41、54 行，依次为 AL/none/t2、AL/delayed/t3、AH/none/t2、BL/delayed/t3。这里只有三类状态。当前 [标准提示模板](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/src/woc/modeling/prompts.py#L26-L43) 仅包含 direct、multi、train。建议附专用脚本或最终模板、演示答案及顺序。四样本实验只出现在 4B，3B 做了两种零样本提示。

### 第 5 页　训练与控制器

[训练参数](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/configs/train_base.yaml) 与式 (5) 和正文的 LoRA、批量、学习率比例、预热和尾段平均设置相符。38 份记录为 15 个主实验、18 个额外预算和 5 个 3B 适配器，逐次使用 976–7,962 个样本，预算短缺 0–143 token。建议用 matched token caps 表述预算公平性。四个数字的 logits 在不同选项排列下需按各自槽位映射回规范状态，建议 [第 73 行](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/paper/method.tex#L73) 明说这一步。

[控制器配置](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/configs/controller_v1.yaml)、[动作与费用](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/src/woc/controller/closed_loop.py#L89-L183) 和 [复核逻辑](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/src/woc/controller/policy.py#L304-L333) 支持式 (6) 的成功减总成本，问答准确率 90%、最多问一次、最多续跑 15 步、预测融合权重 0.50、温度 2。训练种子变化，控制器的模拟种子固定为 17，按族和状态复用答案与续跑随机流。goal_only 和 ask_first 共用 IS 的预测，仍受训练种子影响。oracle_ref 是使用 q 的同一控制器，不保证每次实现效用都是上界。

## 4 第 5–9 页　统计协议、Q1 与 Q2

### 配对检验的读法

同一训练种子内，先对每个场景族聚合，再对相同的族做左减右，按族有放回抽 5,000 次。按 [代码](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/scripts/score.py#L180-L202) 取排序后第 126 和第 4,875 项作为 95% 百分位区间端点。test 和 rewrite 各 120 族、terrain 60 族、Q1 的 test 子集 44 族。三次训练复用同一组测试族，480 回合也只构成 120 个重采样单位。主表的 ± 表示三次训练的样本标准差。

**k/3 是描述性计数。** 建议明确写出各区间为 pointwise，未对多个指标和对照做联合校正。给出方向，尤其当不同种子指向相反时。三个区间都包含零时，也不能据此断言两模型等价。若要做总体显著性推论，需逐种子逐族原始统计量和预先说明的聚合分析。现阶段列出分种子区间即可。

### 第 6–7 页　Q1 与图 1

[图 1 数据](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/results/final_v1/s17/q1_summary.csv) 描绘诊断子集的边际误差和 CI，未画槽位质量。图题建议注明 44 of 120 families。把位置偏差改引表 2 和 [槽位数据](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/results/final_v1/s17/position_bias.csv)。图中也没有 fewshot4，不能借图为它提供区间。

|提示法|B 偏好超额及 95% CI|低能力短缺及 95% CI|第 2 页 Q1 的答案|
|---|---|---|---|
|direct|−0.4157 [−0.4860, −0.3366]|+0.0703 [−0.0181, +0.1577]|显著低估 B，低能力短缺区间包含零|
|multi|−0.0411 [−0.0867, +0.0071]|+0.0611 [−0.0062, +0.1243]|两个区间均含零|
|fewshot4|−0.0990|+0.1734|只有点估计|

均匀预测的 test D=0.301547、KL=0.661821，低于三种提示法，原文正确。direct 在第 2 槽的均值 41.9%，multi 在第 1 槽的均值 46.8%、获胜频率 76.1%，fewshot4 的位置 TV 为 0.6001、首选 TV 为 0.7446，均与存档相符。仅凭随机排列下的偏差无法识别“近因效应”或证明失败的因果来源。将 two interlocking causes 改为 two observed patterns。

AL 上 multi 的平均 ΔP(A) 为 0.063308，参考为 0.564613，前者约为后者的 11.2%。89% 是这一个均值的**相对短缺**，不能当作三种提示法漏掉 89% 的证据。direct 为 0.009741，fewshot4 为 0.022498，三者都偏小。注意 [前缀构造](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/src/woc/sim/dataset.py#L143-L189) 下 none 与 delayed 早期的 960 对 test 文本及 q 相同，但 480 个延迟回合中 457 个从第 2 到第 3 步改变了候选排列，361 个改变了真值槽位。更新幅度可能受排列影响。若无固定槽位、无车第 3 步等反事实对照，宜称更新诊断。

### 第 7 页　表 2 与配对比较

表 2 的 107 项数值中有两处末位舍入。各列加粗的最优均值正确。下表按 [多种子配对记录](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/results/final_v1/multiseed_paired.csv) 列出主要差值。括号为 3 个种子中区间不含零的次数，误差差值为负有利于左侧，正 U 有利于左侧。

|左减右|ΔD|ΔBrier|ΔKL|ΔUpdate|ΔU|
|---|---:|---:|---:|---:|---:|
|IS − IH|−0.024162 (3)|−0.024824 (3)|−0.082094 (3)|−0.017248 (1)|+0.009361 (2)|
|RS − RH|−0.047656 (3)|−0.051284 (3)|−0.130624 (3)|−0.093807 (3)|−0.000056 (0)|
|IH − RH|−0.025853 (3)|−0.028091 (3)|−0.052940 (3)|−0.068336 (3)|−0.009417 (2)|
|IS − RS|−0.002359 (0)|−0.001632 (0)|−0.004410 (0)|+0.008223 (1)|0.000000 (0)|
|IS − MS|−0.000302 (0)|+0.000649 (0)|−0.001670 (0)|−0.010708 (1)|−0.000486 (2)|

**最稳的对照是 IS − IH。** D 从 0.044003 降到 0.019841，相对降低 54.9%。三次 ΔD 的均值和样本标准差为 −0.024162 ± 0.005318。原文 [第 84 行](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/paper/experiments.tex#L83-L87) 使用的 [−0.0353, −0.0159] 是三段区间的最外端点。建议直接报告以下三个区间，或在正文仅给差值和 3/3。

|训练种子|IS − IH 的 D 及 95% CI|IS − RS 的 D 及 95% CI|
|---|---|---|
|17|−0.030004 [−0.035300, −0.024940]|−0.002417 [−0.004912, +0.000194]|
|23|−0.019603 [−0.023234, −0.015949]|−0.002503 [−0.006125, +0.001231]|
|42|−0.022879 [−0.026443, −0.019304]|−0.002156 [−0.004939, +0.000624]|

**800k 下各有优势。** IS 在 D、KL、位置 TV 上均值最好。RS 在 Update 上最低（0.022874 对 IS 0.031097），三个种子方向均有利于 RS，seed 42 的 IS − RS 区间为 [+0.000126, +0.018545]。MS 的 Brier、ECE、U 最好。没有证据把 800k 的区间跨零归因于“已经饱和”。将该解释标为可能原因，或删掉。

### 第 7–8 页　图 2 与表 3

表 3 **41 项均正确**，图 2 上半图与 [按状态汇总](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/results/final_v1/s17/by_state.csv) 一致。下半图的 8 个 D、12 个 U 对照与 [seed 17 配对文件](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/results/final_v1/s17/paired.csv) 一致。D 横轴受提示基线的大差值支配，IS 与 RS、MS 的区间几乎缩成点。建议另列近零区间或放大微调对照。

|seed 17 的 ΔP(A)|AL|AH|BL|BH|
|---|---:|---:|---:|---:|
|参考更新|+0.565|+0.000|−0.304|−0.292|
|IS|+0.563|−0.010|−0.317|−0.300|
|MS|+0.563|−0.012|−0.316|−0.310|
|RS|+0.543|−0.002|−0.285|−0.272|
|RH|+0.483|−0.004|+0.009|+0.008|

- IS 和 MS 都接近参考值。RH 的 BL、BH 均值接近零，在种子 17 上的区间包含零。可以描述其没有复现明显的负向更新，避免绝对化。direct 在 BL 上已有负向更新 −0.104，区间约为 [−0.178, −0.030]，幅度不足。
- [计算方式](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/src/woc/eval/metrics.py#L535-L570) 按真实状态分组，未筛选转向车、忽略车等动作。不要用这些动作当成分组条件。表中的 ΔP(A) 是一个边际均值，整体 Update 是逐族、逐状态计算的四维变化向量平方误差。两者会出现不同排序。
- 本次另用 [IS 更新记录](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/results/final_v1/s17/updates.csv) 逐族计算 ΔP(A) − Δq(A) 并做 5,000 次配对抽样。seed 17 和 42 的 BL 偏差分别约 −0.01315 [−0.02736, −0.00074]、−0.01275 [−0.02738, −0.00021]。这是**事后、未经多重校正**的检查。它提示把“精确复现”改成“接近”，不能据此宣布稳定偏差。其余组合的判断也应按族配对计算，不能直接用两个单独的均值区间代替差值区间。

### 第 8–9 页　图 3

[位置 TV](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/results/final_v1/s17/position_bias.csv) 从 0.218606 降至三种子均值 0.004544，比值 48.1。用 substantially reduced。IS 与 MS 的平均熵差为 +0.01532、+0.00666，接近参考熵 0.72447。IH 平均熵差甚至仅 −0.00540，但 ECE 仍有 0.06949，说明单靠均值相近不能证明校准。ECE 衡量最高置信度相对模拟真值的校准，D、KL 衡量对参考后验的贴合。

[KL 分解](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/results/final_v1/s17/decomposition.csv) 满足链式关系。IS 三种子均值为 0.0209445 + 0.0346182 = 0.0555627，条件项占比 **62.3%**（均值之比）。图中 seed 17 的对应占比是 **63.7%**，互信息 0.0836 对 0.0826 正确。原图注明了三种子，但和图本身的口径交错，建议图注只写 63.7%，正文另报 62.3%。条件项包含给定目标时的能力分布误差，不能直接当成纯粹的目标与能力耦合误差。

## 5 第 9–11 页　预算、闭环表现与图 4–5

### 表 4 与图 4

表中 56 项均正确。图 4 的阴影带为跨种子 ±1 样本标准差，图中未展示 95% CI。图注中的 12/12 限定在 test D。下列计数均按单个种子的族级配对区间计算。

|预算|IS 的 D|RS 的 D|D 相对降低|D / KL 不含零|Update 不含零方向|
|---|---:|---:|---:|---|---|
|200k|0.100152|0.208514|52.0%|3/3，3/3|IS 3/3|
|400k|0.033334|0.158553|79.0%|3/3，3/3|IS 3/3|
|800k|0.019841|0.022200|10.6%|0/3，0/3|RS 1/3|
|1,600k|0.011549|0.016733|31.0%|3/3，3/3|IS 2/3|

“12/12”是同一组测试族上的数值方向，只有 9 对 D 的区间不含零。第 10 页“asymptotically”外推到了观察范围以外，改成 at the largest tested budget。最大样本标准差约为 0.004425，建议写约 0.0044，避免把四舍五入值写成精确上界。

**400k 的敏感性分析。** [现有脚注](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/paper/experiments.tex#L156-L159) 只从 RS 去掉 seed 17。保留全部种子的主结果，另按同样的两个种子作探索性比较。D 为 0.033432 对 0.087078，降低 **61.6%**。Update 为 0.046848 对 0.228288，降低 **79.5%**。两项均 2/2 不含零。若版面有限，直接删除剔除种子的分析。

**近均匀输出。** [200k seed 42](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/results/final_v1/scale_200000_s42/calibration.csv) 与 [400k seed 17](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/results/final_v1/scale_400000_s17/calibration.csv) 的 RS 平均预测熵为 1.38499、1.38590，接近 ln(4)=1.38629，平均最大概率为 0.25958、0.25600。这支持“有两次接近均匀输出”。不宜仅凭 D 接近均匀基线判定优化崩溃。未预先定义判据时直接给熵和最大概率，并统一用相同预算分母。

### 第 10–11 页　Q3 与图 5

1. **成功与效用要分开。** 主模型 IS 每次均为 480/480，U=0.926917。RS、MS、RH、oracle_ref、always_offer 同为 100%。MS 的 U=0.927403 高于 IS，配对区间 2/3 不含零。IS 与 RS 三个种子的效用差和区间均为零。oracle_ref 的 U=0.928125，相对 IS 的差距虽小，IS − oracle_ref 的 CI 为 [−0.002292, −0.000333]，三次都低于零。摘要宜写 about 0.0012 below。
2. **哪些优势成立。** IS 相对 direct、multi、goal_only、ask_first、always_offer 的净效用依次多 0.010625、0.010708、0.015875、0.019903、0.026917，各 3/3 不含零。相对 IH 的成功率增加 **1.60 个百分点**，3/3 不含零。效用增加 0.009361，2/3 不含零，seed 42 区间 [−0.001917, +0.016208]。相对 direct 的成功率差仅 0.625 个百分点，三个区间均含零。
3. **错误搬箱没有区分度。** 按 [计费规则](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/src/woc/controller/closed_loop.py#L143-L168)，直接搬箱率可由 `(平均成本 − 0.04×询问率 − 0.10×递车率 − 0.25×错搬率) / 0.18` 求得。默认配置下，4B 三次主实验和 3B 的 11 种常规策略反推均为 0。保留零错误率作描述，同时写明直接搬箱未触发。
4. **失败模式可以描述，因果不明。** IH 三次分别失败 10、7、6 回合。23 个失败均为 AL、问过、未递车、最终拿 B。IH 的平均询问率 25.2%，IS 为 0.4%。[失败记录](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/results/final_v1/s17/failures.csv) 没有失败时完整置信度，不能推出“第 2 步过度自信导致过度询问”。可写为“All 23 failed IH episodes involved a question, no cart offer and a final choice of B”，注明是重复场景中的 23 个回合。
5. **高成本仅为点估计。** [扫描实现](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/scripts/score.py#L242-L270) 一次只改变一个价格，共 4+3 个点，默认点重复。只含 8 个策略，缺 MS、RH、ask_first、fewshot4。图 5 的 seed 17 八策略 × 七个价格点均与记录一致，IS 与 RS 在这些点均高于两种零样本提示、goal_only 和 always_offer。高车价 0.20 时三种子均值为 IS 0.892250、IH 0.891639、RS 0.891278、oracle_ref 0.890750。seed 42 时 RS 0.892250 高于 IS 0.892000。没有扫描点的配对区间，图注应写最高观测值并明确策略集合和种子。

## 6 第 10–12 页　迁移与第二个模型

### 表 5　地形与改写

按仓库的 [生成配置](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/configs/sim_v1.yaml) 和种子 17 复建数据，将各前缀的预测固定为四个 0.25。对每族先计算各前缀的四维平方误差均值，再等权平均各族，得到下表。均匀基线的区间来自各族自身重采样，未重建模型相对均匀基线的配对区间。下表用于比较点估计。

|评测集|均匀 D|均匀 KL|4B IS 的 D|4B RS 的 D|4B multi 的 D|3B IS 的 D|
|---|---:|---:|---:|---:|---:|---:|
|test|0.30155|0.66182|0.01984|0.02220|0.37619|0.02782|
|terrain|**0.12497**|**0.27488**|0.22056|0.22891|0.22451|0.24468|
|rewrite|0.30155|0.66182|0.04829|0.03975|0.40424|0.06860|

**地形迁移是本稿最重要的反例。** 均匀预测在地形上的 D 约为 0.1250，按族 bootstrap 95% 区间 [0.0998, 0.1498]。IS 的误差约为其 1.76 倍。表 5 所有模型的地形 D 和表 6 所有模型的地形 D 都高于该基线。IS 的地形 KL=1.01725，也高于 RS 的 0.87075 和 multi 的 0.50302，两组比较在三个种子上均不含零。建议在表 5 加均匀行，并把这一局限放进摘要或结论。

[地形生成器](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/src/woc/sim/dataset.py#L590-L610) 除了加墙，还放宽了通向两个箱子的第一步必须分离的要求。复建的 60 族中，52 族有共同最优首步，37 族最优首步集合完全相同。test 中相应为 0/120。参考平均熵从 0.72447 升到 1.11141，均匀预测因而更接近参考。至少一个目标绕行 ≥2 步的共有 60 族，其中仅 A 33 族、仅 B 24 族、两者均满足 3 族。误差变化不能归因于单一的路径规划能力。

|需要校正的判断|数据支持的版本|
|---|---|
|所有模型地形误差上升|表 5 的五个微调组上升。direct 0.5735 → 0.4638，multi 0.3762 → 0.2245，fewshot4 0.7903 → 0.6154，三个提示组均下降。|
|IS 全面第一|限定为表 5 的 800k 模型取得最低平均 D。相对 RS 的 ΔD=−0.008357，1/3 不含零，seed 23 为 RS 更低。相对 multi 为 −0.003957，三个区间均含零。IS 对 IH 和 direct 的 D 优势各 3/3。对 multi 的 Update 优势也是 3/3。|
|15 倍更小方差|RS 与 IS 的 D 样本标准差比为 14.8248，方差比约 219.8。仅 3 个种子，建议给出两个标准差，避免稳定性定论。|
|跨预算排序也成立|200k 地形 D 为 IS 0.2172、RS 0.1492，三个种子均显著有利于 RS。400k 为 0.2697 对 0.1884。[预算汇总](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/results/final_v1/scaling_multiseed.csv) 中 sig 一列只统计区间不含零的种子数，方向要从单次 paired 文件核实。|
|rewrite 上所有软标签组均显著优于所有硬标签组|已归档的同输入对照 IS−IH、RS−RH 的 D 均 3/3 不含零。MS 对 IH、RH 及两组交叉比较没有对应配对记录。只能把全部六对描述为均值排序。|
|IS 在改写上同样最好|4B 上 **RS 0.039751 优于 IS 0.048294**，IS−RS=+0.008542，三个区间均在零以上。软标签组整体仍明显优于提示法。rewrite 与 test 共享布局、动作、q 和选项顺序，4,320 行一一对应，应称配对措辞扰动。|

### 表 6　Qwen2.5-3B，只有 seed 17

42 个表格数字均正确。IS 的 D 在表内三套评测均值最低，净效用与 RS 并列。根据 [test](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/results/final_v1/qwen25_3b_s17/paired.csv)、[terrain](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/results/final_v1/qwen25_3b_s17/ood_terrain/paired.csv) 和 [rewrite](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/results/final_v1/qwen25_3b_s17/ood_rewrite/paired.csv) 存档，五组列明的比较涉及 D、Brier、KL、Update，逐项核对如下。计数为区间不含零的指标数，不自动表示方向一致。

|对照|test ΔD|test|terrain|rewrite|
|---|---:|---:|---:|---:|
|IS − RS|−0.027874|4/4|1/4|4/4|
|IS − MS|−0.010668|4/4|0/4|2/4|
|IS − IH|−0.034647|4/4|4/4|4/4|
|RS − RH|−0.031666|4/4|3/4|4/4|
|IH − RH|−0.024893|4/4|1/4|2/4|
|合计| |**20/20**|**9/20**|**16/20**|

- test D 的排序成立。六个相邻差值中，IS−MS、IH−RH、multi−direct 有配对检验，**MS−RS、RS−IH、RH−multi** 没有直接检验。请把所有模型“完全显著排序”改为对五个已列对照的描述。不同比较不应靠显著性传递补齐。
- IS 相对 RS、MS、IH 的 D 分别降低 50.0%、27.7%、55.5%，相应 CI [−0.0325, −0.0232]、[−0.0163, −0.0052]、[−0.0396, −0.0298] 与原文一致。将 reduces by −50% 改为 reduces by 50%。IS 对 MS 的 ΔU 为 +0.00075，CI 约 [+0.000125, +0.001542]。IS 对 IH 成功率高 2.08 个百分点，CI [+0.83, +3.54] 个百分点，U 差的区间包含零。
- terrain 上 IS−RS 的 ΔD 约 −0.00285 [−0.02389, +0.01765]，IS−MS 约 −0.00709 [−0.03004, +0.01541]，均包含零。rewrite 的 IS−MS 区间也包含零。应把排名和推断区分开。
- [3B 更新数据](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/results/final_v1/qwen25_3b_s17/flip_summary.csv) 支持 IS 的 AL/BL/BH 为 +0.561/−0.315/−0.299。RS 在 BL/BH 为 −0.048/−0.023，方向正确但幅度偏小。RH 的 AL 为 +0.101 [0.079, 0.124]，仍有正向更新。将 loses 改为 under-updates。3B 只有一档预算、一次训练种子，无法判定未饱和或将差异归因于参数规模。两个模型都在 Qwen 系列内。

## 7 第 12–14 页　局限、引用、数字与排版

### 复现与引用

[局限第 16 行](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/paper/limitations.tex#L15-L16) 把元数据称作 immutable，实际 [记录器](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/src/woc/tracking.py#L67-L75) 将 JSON 写入同名文件。38 次训练只有 33 个不同 exp_id，3B 与 4B 的 5 个 seed 17 主实验同名，目录不同。两者均指向默认写有 4B 的配置路径，训练统计的参数总量可区分两者。建议改成 archived metadata，补充模型 revision、实际加载路径或模型 ID、训练启动参数、提示模板和数据哈希。现有材料可以确认实验分组和已记录的版本，不能单靠归档证明所有历史调参都只发生在验证集。

[多种子总表](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/results/final_v1/multiseed_summary.csv) 中 21 个有推断数据的行，参考熵和两列互信息的均值与标准差未填。逐次文件有 ref_mean_entropy、mi_pred、mi_ref。图和论文数值可从分表核对，建议统一列名，防止空白被当零。另建议保存按族匿名分数、各策略成功与成本，便于独立重算配对区间，无需公开模型权重或原始文本。

参考文献共 **20 条**，编译后的 20 个 bibitem 与文内引用对应。本轮核查了条目和正文的对应关系，并对新增模型引用、关键局限论据回查原始来源。逐篇外部真伪复核的范围限于下列项目。

- [Qwen2.5 Technical Report](https://arxiv.org/abs/2412.15115) 的题名、编号和首次提交年份相符。[Qwen3-4B-Instruct-2507 模型卡](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) 与模型名称相符，建议在 [BibTeX](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/paper/woc-literature.bib#L160-L173) 补官方链接和锁定 revision。
- [Armstrong 与 Mindermann](https://proceedings.neurips.cc/paper_files/paper/2018/hash/d89a66c7c80a29b1bdbab0f2a1a94af8-Abstract.html) 支持未知理性假设下推断偏好的困难，[Zhi-Xuan 等](https://papers.nips.cc/paper_files/paper/2020/hash/df3aebc649f9e3b674eeb790a4da224e-Abstract.html) 支持有限规划与重规划。建议第 12 页避免将这两篇文献作为人类经常改变目标的实证依据。将目标变化单列为本研究没有建模的情形即可。

### 三个末位差异与排版

|页面与行号|项目|原稿|从未舍入的单次数据计算|建议统一显示|
|---|---|---:|---:|---:|
|第 7 页 [表 2](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/paper/experiments.tex#L62)|RS 的 ECE 均值|0.0251|0.025049739|0.0250|
|第 7 页 [表 2](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/paper/experiments.tex#L63)|MS 的 ECE 样本标准差|0.0011|0.001049984|0.0010|
|第 11 页 [表 5](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/paper/experiments.tex#L199)|IH 地形 Update 样本标准差|0.0256|0.025549883|0.0255|

三处可以由先舍入到 6 位、再舍入到 4 位解释，没有改变排名。建议统一从单次高精度值计算后一次性排版。表 2 中 IH 的成功率可写 98.40% ± 0.43 个百分点。goal_only 和 ask_first 的净效用也随训练种子变化，标准差分别约 0.0002、0.0003。将未报告标准差的列在表注说明即可。

- 第 6 页图 1 位于指标列表之前，图题容易让人把 120 当作诊断子集人数。第 8 页图 2 的 D 近零比较需要放大。第 9 页图 3 的七条曲线与小字号图例较密。图 4 的横轴等距代表预算翻倍，建议注明 log₂ spacing。
- 第 7 页表 2 字体偏小，可把槽位列挪至诊断表。第 8–9 页校准段被图 3、表 4 分断，第 10–11 页地形段被图 5 和两张表分断，第 11–12 页 3B 比较长句再被分页。建议缩短摘要、拆段，先在正文引用表格，再让浮动体靠近相关段落。
- 第 13–14 页未发现断题、缺页或问号占位。[当前入口](https://github.com/tansir2024-coder/wont-or-cant/blob/7d77d63abf4da67499c47790dca6fb548a85da94/paper/main.tex#L1-L9) 的 geometry 和标题是便携草稿样式。若课程指定官方样式，再换模板并重新检查页数。这里不对课程页数限制做推断。
