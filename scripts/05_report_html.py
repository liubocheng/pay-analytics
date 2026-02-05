# 引入 base64，用于把图表图片编码为可嵌入 HTML 的字符串
import base64
# 引入 BytesIO，用内存缓冲区保存图表图片
from io import BytesIO
# 引入 datetime，用于生成报告时间戳
from datetime import datetime
# 引入 Path，用于跨平台安全地拼接/定位文件路径
from pathlib import Path
# 引入 html 转义工具，避免附件代码在 HTML 中被误解析
import html as html_lib

# 引入 pandas，用于读取 CSV 与数据处理
import pandas as pd
# 引入 matplotlib 主模块，用于图表绘制
import matplotlib
# 强制使用非 GUI 后端，确保在无界面环境也能渲染图片
matplotlib.use("Agg")
# 引入 pyplot，便于快速绘图 API 调用
import matplotlib.pyplot as plt
# 引入字体管理器，扫描系统可用字体
from matplotlib import font_manager

# 处理后的数据目录：data/processed
PROCESSED = Path(__file__).resolve().parents[1] / "data" / "processed"
# 报告输出目录：reports
REPORTS = Path(__file__).resolve().parents[1] / "reports"
# 确保报告目录存在（不存在则创建）
REPORTS.mkdir(parents=True, exist_ok=True)

# =========================
# 字体设置（避免中文方框）
# =========================
# 候选中文字体列表（按优先级）
font_candidates = [
    "PingFang SC",        # mac 常见中文字体
    "PingFang HK",        # mac 常见中文字体
    "Heiti SC",           # mac 黑体
    "Heiti TC",           # mac 繁体黑体
    "STHeiti",            # mac 旧版黑体
    "Microsoft YaHei",    # Windows 常见中文字体
    "SimHei",             # Windows 常见黑体
    "Arial Unicode MS"    # 覆盖面较广的 Unicode 字体
]
# 扫描本机已安装字体名称集合
available_fonts = {f.name for f in font_manager.fontManager.ttflist}
# 遍历候选字体，找到可用的第一款就设置为默认字体
for name in font_candidates:
    if name in available_fonts:
        plt.rcParams["font.family"] = name  # 设置 matplotlib 默认字体
        break
# 解决负号显示为方框的问题
plt.rcParams["axes.unicode_minus"] = False

# =========================
# 读取指标输出
# =========================
# 平台核心指标
platform_metrics = pd.read_csv(REPORTS / "platform_metrics.csv")
# 渠道维度指标
channel_metrics = pd.read_csv(REPORTS / "channel_metrics.csv")
# 结算与对账指标
settle_recon = pd.read_csv(REPORTS / "settlement_recon_metrics.csv")

# 代理商指标明细
agent_metrics = pd.read_csv(REPORTS / "agent_metrics.csv")
# 商户指标明细
merchant_metrics = pd.read_csv(REPORTS / "merchant_metrics.csv")

# 失败原因分布
adv_fail_reason = pd.read_csv(REPORTS / "adv_fail_reason.csv")
# 渠道成功率（用于图表）
adv_success_by_channel = pd.read_csv(REPORTS / "adv_success_by_channel.csv")
# 支付方式成功率（备用/扩展）
adv_success_by_method = pd.read_csv(REPORTS / "adv_success_by_method.csv")
# 城市成功率（备用/扩展）
adv_success_by_city = pd.read_csv(REPORTS / "adv_success_by_city.csv")
# 银行成功率（备用/扩展）
adv_success_by_bank = pd.read_csv(REPORTS / "adv_success_by_bank.csv")
# 小时级成功率（备用/扩展）
adv_success_by_hour = pd.read_csv(REPORTS / "adv_success_by_hour.csv")
# 退款原因分布
adv_refund_reason = pd.read_csv(REPORTS / "adv_refund_reason.csv")
# 渠道退款金额分布
adv_refund_by_channel = pd.read_csv(REPORTS / "adv_refund_by_channel.csv")
# 拒付结果分布
adv_chargeback_result = pd.read_csv(REPORTS / "adv_chargeback_result.csv")
# 渠道质量指标表
adv_channel_quality = pd.read_csv(REPORTS / "adv_channel_quality.csv")
# 商户集中度（Top10 GMV 占比）
adv_merchant_concentration = pd.read_csv(REPORTS / "adv_merchant_concentration.csv")
# 代理贡献度
adv_agent_contribution = pd.read_csv(REPORTS / "adv_agent_contribution.csv")
# 风控事件统计
adv_risk_counts = pd.read_csv(REPORTS / "adv_risk_counts.csv")
# 审计动作统计（当前未在页面展示，保留扩展）
adv_audit_action = pd.read_csv(REPORTS / "adv_audit_action.csv")
# 提现状态统计
adv_withdrawal_summary = pd.read_csv(REPORTS / "adv_withdrawal_summary.csv")
# 进阶指标摘要（用于页脚摘要展示）
adv_summary = pd.read_csv(REPORTS / "adv_summary.csv")

