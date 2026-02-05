import json
import random
from pathlib import Path
from datetime import timedelta

import numpy as np
import pandas as pd

# =========================
# 读取配置 & 随机种子
# =========================
CONFIG_PATH = Path(__file__).resolve().parents[1] / "configs" / "params.json"
config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))

seed = config["seed"]
random.seed(seed)
np.random.seed(seed)

# =========================
# 公共辅助函数
# =========================

def random_datetimes(start, end, n):
    """生成 n 个随机时间点，均匀分布在 [start, end] 之间。"""
    start_ts = pd.Timestamp(start).value // 10**9
    end_ts = pd.Timestamp(end).value // 10**9
    ts = np.random.randint(start_ts, end_ts, size=n)
    return pd.to_datetime(ts, unit="s")


def pick(seq, n):
    """从序列中随机取 n 个元素。"""
    return np.random.choice(seq, size=n)


def rand_range(low, high, n):
    """在 [low, high] 区间内生成 n 个随机浮点数。"""
    return np.random.uniform(low, high, size=n)


# =========================
# 1) 生成 代理商 / 商户 / 门店 / 设备
# =========================
counts = config["counts"]
start_date = config["date_range"]["start"]
end_date = config["date_range"]["end"]

agents_n = counts["agents"]
merchants_n = counts["merchants"]

agents = pd.DataFrame({
    "agent_id": [f"A{idx:04d}" for idx in range(1, agents_n + 1)],
    "agent_name": [f"代理商{idx:02d}" for idx in range(1, agents_n + 1)],
    "tier": pick(["A", "B", "C"], agents_n),
    "city": pick(config["cities"], agents_n),
    "created_at": random_datetimes(start_date, end_date, agents_n)
})

# 每个商户随机绑定一个代理商
merchant_agent = pick(agents["agent_id"].values, merchants_n)

merchants = pd.DataFrame({
    "merchant_id": [f"M{idx:05d}" for idx in range(1, merchants_n + 1)],
    "agent_id": merchant_agent,
    "category": pick(config["categories"], merchants_n),
    "status": pick(["active", "inactive"], merchants_n),
    "created_at": random_datetimes(start_date, end_date, merchants_n)
})

# 门店：每个商户 1~N 家
store_min, store_max = counts["stores_per_merchant"]
stores = []
store_id = 1
for merchant_id in merchants["merchant_id"]:
    n = np.random.randint(store_min, store_max + 1)
    for _ in range(n):
        stores.append({
            "store_id": f"S{store_id:06d}",
            "merchant_id": merchant_id,
            "city": random.choice(config["cities"]),
            "status": random.choice(["active", "inactive"]),
            "created_at": random_datetimes(start_date, end_date, 1)[0]
        })
        store_id += 1
stores = pd.DataFrame(stores)

# 设备：每个门店 1~N 台
device_min, device_max = counts["devices_per_store"]
devices = []
device_id = 1
for _, row in stores.iterrows():
    n = np.random.randint(device_min, device_max + 1)
    for _ in range(n):
        devices.append({
            "device_id": f"D{device_id:07d}",
            "store_id": row["store_id"],
            "merchant_id": row["merchant_id"],
            "device_type": random.choice(config["device_types"]),
            "status": random.choice(["active", "inactive", "repair"]),
            "bind_time": random_datetimes(start_date, end_date, 1)[0]
        })
        device_id += 1
devices = pd.DataFrame(devices)

# =========================
# 2) 费率 & 佣金配置
# =========================
# 商户费率（MDR）与通道成本率
merchants["mdr_rate"] = rand_range(*config["merchant_fee_rate_range"], merchants_n)
merchants["channel_cost_rate"] = rand_range(*config["channel_cost_rate_range"], merchants_n)
merchants["settlement_t"] = pick([0, 1, 2], merchants_n)

# 代理商佣金比例
agents["commission_rate"] = rand_range(*config["agent_commission_rate_range"], agents_n)

fee_plans = merchants[["merchant_id", "mdr_rate", "channel_cost_rate", "settlement_t"]].copy()

# =========================
# 3) 生成支付订单
# =========================
payments_n = counts["payments"]

# 从设备池随机采样，确保商户/门店/设备链路一致
sample_idx = np.random.choice(len(devices), size=payments_n)
selected_devices = devices.iloc[sample_idx].reset_index(drop=True)

