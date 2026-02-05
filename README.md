# 支付系统数据分析项目（0→1）

本项目用于从 0 到 1 搭建支付系统数据分析工程，覆盖平台/代理商/商户三视角，支持交易、费率、佣金、对账、结算、风控、设备等指标。

## 目录结构
```
pay-analytics/
  data/
    raw/            # 原始生成数据
    processed/      # 清洗后数据
  scripts/          # 生成/清洗/指标计算脚本
  reports/          # 输出报告
  configs/          # 参数配置
  tests/            # 指标测试
  metrics/          # 指标字典
```

## 快速开始

1) 创建虚拟环境并安装依赖
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2) 生成模拟数据
```bash
python3 scripts/01_generate_data.py
```

生成的数据会写入 `data/raw/`。

## 下一步计划
- 脚本 02：清洗与一致性校验
- 脚本 03：核心指标计算
- 脚本 04：进阶指标与多视角报表
- HTML 报告输出