# =========================
# 表头中英文映射
# =========================
# 表格表头中英文映射（用于把英文列名显示为“中文 + 英文”）
COL_MAP = {
    "channel": "渠道",                         # 支付渠道
    "orders": "订单数",                         # 订单数量
    "success_orders": "成功订单数",             # 成功订单数量
    "total_orders": "总订单数",                 # 总订单数量
    "success_rate": "成功率",                   # 成功率
    "refund_rate": "退款率",                    # 退款率
    "chargeback_rate": "拒付率",                # 拒付率
    "gmv_net": "GMV(净)",                       # GMV 净额
    "gmv_gross": "GMV(毛)",                     # GMV 毛额
    "channel_cost": "通道成本",                 # 通道成本/通道费
    "cost_per_success": "单笔成功成本",         # 单笔成功的平均成本
    "reason": "原因",                           # 失败/退款原因
    "result": "结果",                           # 拒付结果
    "risk_type": "风控类型",                    # 风控事件类型
    "count": "数量",                            # 数量统计
    "settle_cycle_avg_days": "平均结算周期(天)", # 结算周期均值
    "recon_diff_sum": "对账差异金额",            # 对账差异金额汇总
    "recon_diff_rate": "对账差异率",             # 对账差异率
    "scope": "主体",                            # 指标主体（平台/代理/商户）
    "aov": "客单价",                            # 平均客单价
    "refund_amount": "退款金额",                # 退款金额
    "chargeback_amount": "拒付金额",            # 拒付金额
    "platform_revenue": "平台收入",             # 平台收入
    "agent_commission": "代理佣金",             # 代理佣金
    "merchant_net": "商户净额",                 # 商户净收益
    "device_active_rate": "设备活跃率",          # 设备活跃率
    "device_output": "单设备产出",              # 单设备产出
    "risk_event_rate": "风控事件率",            # 风控事件率
    "agent_id": "代理商ID",                     # 代理商 ID
    "net_after_refund": "净额(退后)",            # 退款后净额
    "share": "贡献占比",                         # 贡献占比
    "status": "状态",                           # 状态字段
    "top10_gmv_share": "Top10 GMV 占比"          # Top10 GMV 占比
}


# 把 DataFrame 列名转成“中文 + 英文”两行显示
def bilingual_columns(df, mapping):
    df = df.copy()  # 复制一份，避免修改原始 DataFrame
    new_cols = {}   # 用于存放“原列名 -> 新列名”的映射
    for col in df.columns:  # 遍历所有列
        zh = mapping.get(col, col)  # 先找中文映射，没有则用英文原名
        en = col                    # 英文原列名
        # 用 <br> 实现换行，并加一个英文的 span 样式
        new_cols[col] = f"{zh}<br><span class='th-en'>{en}</span>"
    return df.rename(columns=new_cols)  # 替换表头并返回

# 将 DataFrame 输出为 HTML 表格（支持紧凑模式）
def table_html(df, mapping=COL_MAP, compact=False):
    classes = "table compact" if compact else "table"  # 选择普通/紧凑样式
    # escape=False 允许表头的 <br> 与 span 生效
    return bilingual_columns(df, mapping).to_html(index=False, classes=classes, escape=False)

# 生成字段说明的 HTML（用于表格下方的灰色说明）
def field_note_html(text):
    return f'<div class="field-note">字段说明：{text}</div>'

# =========================
# 辅助：图表转 base64
# =========================

