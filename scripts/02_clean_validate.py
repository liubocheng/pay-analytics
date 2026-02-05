import pandas as pd
from pathlib import Path

RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"
OUT_DIR = Path(__file__).resolve().parents[1] / "data" / "processed"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# =========================
# 读取数据
# =========================
agents = pd.read_csv(RAW_DIR / "agents.csv")
merchants = pd.read_csv(RAW_DIR / "merchants.csv")
stores = pd.read_csv(RAW_DIR / "stores.csv")
devices = pd.read_csv(RAW_DIR / "devices.csv")
fee_plans = pd.read_csv(RAW_DIR / "fee_plans.csv")

payments = pd.read_csv(RAW_DIR / "payments.csv")
refunds = pd.read_csv(RAW_DIR / "refunds.csv")
chargebacks = pd.read_csv(RAW_DIR / "chargebacks.csv")

wallet_ledger = pd.read_csv(RAW_DIR / "wallet_ledger.csv")
withdrawals = pd.read_csv(RAW_DIR / "withdrawals.csv")
settlements = pd.read_csv(RAW_DIR / "settlements.csv")
recon = pd.read_csv(RAW_DIR / "reconciliations.csv")

risk_events = pd.read_csv(RAW_DIR / "risk_events.csv")
audit_logs = pd.read_csv(RAW_DIR / "audit_logs.csv")

# =========================
# 类型转换（日期）
# =========================

def to_datetime(df, cols):
    for c in cols:
        if c in df.columns:
            df[c] = pd.to_datetime(df[c], errors="coerce")
    return df

agents = to_datetime(agents, ["created_at"])
merchants = to_datetime(merchants, ["created_at"])
stores = to_datetime(stores, ["created_at"])
devices = to_datetime(devices, ["bind_time"])

payments = to_datetime(payments, ["pay_time"])
refunds = to_datetime(refunds, ["refund_time"])
chargebacks = to_datetime(chargebacks, ["chargeback_time"])

wallet_ledger = to_datetime(wallet_ledger, ["date"])
withdrawals = to_datetime(withdrawals, ["apply_time"])
settlements = to_datetime(settlements, ["settle_date"])
recon = to_datetime(recon, ["pay_date"])

risk_events = to_datetime(risk_events, ["risk_time"])
audit_logs = to_datetime(audit_logs, ["time"])

# =========================
# 去重（按主键）
# =========================

def dedupe(df, key):
    before = len(df)
    df = df.drop_duplicates(subset=[key])
    after = len(df)
    return df, before - after

loss = {}

agents, loss["agents_dup"] = dedupe(agents, "agent_id")
merchants, loss["merchants_dup"] = dedupe(merchants, "merchant_id")
stores, loss["stores_dup"] = dedupe(stores, "store_id")
devices, loss["devices_dup"] = dedupe(devices, "device_id")
fee_plans, loss["fee_plans_dup"] = dedupe(fee_plans, "merchant_id")

payments, loss["payments_dup"] = dedupe(payments, "payment_id")
refunds, loss["refunds_dup"] = dedupe(refunds, "refund_id")
chargebacks, loss["chargebacks_dup"] = dedupe(chargebacks, "chargeback_id")

wallet_ledger, loss["wallet_ledger_dup"] = dedupe(wallet_ledger, "ledger_id")
withdrawals, loss["withdrawals_dup"] = dedupe(withdrawals, "withdraw_id")
settlements, loss["settlements_dup"] = dedupe(settlements, "settle_id")
recon, loss["recon_dup"] = dedupe(recon, "recon_id")

risk_events, loss["risk_events_dup"] = dedupe(risk_events, "risk_id")
audit_logs, loss["audit_logs_dup"] = dedupe(audit_logs, "log_id")

# =========================
# 关联完整性校验
# =========================

def fk_filter(df, key, ref, name):
    before = len(df)
    df = df[df[key].isin(ref)]
    after = len(df)
    loss[name] = before - after
    return df

merchants = fk_filter(merchants, "agent_id", set(agents["agent_id"]), "merchants_fk_agent")
stores = fk_filter(stores, "merchant_id", set(merchants["merchant_id"]), "stores_fk_merchant")
devices = fk_filter(devices, "store_id", set(stores["store_id"]), "devices_fk_store")

payments = fk_filter(payments, "merchant_id", set(merchants["merchant_id"]), "payments_fk_merchant")
payments = fk_filter(payments, "store_id", set(stores["store_id"]), "payments_fk_store")
payments = fk_filter(payments, "device_id", set(devices["device_id"]), "payments_fk_device")

refunds = fk_filter(refunds, "payment_id", set(payments["payment_id"]), "refunds_fk_payment")
chargebacks = fk_filter(chargebacks, "payment_id", set(payments["payment_id"]), "chargebacks_fk_payment")
risk_events = fk_filter(risk_events, "payment_id", set(payments["payment_id"]), "risk_fk_payment")

# =========================
# 数值范围校验（异常过滤）
# =========================

def range_filter(df, col, low=None, high=None, name=None):
    before = len(df)
    if low is not None:
        df = df[df[col] >= low]
    if high is not None:
        df = df[df[col] <= high]
    after = len(df)
    if name:
        loss[name] = before - after
    return df

payments = range_filter(payments, "amount", 0, None, "payments_amount")
payments = range_filter(payments, "mdr_rate", 0, 1, "payments_mdr")
payments = range_filter(payments, "channel_cost_rate", 0, 1, "payments_channel_rate")

refunds = range_filter(refunds, "refund_amount", 0, None, "refund_amount")
chargebacks = range_filter(chargebacks, "chargeback_amount", 0, None, "chargeback_amount")

# =========================
# 输出清洗后数据
# =========================
agents.to_csv(OUT_DIR / "agents.csv", index=False)
merchants.to_csv(OUT_DIR / "merchants.csv", index=False)
stores.to_csv(OUT_DIR / "stores.csv", index=False)
devices.to_csv(OUT_DIR / "devices.csv", index=False)
fee_plans.to_csv(OUT_DIR / "fee_plans.csv", index=False)

payments.to_csv(OUT_DIR / "payments.csv", index=False)
refunds.to_csv(OUT_DIR / "refunds.csv", index=False)
chargebacks.to_csv(OUT_DIR / "chargebacks.csv", index=False)

wallet_ledger.to_csv(OUT_DIR / "wallet_ledger.csv", index=False)
withdrawals.to_csv(OUT_DIR / "withdrawals.csv", index=False)
settlements.to_csv(OUT_DIR / "settlements.csv", index=False)
recon.to_csv(OUT_DIR / "reconciliations.csv", index=False)

risk_events.to_csv(OUT_DIR / "risk_events.csv", index=False)
audit_logs.to_csv(OUT_DIR / "audit_logs.csv", index=False)

# 输出校验损失统计
pd.Series(loss).sort_values(ascending=False).to_csv(OUT_DIR / "cleaning_loss.csv")

print("清洗完成，输出目录：", OUT_DIR)
print("过滤/去重统计：")
print(pd.Series(loss).sort_values(ascending=False))