payments = pd.DataFrame({
    "payment_id": [f"P{idx:09d}" for idx in range(1, payments_n + 1)],
    "merchant_id": selected_devices["merchant_id"],
    "store_id": selected_devices["store_id"],
    "device_id": selected_devices["device_id"],
    "channel": pick(config["channels"], payments_n),
    "method": pick(config["methods"], payments_n),
    "city": pick(config["cities"], payments_n),
    "bank": pick(config["banks"], payments_n),
    "amount": rand_range(*config["amount_range"], payments_n).round(2),
    "pay_time": random_datetimes(start_date, end_date, payments_n)
})

# 支付状态
success_rate = config["rates"]["success"]
payments["status"] = np.where(np.random.rand(payments_n) < success_rate, "success", "failed")

# 失败原因
fail_reasons = ["余额不足", "风控拒绝", "通道超时", "系统异常"]
payments["fail_reason"] = np.where(
    payments["status"] == "failed",
    pick(fail_reasons, payments_n),
    None
)

# 合并费率配置
payments = payments.merge(merchants[["merchant_id", "mdr_rate", "channel_cost_rate", "agent_id"]], on="merchant_id", how="left")

# 手续费 / 通道成本 / 平台收入 / 商户净额
payments["merchant_fee"] = (payments["amount"] * payments["mdr_rate"]).round(2)
payments["channel_cost"] = (payments["amount"] * payments["channel_cost_rate"]).round(2)
payments["platform_revenue"] = (payments["merchant_fee"] - payments["channel_cost"]).round(2)
payments["net"] = (payments["amount"] - payments["merchant_fee"]).round(2)

# 失败订单的金额全部归零
fail_mask = payments["status"] == "failed"
payments.loc[fail_mask, ["merchant_fee", "channel_cost", "platform_revenue", "net"]] = 0

# =========================
# 4) 退款 & 拒付
# =========================
refund_rate = config["rates"]["refund"]
chargeback_rate = config["rates"]["chargeback"]

success_payments = payments[payments["status"] == "success"].copy()
refund_count = int(len(success_payments) * refund_rate)
chargeback_count = int(len(success_payments) * chargeback_rate)

refund_samples = success_payments.sample(refund_count, random_state=seed) if refund_count > 0 else success_payments.head(0)
chargeback_samples = success_payments.sample(chargeback_count, random_state=seed + 1) if chargeback_count > 0 else success_payments.head(0)

refunds = pd.DataFrame({
    "refund_id": [f"R{idx:08d}" for idx in range(1, len(refund_samples) + 1)],
    "payment_id": refund_samples["payment_id"].values,
    "refund_amount": (refund_samples["amount"] * rand_range(0.2, 1.0, len(refund_samples))).round(2),
    "refund_time": refund_samples["pay_time"].values + pd.to_timedelta(np.random.randint(1, 10, len(refund_samples)), unit="D"),
    "reason": pick(["用户主动", "商户拒单", "系统异常"], len(refund_samples))
})

chargebacks = pd.DataFrame({
    "chargeback_id": [f"C{idx:08d}" for idx in range(1, len(chargeback_samples) + 1)],
    "payment_id": chargeback_samples["payment_id"].values,
    "chargeback_amount": (chargeback_samples["amount"] * rand_range(0.5, 1.0, len(chargeback_samples))).round(2),
    "chargeback_time": chargeback_samples["pay_time"].values + pd.to_timedelta(np.random.randint(5, 20, len(chargeback_samples)), unit="D"),
    "result": pick(["win", "lose", "pending"], len(chargeback_samples))
})

# =========================
# 5) 佣金 & 钱包流水
# =========================
agent_rate_map = agents.set_index("agent_id")["commission_rate"].to_dict()
payments["agent_commission_rate"] = payments["agent_id"].map(agent_rate_map)
payments["agent_commission"] = (payments["merchant_fee"] * payments["agent_commission_rate"]).round(2)

# 钱包流水：按天归集佣金
wallet_daily = payments.groupby(["agent_id", payments["pay_time"].dt.date]).agg(
    commission=("agent_commission", "sum")
).reset_index().rename(columns={"pay_time": "date"})

wallet_ledger = pd.DataFrame({
    "ledger_id": [f"L{idx:09d}" for idx in range(1, len(wallet_daily) + 1)],
    "agent_id": wallet_daily["agent_id"],
    "date": wallet_daily["date"],
    "type": "commission",
    "amount": wallet_daily["commission"].round(2)
})

