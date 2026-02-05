import pandas as pd
import numpy as np
from pathlib import Path

PROCESSED = Path(__file__).resolve().parents[1] / "data" / "processed"
REPORTS = Path(__file__).resolve().parents[1] / "reports"
REPORTS.mkdir(parents=True, exist_ok=True)

# =========================
# 读取数据
# =========================
payments = pd.read_csv(PROCESSED / "payments.csv")
refunds = pd.read_csv(PROCESSED / "refunds.csv")
chargebacks = pd.read_csv(PROCESSED / "chargebacks.csv")
settlements = pd.read_csv(PROCESSED / "settlements.csv")
recon = pd.read_csv(PROCESSED / "reconciliations.csv")

devices = pd.read_csv(PROCESSED / "devices.csv")
merchants = pd.read_csv(PROCESSED / "merchants.csv")
agents = pd.read_csv(PROCESSED / "agents.csv")

wallet_ledger = pd.read_csv(PROCESSED / "wallet_ledger.csv")
withdrawals = pd.read_csv(PROCESSED / "withdrawals.csv")

risk_events = pd.read_csv(PROCESSED / "risk_events.csv")
audit_logs = pd.read_csv(PROCESSED / "audit_logs.csv")

# 时间字段
payments["pay_time"] = pd.to_datetime(payments["pay_time"], errors="coerce")
refunds["refund_time"] = pd.to_datetime(refunds["refund_time"], errors="coerce")
chargebacks["chargeback_time"] = pd.to_datetime(chargebacks["chargeback_time"], errors="coerce")
settlements["settle_date"] = pd.to_datetime(settlements["settle_date"], errors="coerce")
recon["pay_date"] = pd.to_datetime(recon["pay_date"], errors="coerce")

# =========================
# 交易增强字段
# =========================
refund_amount = refunds.groupby("payment_id")["refund_amount"].sum()
chargeback_amount = chargebacks.groupby("payment_id")["chargeback_amount"].sum()

payments["refund_amount"] = payments["payment_id"].map(refund_amount).fillna(0)
payments["chargeback_amount"] = payments["payment_id"].map(chargeback_amount).fillna(0)

payments["is_success"] = payments["status"] == "success"
payments["is_refund"] = payments["refund_amount"] > 0
payments["is_chargeback"] = payments["chargeback_amount"] > 0

# 退款后的净额
payments["net_after_refund"] = (payments["net"] - payments["refund_amount"]).clip(lower=0)

# =========================
# 1. 交易质量与稳定性
# =========================
# 失败原因分布
fail_reason = payments[payments["status"] == "failed"]["fail_reason"].value_counts().reset_index()
fail_reason.columns = ["fail_reason", "count"]

# 成功率按渠道/方法/城市/银行
success_by_channel = payments.groupby("channel").apply(lambda d: d["is_success"].mean()).reset_index(name="success_rate")
success_by_method = payments.groupby("method").apply(lambda d: d["is_success"].mean()).reset_index(name="success_rate")
success_by_city = payments.groupby("city").apply(lambda d: d["is_success"].mean()).reset_index(name="success_rate")
success_by_bank = payments.groupby("bank").apply(lambda d: d["is_success"].mean()).reset_index(name="success_rate")

# 成功率按小时
payments["hour"] = payments["pay_time"].dt.hour
success_by_hour = payments.groupby("hour").apply(lambda d: d["is_success"].mean()).reset_index(name="success_rate")

# =========================
# 2. 退款与争议
# =========================
# 退款与支付关联
refund_detail = refunds.merge(payments[["payment_id", "pay_time", "channel", "method", "amount"]], on="payment_id", how="left")
refund_detail["refund_delay_days"] = (refund_detail["refund_time"] - refund_detail["pay_time"]).dt.total_seconds() / 86400

# 退款原因分布
refund_reason = refund_detail["reason"].value_counts().reset_index()
refund_reason.columns = ["reason", "count"]

# 部分退款占比
partial_refund_rate = (refund_detail["refund_amount"] < refund_detail["amount"]).mean() if len(refund_detail) else 0

# 退款按渠道
refund_by_channel = refund_detail.groupby("channel").agg(
    refund_orders=("payment_id", "count"),
    refund_amount=("refund_amount", "sum"),
    avg_refund_delay_days=("refund_delay_days", "mean")
).reset_index()

# 拒付结果
chargeback_result = chargebacks["result"].value_counts().reset_index()
chargeback_result.columns = ["result", "count"]

