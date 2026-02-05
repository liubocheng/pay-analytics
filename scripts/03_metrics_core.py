import pandas as pd
import numpy as np
from pathlib import Path

PROCESSED = Path(__file__).resolve().parents[1] / "data" / "processed"
REPORTS = Path(__file__).resolve().parents[1] / "reports"
REPORTS.mkdir(parents=True, exist_ok=True)

# =========================
# 读取数据
# =========================
agents = pd.read_csv(PROCESSED / "agents.csv")
merchants = pd.read_csv(PROCESSED / "merchants.csv")
stores = pd.read_csv(PROCESSED / "stores.csv")
devices = pd.read_csv(PROCESSED / "devices.csv")

payments = pd.read_csv(PROCESSED / "payments.csv")
refunds = pd.read_csv(PROCESSED / "refunds.csv")
chargebacks = pd.read_csv(PROCESSED / "chargebacks.csv")

wallet_ledger = pd.read_csv(PROCESSED / "wallet_ledger.csv")
withdrawals = pd.read_csv(PROCESSED / "withdrawals.csv")
settlements = pd.read_csv(PROCESSED / "settlements.csv")
recon = pd.read_csv(PROCESSED / "reconciliations.csv")

risk_events = pd.read_csv(PROCESSED / "risk_events.csv")

# 时间字段转换
for col in ["pay_time"]:
    payments[col] = pd.to_datetime(payments[col])
for col in ["refund_time"]:
    if col in refunds.columns:
        refunds[col] = pd.to_datetime(refunds[col])
for col in ["chargeback_time"]:
    if col in chargebacks.columns:
        chargebacks[col] = pd.to_datetime(chargebacks[col])
for col in ["settle_date"]:
    if col in settlements.columns:
        settlements[col] = pd.to_datetime(settlements[col])

# =========================
# 交易数据增强
# =========================
refund_amount = refunds.groupby("payment_id")["refund_amount"].sum()
chargeback_amount = chargebacks.groupby("payment_id")["chargeback_amount"].sum()

payments["refund_amount"] = payments["payment_id"].map(refund_amount).fillna(0)
payments["chargeback_amount"] = payments["payment_id"].map(chargeback_amount).fillna(0)

payments["is_success"] = payments["status"] == "success"
payments["is_refund"] = payments["refund_amount"] > 0
payments["is_chargeback"] = payments["chargeback_amount"] > 0

# 退款后的净额（避免负数）
payments["net_after_refund"] = (payments["net"] - payments["refund_amount"]).clip(lower=0)

# =========================
# 计算通用指标
# =========================

def compute_metrics(df_scope, devices_scope=None, scope_name="platform"):
    """计算核心 + 进阶指标（适用于平台/代理/商户）"""
    total_orders = len(df_scope)
    success_orders = df_scope["is_success"].sum()

    gmv_gross = df_scope.loc[df_scope["is_success"], "amount"].sum()
    gmv_net = df_scope.loc[df_scope["is_success"], "net_after_refund"].sum()

    refund_orders = df_scope["is_refund"].sum()
    refund_amount = df_scope["refund_amount"].sum()

    chargeback_orders = df_scope["is_chargeback"].sum()
    chargeback_amount = df_scope["chargeback_amount"].sum()

    success_rate = success_orders / total_orders if total_orders else 0
    refund_rate = refund_orders / success_orders if success_orders else 0
    chargeback_rate = chargeback_orders / success_orders if success_orders else 0

    aov = gmv_net / success_orders if success_orders else 0

    # 收入结构（平台收入、通道成本、代理佣金、商户净额）
    platform_revenue = df_scope["platform_revenue"].sum()
    channel_cost = df_scope["channel_cost"].sum()
    agent_commission = df_scope["agent_commission"].sum()
    merchant_net = df_scope["net_after_refund"].sum()

    # 设备效率
    device_active_rate = None
    device_output = None
    if devices_scope is not None and len(devices_scope) > 0:
        active_devices = df_scope["device_id"].nunique()
        device_active_rate = active_devices / len(devices_scope) if len(devices_scope) else 0
        device_output = gmv_net / active_devices if active_devices else 0

    # 风控事件
    risk_count = risk_events[risk_events["payment_id"].isin(df_scope["payment_id"])].shape[0]
    risk_rate = risk_count / success_orders if success_orders else 0

    return {
        "scope": scope_name,
        "total_orders": total_orders,
        "success_orders": success_orders,
        "success_rate": round(success_rate, 4),
        "gmv_gross": round(gmv_gross, 2),
        "gmv_net": round(gmv_net, 2),
        "aov": round(aov, 2),
        "refund_rate": round(refund_rate, 4),
        "refund_amount": round(refund_amount, 2),
        "chargeback_rate": round(chargeback_rate, 4),
        "chargeback_amount": round(chargeback_amount, 2),
        "platform_revenue": round(platform_revenue, 2),
        "channel_cost": round(channel_cost, 2),
        "agent_commission": round(agent_commission, 2),
        "merchant_net": round(merchant_net, 2),
        "device_active_rate": round(device_active_rate, 4) if device_active_rate is not None else None,
        "device_output": round(device_output, 2) if device_output is not None else None,
        "risk_event_rate": round(risk_rate, 4)
    }