# 随机提现
withdrawals = wallet_ledger.sample(frac=0.15, random_state=seed + 2).copy()
withdrawals = withdrawals.rename(columns={"ledger_id": "withdraw_id", "date": "apply_time", "amount": "withdraw_amount"})
withdrawals["status"] = pick(["success", "failed", "pending"], len(withdrawals))

# =========================
# 6) 结算 & 对账
# =========================
# 计算每笔交易的结算日期
settle_map = merchants.set_index("merchant_id")["settlement_t"].to_dict()
payments["settle_date"] = payments["pay_time"].dt.date + payments["merchant_id"].map(settle_map).apply(lambda x: timedelta(days=int(x)))

# 将退款金额映射回支付单
refund_map = refunds.groupby("payment_id")["refund_amount"].sum().to_dict()
payments["refund_amount"] = payments["payment_id"].map(refund_map).fillna(0)

# 商户可结算金额（净额减退款）
payments["settle_amount"] = (payments["net"] - payments["refund_amount"]).round(2)

settlements = payments.groupby(["merchant_id", "settle_date"]).agg(
    settle_amount=("settle_amount", "sum"),
    orders=("payment_id", "count")
).reset_index()
settlements["settle_id"] = [f"ST{idx:08d}" for idx in range(1, len(settlements) + 1)]

# 对账：按通道+日期聚合，模拟差异
payments["pay_date"] = payments["pay_time"].dt.date
recon = payments.groupby(["channel", "pay_date"]).agg(
    platform_amount=("amount", "sum")
).reset_index()
recon["channel_amount"] = (recon["platform_amount"] * rand_range(0.995, 1.005, len(recon))).round(2)
recon["diff"] = (recon["platform_amount"] - recon["channel_amount"]).round(2)
recon["recon_id"] = [f"RC{idx:08d}" for idx in range(1, len(recon) + 1)]

# =========================
# 7) 风控事件 & 审计日志
# =========================
# 风控事件：高金额 & 高频
risk_events = payments[(payments["amount"] > 3000) & (payments["status"] == "success")].copy()
risk_events = risk_events.sample(frac=0.05, random_state=seed + 3) if len(risk_events) > 0 else risk_events
risk_events = pd.DataFrame({
    "risk_id": [f"RK{idx:08d}" for idx in range(1, len(risk_events) + 1)],
    "payment_id": risk_events["payment_id"].values,
    "risk_type": pick(["大额交易", "频繁交易", "设备异常"], len(risk_events)),
    "risk_time": risk_events["pay_time"].values
})

# 审计日志：模拟关键配置变更
logs = []
for i in range(200):
    logs.append({
        "log_id": f"AL{i:07d}",
        "actor": random.choice(["平台管理员", "代理管理员", "商户管理员"]),
        "action": random.choice(["修改费率", "新增设备", "调整风控", "创建账号", "重置密钥"]),
        "time": random_datetimes(start_date, end_date, 1)[0]
    })

audit_logs = pd.DataFrame(logs)

# =========================
# 8) 输出到 data/raw
# =========================
output_dir = Path(__file__).resolve().parents[1] / "data" / "raw"
output_dir.mkdir(parents=True, exist_ok=True)

agents.to_csv(output_dir / "agents.csv", index=False)
merchants.to_csv(output_dir / "merchants.csv", index=False)
stores.to_csv(output_dir / "stores.csv", index=False)
devices.to_csv(output_dir / "devices.csv", index=False)
fee_plans.to_csv(output_dir / "fee_plans.csv", index=False)

payments.to_csv(output_dir / "payments.csv", index=False)
refunds.to_csv(output_dir / "refunds.csv", index=False)
chargebacks.to_csv(output_dir / "chargebacks.csv", index=False)

wallet_ledger.to_csv(output_dir / "wallet_ledger.csv", index=False)
withdrawals.to_csv(output_dir / "withdrawals.csv", index=False)
settlements.to_csv(output_dir / "settlements.csv", index=False)
recon.to_csv(output_dir / "reconciliations.csv", index=False)

risk_events.to_csv(output_dir / "risk_events.csv", index=False)
audit_logs.to_csv(output_dir / "audit_logs.csv", index=False)

print("数据已生成：", output_dir)