# 拒付率（全成功订单）
chargeback_rate = payments["is_chargeback"].mean() if len(payments) else 0

# =========================
# 3. 通道成本与净成功率
# =========================
channel_quality = payments.groupby("channel").agg(
    orders=("payment_id", "count"),
    success_orders=("is_success", "sum"),
    gmv_net=("net_after_refund", "sum"),
    channel_cost=("channel_cost", "sum"),
    refund_rate=("is_refund", "mean"),
    chargeback_rate=("is_chargeback", "mean")
).reset_index()
channel_quality["success_rate"] = channel_quality["success_orders"] / channel_quality["orders"]
channel_quality["cost_per_success"] = channel_quality["channel_cost"] / channel_quality["success_orders"]

# =========================
# 4. 商户集中度与贡献
# =========================
merchant_gmv = payments[payments["is_success"]].groupby("merchant_id")["net_after_refund"].sum().reset_index()
merchant_gmv = merchant_gmv.sort_values("net_after_refund", ascending=False)

if len(merchant_gmv) > 0:
    top10_share = merchant_gmv.head(10)["net_after_refund"].sum() / merchant_gmv["net_after_refund"].sum()
else:
    top10_share = 0

merchant_concentration = pd.DataFrame({"top10_gmv_share": [round(top10_share, 4)]})

# 代理贡献度
agent_gmv = payments[payments["is_success"]].groupby("agent_id")["net_after_refund"].sum().reset_index()
agent_gmv["share"] = agent_gmv["net_after_refund"] / agent_gmv["net_after_refund"].sum()

# =========================
# 5. 结算与对账
# =========================
# 结算周期（付款到结算的平均天数）
if "settle_date" in payments.columns:
    # payments 内没有 settle_date，改用 settlements 表估算
    settle_cycle_avg = np.nan
else:
    settle_cycle_avg = np.nan

recon_diff_rate = (recon["diff"].abs().sum() / recon["platform_amount"].sum()) if recon["platform_amount"].sum() > 0 else 0

# =========================
# 6. 设备与风控
# =========================
active_devices = devices[devices["status"] == "active"]
device_active_rate = len(active_devices) / len(devices) if len(devices) else 0

device_output = payments[payments["is_success"]].groupby("device_id")["net_after_refund"].sum().reset_index()

risk_counts = risk_events["risk_type"].value_counts().reset_index()
risk_counts.columns = ["risk_type", "count"]

# =========================
# 7. 审计日志
# =========================
audit_action = audit_logs["action"].value_counts().reset_index()
audit_action.columns = ["action", "count"]

# =========================
# 8. 提现
# =========================
withdrawal_summary = withdrawals.groupby("status").size().reset_index(name="count")

# =========================
# 输出 CSV
# =========================
fail_reason.to_csv(REPORTS / "adv_fail_reason.csv", index=False)
success_by_channel.to_csv(REPORTS / "adv_success_by_channel.csv", index=False)
success_by_method.to_csv(REPORTS / "adv_success_by_method.csv", index=False)
success_by_city.to_csv(REPORTS / "adv_success_by_city.csv", index=False)
success_by_bank.to_csv(REPORTS / "adv_success_by_bank.csv", index=False)
success_by_hour.to_csv(REPORTS / "adv_success_by_hour.csv", index=False)

refund_reason.to_csv(REPORTS / "adv_refund_reason.csv", index=False)
refund_by_channel.to_csv(REPORTS / "adv_refund_by_channel.csv", index=False)
chargeback_result.to_csv(REPORTS / "adv_chargeback_result.csv", index=False)

channel_quality.to_csv(REPORTS / "adv_channel_quality.csv", index=False)
merchant_concentration.to_csv(REPORTS / "adv_merchant_concentration.csv", index=False)
agent_gmv.to_csv(REPORTS / "adv_agent_contribution.csv", index=False)

risk_counts.to_csv(REPORTS / "adv_risk_counts.csv", index=False)
audit_action.to_csv(REPORTS / "adv_audit_action.csv", index=False)
withdrawal_summary.to_csv(REPORTS / "adv_withdrawal_summary.csv", index=False)

pd.DataFrame({"partial_refund_rate": [partial_refund_rate], "chargeback_rate": [chargeback_rate], "device_active_rate": [device_active_rate], "recon_diff_rate": [recon_diff_rate]}).to_csv(REPORTS / "adv_summary.csv", index=False)

print("进阶指标输出完成：", REPORTS)