# =========================
# 平台维度指标
# =========================
platform_metrics = compute_metrics(payments, devices, "platform")

# 渠道成功率
channel_metrics = payments.groupby("channel").apply(
    lambda d: pd.Series({
        "orders": len(d),
        "success_rate": d["is_success"].mean(),
        "refund_rate": d["is_refund"].mean(),
        "chargeback_rate": d["is_chargeback"].mean(),
        "gmv_net": d.loc[d["is_success"], "net_after_refund"].sum()
    })
).reset_index()

# =========================
# 代理商维度指标
# =========================
agent_metrics = []
for agent_id, group in payments.groupby("agent_id"):
    devices_scope = devices[devices["merchant_id"].isin(group["merchant_id"])]
    agent_metrics.append(compute_metrics(group, devices_scope, agent_id))
agent_metrics = pd.DataFrame(agent_metrics)

# =========================
# 商户维度指标
# =========================
merchant_metrics = []
for merchant_id, group in payments.groupby("merchant_id"):
    devices_scope = devices[devices["merchant_id"] == merchant_id]
    merchant_metrics.append(compute_metrics(group, devices_scope, merchant_id))
merchant_metrics = pd.DataFrame(merchant_metrics)

# =========================
# 结算与对账指标（平台）
# =========================
if "settle_date" in settlements.columns:
    settlements["settle_date"] = pd.to_datetime(settlements["settle_date"])
    settlements["delay_days"] = (settlements["settle_date"] - settlements["settle_date"].min()).dt.days
    settle_cycle_avg = settlements["delay_days"].mean()
else:
    settle_cycle_avg = np.nan

recon_metrics = {
    "recon_diff_sum": recon["diff"].sum(),
    "recon_diff_rate": (recon["diff"].abs().sum() / recon["platform_amount"].sum()) if recon["platform_amount"].sum() > 0 else 0
}

# =========================
# 输出报告
# =========================

pd.DataFrame([platform_metrics]).to_csv(REPORTS / "platform_metrics.csv", index=False)
channel_metrics.to_csv(REPORTS / "channel_metrics.csv", index=False)
agent_metrics.to_csv(REPORTS / "agent_metrics.csv", index=False)
merchant_metrics.to_csv(REPORTS / "merchant_metrics.csv", index=False)

pd.DataFrame([{
    "settle_cycle_avg_days": round(settle_cycle_avg, 2),
    "recon_diff_sum": round(recon_metrics["recon_diff_sum"], 2),
    "recon_diff_rate": round(recon_metrics["recon_diff_rate"], 4)
}]).to_csv(REPORTS / "settlement_recon_metrics.csv", index=False)

print("指标计算完成，报告输出：", REPORTS)