# 将 matplotlib 图表对象转换为 base64 字符串，便于嵌入 HTML
def fig_to_base64(fig):
    buf = BytesIO()  # 创建内存缓冲区
    fig.savefig(buf, format="png", bbox_inches="tight")  # 保存为 PNG（紧凑边距）
    plt.close(fig)  # 关闭图表，释放内存
    return base64.b64encode(buf.getvalue()).decode("utf-8")  # 编码并转为字符串

# =========================
# 平台视角图表
# =========================
# 成功率按渠道
fig1 = plt.figure(figsize=(4.2, 2.6))  # 设置图表尺寸（宽、高，单位英寸）
plt.bar(adv_success_by_channel["channel"], adv_success_by_channel["success_rate"])  # 柱状图：渠道 vs 成功率
plt.title("渠道成功率")  # 图表标题
plt.ylabel("成功率")      # y 轴标签
channel_success_b64 = fig_to_base64(fig1)  # 转 base64，用于 HTML 嵌入

# 退款率按渠道
fig2 = plt.figure(figsize=(4.2, 2.6))  # 设置图表尺寸
plt.bar(adv_refund_by_channel["channel"], adv_refund_by_channel["refund_amount"])  # 柱状图：渠道 vs 退款金额
plt.title("退款金额（按渠道）")  # 图表标题
plt.ylabel("退款金额")            # y 轴标签
refund_by_channel_b64 = fig_to_base64(fig2)  # 转 base64

# 失败原因分布
fig3 = plt.figure(figsize=(4.2, 2.6))  # 设置图表尺寸
plt.bar(adv_fail_reason["fail_reason"], adv_fail_reason["count"])  # 柱状图：失败原因 vs 订单数
plt.title("失败原因分布")  # 图表标题
plt.ylabel("订单数")        # y 轴标签
fail_reason_b64 = fig_to_base64(fig3)  # 转 base64

# 风控事件
fig4 = plt.figure(figsize=(4.2, 2.6))  # 设置图表尺寸
plt.bar(adv_risk_counts["risk_type"], adv_risk_counts["count"])  # 柱状图：风控类型 vs 事件数
plt.title("风控事件分布")  # 图表标题
plt.ylabel("事件数")        # y 轴标签
risk_b64 = fig_to_base64(fig4)  # 转 base64

# =========================
# 代理/商户视角表格（Top）
# =========================
# 代理 Top20：按 GMV(净) 排序后取前 20
agent_top = agent_metrics.sort_values("gmv_net", ascending=False).head(20)
# 商户 Top20：按 GMV(净) 排序后取前 20
merchant_top = merchant_metrics.sort_values("gmv_net", ascending=False).head(20)

# =========================
# 页面 HTML
# =========================
# 生成时间（用于报告抬头展示）
now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
# 取平台指标第一行（平台只有一行）
platform = platform_metrics.iloc[0].to_dict()
# 取进阶指标摘要第一行
adv = adv_summary.iloc[0].to_dict()

# =========================
# 交互脚本（视图切换 + 附件操作）
# =========================
# 说明：这里写入原生 JS，用于页面内切换视图、复制/下载附件代码
script = """
<script>
  // 绑定顶部 Tab 切换事件（平台/代理/商户视角）
  document.querySelectorAll('.tab').forEach(function(btn) {
    btn.addEventListener('click', function() {
      // 先清除所有 Tab 的 active 状态
      document.querySelectorAll('.tab').forEach(function(b) { b.classList.remove('active'); });
      // 给当前点击的 Tab 添加 active
      btn.classList.add('active');
      // 隐藏所有视图容器
      document.querySelectorAll('.view').forEach(function(v) { v.style.display = 'none'; });
      // 显示当前 Tab 对应的视图
      document.getElementById(btn.dataset.view).style.display = 'block';
    });
  });

  // 复制附件代码（用于一键复制生成脚本）
  function copyAttachment(event) {
    if (event) {
      event.preventDefault();
      event.stopPropagation();
    }
    var el = document.getElementById('attachment-code');
    if (!el) return;
    var text = el.textContent || '';
    // 优先使用现代 Clipboard API
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text);
    } else {
      // 兼容旧浏览器：使用 textarea + execCommand
      var ta = document.createElement('textarea');
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      document.body.removeChild(ta);
    }
  }

  // 下载附件代码为本地文件（report_generator.py）
  function downloadAttachment(event) {
    if (event) {
      event.preventDefault();
      event.stopPropagation();
    }
    var el = document.getElementById('attachment-code');
    if (!el) return;
    var text = el.textContent || '';
    // 创建 Blob 并触发下载
    var blob = new Blob([text], { type: 'text/plain;charset=utf-8' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = 'report_generator.py';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }

  // 绑定“复制/下载”按钮
  var copyBtn = document.getElementById('attachment-copy');
  var downloadBtn = document.getElementById('attachment-download');
  if (copyBtn) copyBtn.addEventListener('click', copyAttachment);
  if (downloadBtn) downloadBtn.addEventListener('click', downloadAttachment);
</script>
""".strip()

