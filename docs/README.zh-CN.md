# DeficitLens 中文概览

同样一段运动，Apple Watch 记录的活动热量与实验室测得的能量消耗会相差多少？DeficitLens 将手表信号与摄氧量对齐，轮流留出一名参与者，用其他人的数据训练校正模型，再检验它对这个人的估计。

在 WEEE 数据集的 17 名参与者、6 类活动中，Series 6 原始读数的平均绝对误差为 1.651 千卡/分钟，校正后为 1.082 千卡/分钟。报告还分活动展示误差，以独立的 Series 8 数据比较设备读数，并计算测量误差会如何改变能量收支情景。[查看完整结果](../artifacts/verified/report.html)

快速体验：

```bash
python -m pip install -e ".[dev]"
deficitlens demo --output artifacts/demo
deficitlens cases
```

四条案例路径分别对应：Series 6 受试者外推基准、Series 8 独立设备一致性审计、本地 Apple
Health 隐私审计，以及多假设减脂误差敏感性分析。案例目录、证据状态、输出和表述边界均可
由 CLI 读取，而不是只写在 README 中。

真实结果、样本量、校验和和运行环境以
[`artifacts/verified/run_manifest.json`](../artifacts/verified/run_manifest.json) 为准；完整方法见
[`methodology.md`](methodology.md)，适用边界见 [`model-card.md`](model-card.md)。

项目已在 [GitHub](https://github.com/limingrui679-design/deficitlens-apple-watch) 公开。独立复现、真实用户和外部采用等项目的登记日期与记录可在[证据台账](../evidence/external-evidence.json)中核对。

在另一项骑行实验中，41 人同时佩戴四款手表，并接受同一台 COSMED K5 的能耗测量。根据其他人的 Apple 数据估计校正量后，Garmin 对留出受试者的误差从每场 65.80 降到 51.93 千卡，Fitbit 的误差却从 30.51 增至 37.56 千卡。同一运动协议下，只按其他受试者的实测中位数预测，误差为 21.04 千卡。这项跨设备比较检验的是仅使用场次能耗的简化方法。[方法与完整结果](device-switch.md)

在 WEEE 17 名参与者的 811 个窗口上，逐人等权时，组合模型相对原始手表的平均绝对误差降低 0.5533 千卡/分钟。在同一组参与者之间重新分配 25% 的权重，最低改善仍为 0.2053 千卡/分钟；达到平局需要重新分配约 45.29% 的权重。[计算方法和原始预测](methodology.md#how-much-can-the-mix-of-people-change-a-model-comparison)