# 构造完整 HTML（含 CSS 样式、主体结构、图表与表格）
html = f"""
<!DOCTYPE html>
<html>
<head>
<!-- 步骤 A：设置字符集，避免中文乱码 -->
<meta charset="utf-8"/>
<!-- 步骤 B：设置页面标题（浏览器标签显示） -->
<title>支付系统数据分析报告</title>
<style>
/* 步骤 1：定义主题变量，方便全局统一配色与调整 */
:root {{
  --bg: #f4f7fb;       /* 页面背景色 */
  --surface: #ffffff;  /* 卡片背景色 */
  --ink: #0f172a;      /* 主文字颜色 */
  --muted: #5b6470;    /* 次级文字颜色 */
  --accent: #1d4ed8;   /* 主题强调色 */
  --border: #d7dee8;   /* 边框颜色 */
}}
/* 步骤 2：统一盒模型，避免 padding 影响宽度计算 */
* {{ box-sizing: border-box; }}
/* 步骤 3：设置页面基础字体与背景 */
body {{ margin: 0; background: var(--bg); color: var(--ink);
  font-family: "PingFang HK", "PingFang SC", "Heiti TC", "Heiti SC", "STHeiti",
    "Arial Unicode MS", "Helvetica Neue", Arial, sans-serif; }}
/* 步骤 4：限制主体宽度，居中显示并留出边距 */
.page {{ max-width: 1100px; margin: 0 auto; padding: 24px 18px 48px; }}
/* 步骤 5：头部卡片样式（标题 + 时间 + 视角切换） */
header {{ background: var(--surface); border: 1px solid var(--border); padding: 20px; border-radius: 16px; }}
.h-title {{ font-size: 26px; font-weight: 700; text-align: center; }}      /* 报告主标题 */
.h-sub {{ color: var(--muted); margin-top: 6px; text-align: center; }}     /* 时间说明 */
/* 步骤 6：视图切换按钮布局 */
.toggle {{ margin-top: 14px; display: flex; gap: 10px; }}
.toggle button {{ flex: 1; border: 1px solid var(--border); background: #fff; padding: 10px; border-radius: 10px; cursor: pointer; }}
.toggle .active {{ border-color: var(--accent); color: var(--accent); background: rgba(29,78,216,.08); }}
/* 步骤 7：各模块容器样式 */
.section {{ margin-top: 18px; background: var(--surface); border: 1px solid var(--border); border-radius: 16px; padding: 18px; }}
.section h2 {{ margin: 0 0 10px; font-size: 18px; }}
/* 步骤 8：KPI 卡片布局 */
.kpis {{ display: flex; flex-wrap: wrap; gap: 12px; }}
.kpi {{ flex: 1 1 220px; border: 1px solid var(--border); border-radius: 12px; padding: 12px; text-align: center; }}
.kpi b {{ color: var(--accent); font-size: 18px; }}
/* 步骤 9：通用网格布局 */
.grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px,1fr)); gap: 12px; }}
/* 步骤 10：图表网格（默认 4 列） */
.chart-grid {{ grid-template-columns: repeat(4, minmax(0, 1fr)); }}
@media (max-width: 1100px) {{
  .chart-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}  /* 中屏 2 列 */
}}
@media (max-width: 640px) {{
  .chart-grid {{ grid-template-columns: 1fr; }}                       /* 小屏 1 列 */
}}
/* 步骤 11：卡片样式（图表/子表格容器） */
.card {{ border: 1px solid var(--border); border-radius: 12px; padding: 10px; background: #fbfdff; }}
/* 步骤 12：图表图片统一样式 */
img {{ max-width: 100%; display: block; margin: 0 auto; border-radius: 8px; border: 1px solid #e4e8f0; }}
/* 步骤 13：表格基础样式 */
.table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
.table th, .table td {{ border: 1px solid var(--border); padding: 6px 8px; text-align: center; vertical-align: middle; }}
.table .th-en {{ display: block; font-size: 12px; color: var(--muted); font-weight: 500; margin-top: 2px; }}
/* 步骤 14：紧凑表格（用于 Top20 长表） */
.table.compact {{ font-size: 11px; }}
.table.compact th, .table.compact td {{ padding: 4px 6px; }}
.table-wrap {{ width: 100%; overflow-x: auto; }}      /* 超宽表格可横向滚动 */
.table-wrap .table {{ margin: 0 auto; }}              /* 表格居中 */
/* 步骤 15：辅助说明文字样式 */
.muted {{ color: var(--muted); font-size: 12px; }}
.calc-note {{ color: var(--muted); font-size: 12px; line-height: 1.6; margin-top: 8px; }}
/* 表格字段说明 */
.field-note {{ color: var(--muted); font-size: 12px; line-height: 1.6; margin-top: 6px; }}
/* 步骤 16：视图切换时隐藏非激活模块 */
.view {{ display: none; }}
/* 步骤 17：附件区域（生成代码） */
.attachment {{ margin-top: 18px; border: 1px dashed var(--border); border-radius: 12px; background: #fbfdff; }}
.attachment summary {{ cursor: pointer; padding: 12px; list-style: none; }}
.attachment summary::-webkit-details-marker {{ display: none; }}  /* 隐藏默认小三角 */
.attachment .attach-body {{ padding: 10px 12px 14px; }}
.attach-head {{ display: flex; align-items: center; justify-content: space-between; gap: 12px; }}
.attach-title {{ font-weight: 600; }}
.attach-desc {{ color: var(--muted); font-size: 12px; margin-top: 6px; }}
.attach-toggle {{ color: var(--accent); font-size: 12px; margin-top: 6px; }}
.attach-toggle .open {{ display: none; }}
.attachment[open] .attach-toggle .open {{ display: inline; }}      /* 展开时显示“收起” */
.attachment[open] .attach-toggle .closed {{ display: none; }}      /* 展开时隐藏“展开” */
.attach-actions {{ display: flex; gap: 10px; }}
.attach-actions button {{ border: 1px solid var(--border); background: #fff; padding: 6px 12px; border-radius: 8px; cursor: pointer; font-size: 12px; color: var(--muted); }}
.attach-code {{ background: #f5f7fb; border: 1px solid var(--border); border-radius: 10px; padding: 10px; font-size: 11px; color: #6b7280; line-height: 1.6; max-height: 260px; overflow: auto; }}
</style>
<!-- 步骤 C：关闭 head，进入正文 -->
</head>
<body>
<!-- 步骤 1：页面主体容器（统一宽度与留白） -->
<div class="page">
  <!-- 步骤 1.1：报告头部（标题 + 生成时间 + 视角切换） -->
  <header>
    <!-- 报告标题 -->
    <div class="h-title">支付系统数据分析报告</div>
    <!-- 生成时间（来自 Python 的 now 变量） -->
    <div class="h-sub">生成时间：{now}</div>
    <!-- 视角切换按钮组 -->
    <div class="toggle">
      <button class="tab active" data-view="platform">平台视角</button>
      <button class="tab" data-view="agent">代理商视角</button>
      <button class="tab" data-view="merchant">商户视角</button>
    </div>
  </header>

  <!-- 步骤 2：平台视角（默认展示） -->
  <div id="platform" class="view" style="display:block;">
    <!-- 步骤 2.1：平台核心指标 -->
    <section class="section">
      <h2>平台核心指标</h2>
      <div class="kpis">
        <!-- KPI：总订单数 -->
        <div class="kpi">总订单数<br><b>{platform['total_orders']}</b></div>
        <!-- KPI：成功订单数 -->
        <div class="kpi">成功订单数<br><b>{platform['success_orders']}</b></div>
        <!-- KPI：成功率 -->
        <div class="kpi">成功率<br><b>{platform['success_rate']}</b></div>
        <!-- KPI：平台收入 -->
        <div class="kpi">平台收入<br><b>{platform['platform_revenue']}</b></div>
        <!-- KPI：GMV(净) -->
        <div class="kpi">GMV(净)<br><b>{platform['gmv_net']}</b></div>
        <!-- KPI：客单价 -->
        <div class="kpi">客单价<br><b>{platform['aov']}</b></div>
        <!-- KPI：退款率 -->
        <div class="kpi">退款率<br><b>{platform['refund_rate']}</b></div>
        <!-- KPI：拒付率 -->
        <div class="kpi">拒付率<br><b>{platform['chargeback_rate']}</b></div>
      </div>
      <!-- 进阶摘要（从 adv_summary 读取） -->
      <div class="muted">进阶指标摘要：部分退款率 {adv['partial_refund_rate']:.4f} ｜ 设备活跃率 {adv['device_active_rate']:.4f} ｜ 对账差异率 {adv['recon_diff_rate']:.4f}</div>
      <!-- 计算口径说明（灰色小字） -->
      <div class="calc-note">
        计算口径：总订单数 = 支付记录总数；成功订单数 = status=success（支付成功状态）的订单数；
        成功率 = 成功订单数 / 总订单数；平台收入 = platform_revenue（平台收入字段）求和；
        GMV(净) = 成功订单净额求和（净额 = net_after_refund（退款后净额字段） = net（订单净额字段） - refund_amount（退款金额字段），且不低于 0）；
        客单价 = GMV(净) / 成功订单数；退款率 = 发生退款的成功订单数 / 成功订单数；
        拒付率 = 发生拒付的成功订单数 / 成功订单数。
      </div>
    </section>

    <!-- 步骤 2.2：平台图表（4 个图表一行） -->
    <section class="section">
      <h2>平台图表</h2>
      <!-- 图表网格 -->
      <div class="grid chart-grid">
        <!-- 图 1：渠道成功率 -->
        <div class="card"><img src="data:image/png;base64,{channel_success_b64}" /></div>
        <!-- 图 2：渠道退款金额 -->
        <div class="card"><img src="data:image/png;base64,{refund_by_channel_b64}" /></div>
        <!-- 图 3：失败原因分布 -->
        <div class="card"><img src="data:image/png;base64,{fail_reason_b64}" /></div>
        <!-- 图 4：风控事件分布 -->
        <div class="card"><img src="data:image/png;base64,{risk_b64}" /></div>
      </div>
    </section>

    <!-- 步骤 2.3：渠道质量表格 -->
    <section class="section">
      <h2>渠道质量</h2>
      {table_html(adv_channel_quality)}
      {field_note_html("channel=支付渠道；orders=订单数；success_orders=成功订单数；gmv_net=成功订单净额合计；channel_cost=通道成本合计；refund_rate=退款订单数/成功订单数；chargeback_rate=拒付订单数/成功订单数；success_rate=成功订单数/订单数；cost_per_success=通道成本/成功订单数")}
    </section>

    <!-- 步骤 2.4：退款 / 拒付 / 风控三列卡片 -->
    <section class="section">
      <h2>退款 / 拒付 / 风控</h2>
      <!-- 三列网格：每列一个小表 -->
      <div class="grid">
        <div class="card">退款原因分布<br>{table_html(adv_refund_reason)}{field_note_html("reason=退款原因；count=退款订单数")}</div>
        <div class="card">拒付结果<br>{table_html(adv_chargeback_result)}{field_note_html("result=拒付结果（win/lose/pending）；count=拒付订单数")}</div>
        <div class="card">风控事件<br>{table_html(adv_risk_counts)}{field_note_html("risk_type=风控类型；count=事件数")}</div>
      </div>
    </section>

    <!-- 步骤 2.5：结算与对账指标 -->
    <section class="section">
      <h2>结算与对账</h2>
      {table_html(settle_recon)}
      {field_note_html("settle_cycle_avg_days=平均结算周期（天）；recon_diff_sum=平台与渠道金额差额合计；recon_diff_rate=差额绝对值合计/平台金额合计")}
    </section>
  </div>

  <!-- 步骤 3：代理商视角 -->
  <div id="agent" class="view">
    <!-- 代理商 Top20 -->
    <section class="section">
      <h2>代理商 Top 20（按 GMV）</h2>
      <div class="table-wrap">{table_html(agent_top, compact=True)}</div>
      {field_note_html("scope=代理商ID；total_orders=总订单数；success_orders=成功订单数；success_rate=成功订单数/总订单数；gmv_gross=成功订单毛额合计；gmv_net=成功订单净额合计；aov=gmv_net/成功订单数；refund_rate=退款订单数/成功订单数；refund_amount=退款金额合计；chargeback_rate=拒付订单数/成功订单数；chargeback_amount=拒付金额合计；platform_revenue=平台收入合计；channel_cost=通道成本合计；agent_commission=代理佣金合计；merchant_net=商户净额合计；device_active_rate=活跃设备数/设备总数；device_output=gmv_net/活跃设备数；risk_event_rate=风控事件数/成功订单数")}
    </section>
    <!-- 代理贡献度 -->
    <section class="section">
      <h2>代理贡献度</h2>
      {table_html(adv_agent_contribution)}
      {field_note_html("agent_id=代理商ID；net_after_refund=退款后净额合计；share=占平台净额比例")}
    </section>
    <!-- 提现状态 -->
    <section class="section">
      <h2>提现状态</h2>
      {table_html(adv_withdrawal_summary)}
      {field_note_html("status=提现状态；count=状态对应的提现笔数")}
    </section>
  </div>

  <!-- 步骤 4：商户视角 -->
  <div id="merchant" class="view">
    <!-- 商户 Top20 -->
    <section class="section">
      <h2>商户 Top 20（按 GMV）</h2>
      <div class="table-wrap">{table_html(merchant_top, compact=True)}</div>
      {field_note_html("scope=商户ID；total_orders=总订单数；success_orders=成功订单数；success_rate=成功订单数/总订单数；gmv_gross=成功订单毛额合计；gmv_net=成功订单净额合计；aov=gmv_net/成功订单数；refund_rate=退款订单数/成功订单数；refund_amount=退款金额合计；chargeback_rate=拒付订单数/成功订单数；chargeback_amount=拒付金额合计；platform_revenue=平台收入合计；channel_cost=通道成本合计；agent_commission=代理佣金合计；merchant_net=商户净额合计；device_active_rate=活跃设备数/设备总数；device_output=gmv_net/活跃设备数；risk_event_rate=风控事件数/成功订单数")}
    </section>
    <!-- 商户集中度 -->
    <section class="section">
      <h2>商户集中度</h2>
      {table_html(adv_merchant_concentration)}
      {field_note_html("top10_gmv_share=Top10 商户 GMV(净) 占平台 GMV(净) 的比例")}
    </section>
  </div>

  <!-- 步骤 5：附件（生成代码，可折叠） -->
  <details class="attachment">
    <summary>
      <!-- 附件标题与按钮 -->
      <div class="attach-head">
        <div class="attach-title">附件：生成代码</div>
        <div class="attach-actions">
          <button id="attachment-copy" type="button">复制</button>
          <button id="attachment-download" type="button">下载</button>
        </div>
      </div>
      <!-- 附件说明 -->
      <div class="attach-desc">用于复现本报告的脚本（可折叠查看）</div>
      <!-- 展开/收起提示文案 -->
      <div class="attach-toggle"><span class="closed">▶ 展开查看</span><span class="open">▼ 收起查看</span></div>
    </summary>
    <div class="attach-body">
      <!-- 这里直接嵌入当前脚本内容，便于复制与下载 -->
      <pre class="attach-code"><code id="attachment-code">{html_lib.escape(Path(__file__).read_text(encoding="utf-8"))}</code></pre>
    </div>
  </details>
</div>
{script}
</body>
</html>
"""

# 将 HTML 写入到 reports/report.html
(REPORTS / "report.html").write_text(html, encoding="utf-8")
# 控制台提示输出文件位置
print("HTML 报告已生成：", REPORTS / "report.html")
