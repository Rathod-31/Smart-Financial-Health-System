import os

os.makedirs("templates", exist_ok=True)
os.makedirs("uploads", exist_ok=True)

# ============================================
# CREATE app.py (Flask Backend with Upload)
# ============================================
app_code = '''from flask import Flask, render_template, request, jsonify, redirect, url_for
import pandas as pd
import numpy as np
import json
import os
import re

app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = "uploads"
os.makedirs("uploads", exist_ok=True)

def find_data():
    for p in ["output", ".", "data/final", "data/cleaned"]:
        if os.path.exists(p) and "business_master.csv" in os.listdir(p):
            return p
    return None

DATA_PATH = find_data()
if DATA_PATH is None:
    print("ERROR: CSV files not found in output/ folder!")
else:
    print("Data found in:", DATA_PATH)

def load_data():
    biz = pd.read_csv(os.path.join(DATA_PATH, "business_master.csv"))
    monthly = pd.read_csv(os.path.join(DATA_PATH, "monthly_performance.csv"))
    daily = pd.read_csv(os.path.join(DATA_PATH, "daily_performance.csv"))
    insights = pd.read_csv(os.path.join(DATA_PATH, "insights_alerts.csv"))
    daily["date"] = pd.to_datetime(daily["date"], errors="coerce")
    for c in monthly.columns:
        if c not in ["business_id","business_name","business_type","city","month_name","quarter","period","revenue_trend","is_profit_month","top_selling_category"]:
            monthly[c] = pd.to_numeric(monthly[c], errors="coerce")
    for c in ["total_revenue","net_profit_recalc","total_expenses_recalc","num_transactions"]:
        if c in daily.columns:
            daily[c] = pd.to_numeric(daily[c], errors="coerce")
    for c in ["actual_value","expected_value","deviation_pct"]:
        if c in insights.columns:
            insights[c] = pd.to_numeric(insights[c], errors="coerce")
    return biz, monthly, daily, insights

biz, monthly, daily, insights = load_data()

def fmt(a):
    if pd.isna(a):
        return "N/A"
    a = float(a)
    if abs(a) >= 100000:
        return "Rs " + str(round(a/100000, 2)) + " L"
    elif abs(a) >= 1000:
        return "Rs " + str(round(a/1000, 1)) + " K"
    return "Rs " + str(round(a, 0))

def clean_amount(value):
    if pd.isna(value):
        return np.nan
    val = str(value).strip()
    if val in ["", "NA", "N/A", "na", "nil", "-", "NaN", "nan", "None"]:
        return np.nan
    val = val.replace("Rs.", "").replace("Rs ", "").replace("INR ", "").replace("/-", "").strip()
    try:
        return float(val)
    except:
        numbers = re.findall(r"-?[0-9]+\\\\.?[0-9]*", val)
        return float(numbers[0]) if numbers else np.nan

def analyze_uploaded_data(df, revenue_col):
    results = {}
    rev = df[revenue_col].dropna()
    results["total_revenue"] = fmt(rev.sum())
    results["avg_revenue"] = fmt(rev.mean())
    results["max_revenue"] = fmt(rev.max())
    results["min_revenue"] = fmt(rev.min())
    results["total_days"] = len(rev)
    mean_r = rev.mean()
    std_r = rev.std()
    lower = mean_r - 1.5 * std_r
    upper = mean_r + 1.8 * std_r
    results["mean"] = round(mean_r, 2)
    results["lower_bound"] = round(lower, 2)
    results["upper_bound"] = round(upper, 2)
    anomalies = []
    for idx, row in df.iterrows():
        v = row[revenue_col]
        if pd.isna(v):
            continue
        date_val = "N/A"
        for c in df.columns:
            if "date" in c.lower():
                date_val = str(row[c])[:10]
                break
        if v < lower:
            dev = round((v - mean_r) / mean_r * 100, 1) if mean_r > 0 else 0
            sev = "Critical" if dev < -50 else "High" if dev < -30 else "Medium"
            anomalies.append({"date": date_val, "type": "Low Revenue", "severity": sev, "value": round(v, 0), "expected": round(mean_r, 0), "deviation": str(dev) + "%", "recommendation": "Check if shop was closed, staff absent, or weather/competition impact"})
        if v > upper:
            dev = round((v - mean_r) / mean_r * 100, 1) if mean_r > 0 else 0
            anomalies.append({"date": date_val, "type": "Revenue Spike", "severity": "Info", "value": round(v, 0), "expected": round(mean_r, 0), "deviation": "+" + str(dev) + "%", "recommendation": "Identify what caused this spike and replicate the strategy"})
    results["anomalies"] = anomalies
    results["total_anomalies"] = len(anomalies)
    results["critical_count"] = len([a for a in anomalies if a["severity"] == "Critical"])
    results["high_count"] = len([a for a in anomalies if a["severity"] == "High"])
    results["info_count"] = len([a for a in anomalies if a["severity"] == "Info"])
    low_count = len([a for a in anomalies if a["type"] == "Low Revenue"])
    spike_count = len([a for a in anomalies if a["type"] == "Revenue Spike"])
    normal_count = len(rev) - low_count - spike_count
    results["low_days"] = low_count
    results["spike_days"] = spike_count
    results["normal_days"] = normal_count
    cv = round(std_r / mean_r * 100, 1) if mean_r > 0 else 0
    results["volatility"] = cv
    if cv > 40:
        results["volatility_status"] = "High"
        results["volatility_message"] = "Your daily revenue varies a lot. Focus on building a consistent customer base."
    elif cv > 25:
        results["volatility_status"] = "Moderate"
        results["volatility_message"] = "Some variation is normal. Track what causes good and bad days."
    else:
        results["volatility_status"] = "Low"
        results["volatility_message"] = "Very consistent revenue. Great sign of a stable business!"
    recommendations = []
    if low_count > len(rev) * 0.1:
        recommendations.append({"title": "Too Many Low Revenue Days", "message": str(low_count) + " days with unusually low revenue (" + str(round(low_count/len(rev)*100,1)) + "%)", "action": "Investigate causes: staffing issues, weather patterns, competition, or seasonal factors"})
    if cv > 40:
        recommendations.append({"title": "High Revenue Volatility", "message": "Revenue varies by " + str(cv) + "% - this makes planning difficult", "action": "Build loyalty programs, offer subscriptions, diversify products to stabilize revenue"})
    if mean_r > 0:
        recommendations.append({"title": "Average Daily Revenue: " + fmt(mean_r), "message": "Increasing this by just 10% would add " + fmt(mean_r * 0.1 * 30) + " per month", "action": "Try upselling, combo offers, or increasing average order value"})
    for c in df.columns:
        if "date" in c.lower() and df[c].dtype == "datetime64[ns]":
            df["dow"] = df[c].dt.day_name()
            dow_rev = df.groupby("dow")[revenue_col].mean()
            if len(dow_rev) > 1:
                best = dow_rev.idxmax()
                worst = dow_rev.idxmin()
                recommendations.append({"title": "Best Day: " + best + " | Worst Day: " + worst, "message": best + " earns " + fmt(dow_rev.max()) + " avg vs " + worst + " earns " + fmt(dow_rev.min()) + " avg", "action": "Run special promotions on " + worst + " to boost the weakest day"})
            break
    results["recommendations"] = recommendations
    chart_labels = []
    chart_values = []
    for c in df.columns:
        if "date" in c.lower():
            sorted_df = df.sort_values(c)
            chart_labels = [str(x)[:10] for x in sorted_df[c].tolist()]
            chart_values = [round(x, 0) if not pd.isna(x) else 0 for x in sorted_df[revenue_col].tolist()]
            break
    if not chart_labels:
        chart_labels = list(range(len(rev)))
        chart_values = rev.round(0).tolist()
    results["chart_labels"] = chart_labels
    results["chart_values"] = chart_values
    return results

@app.route("/")
def index():
    businesses = biz.to_dict("records")
    total_rev = fmt(biz["total_revenue"].sum())
    total_profit = fmt(biz["total_profit"].sum())
    avg_margin = round(biz["avg_profit_margin"].mean(), 1)
    avg_health = round(biz["health_score"].mean())
    ov = monthly.groupby("period").agg({"total_revenue":"sum","total_expenses":"sum","net_profit":"sum"}).reset_index().sort_values("period")
    chart_labels = json.dumps(ov["period"].tolist())
    chart_revenue = json.dumps(ov["total_revenue"].round(0).tolist())
    chart_expenses = json.dumps(ov["total_expenses"].round(0).tolist())
    chart_profit = json.dumps(ov["net_profit"].round(0).tolist())
    biz_names = json.dumps(biz.sort_values("total_revenue")["business_name"].tolist())
    biz_revenues = json.dumps(biz.sort_values("total_revenue")["total_revenue"].round(0).tolist())
    return render_template("index.html", businesses=businesses, total_rev=total_rev, total_profit=total_profit, avg_margin=avg_margin, avg_health=avg_health, chart_labels=chart_labels, chart_revenue=chart_revenue, chart_expenses=chart_expenses, chart_profit=chart_profit, biz_names=biz_names, biz_revenues=biz_revenues)

@app.route("/business/<biz_id>")
def business_detail(biz_id):
    b = biz[biz["business_id"]==biz_id]
    if len(b)==0:
        return "Not found", 404
    b = b.iloc[0].to_dict()
    bm = monthly[monthly["business_id"]==biz_id].sort_values("period")
    pnl_labels = json.dumps(bm["period"].tolist())
    pnl_revenue = json.dumps(bm["total_revenue"].round(0).tolist())
    pnl_expenses = json.dumps(bm["total_expenses"].round(0).tolist())
    pnl_profit = json.dumps(bm["net_profit"].round(0).tolist())
    pnl_margin = json.dumps(bm["profit_margin_pct"].round(1).tolist())
    pay_labels = json.dumps(["Cash","UPI","Card"])
    pay_values = json.dumps([round(bm["cash_pct"].mean(),1) if "cash_pct" in bm.columns else 33, round(bm["upi_pct"].mean(),1) if "upi_pct" in bm.columns else 33, round(bm["card_pct"].mean(),1) if "card_pct" in bm.columns else 34])
    score_labels = json.dumps(["Revenue","Profit","CashFlow","Growth","Consistency","Efficiency"])
    score_values = json.dumps([int(b.get("revenue_score",0)),int(b.get("profit_score",0)),int(b.get("cashflow_score",0)),int(b.get("growth_score",0)),int(b.get("consistency_score",0)),int(b.get("efficiency_score",0))])
    bi = insights[insights["business_id"]==biz_id]
    anomalies_data = bi[bi["insight_type"]=="Anomaly"].head(10).to_dict("records")
    recs = bi[bi["insight_type"]=="Recommendation"].to_dict("records")
    forecasts_data = bi[bi["insight_type"]=="Forecast"].to_dict("records")
    b["total_revenue_fmt"] = fmt(b["total_revenue"])
    b["total_profit_fmt"] = fmt(b["total_profit"])
    b["total_expenses_fmt"] = fmt(b.get("total_expenses",0))
    return render_template("business.html", b=b, pnl_labels=pnl_labels, pnl_revenue=pnl_revenue, pnl_expenses=pnl_expenses, pnl_profit=pnl_profit, pnl_margin=pnl_margin, pay_labels=pay_labels, pay_values=pay_values, score_labels=score_labels, score_values=score_values, anomalies=anomalies_data, recs=recs, forecasts=forecasts_data)

@app.route("/anomalies")
def anomalies_page():
    biz_filter = request.args.get("business", "All")
    sev_filter = request.args.get("severity", "All")
    anom = insights[insights["insight_type"]=="Anomaly"].copy()
    if biz_filter != "All":
        anom = anom[anom["business_name"]==biz_filter]
    if sev_filter != "All":
        anom = anom[anom["severity"]==sev_filter]
    total = len(anom)
    critical = len(anom[anom["severity"]=="Critical"])
    high = len(anom[anom["severity"]=="High"])
    info = len(anom[anom["severity"]=="Info"])
    sev_counts = anom["severity"].value_counts()
    sev_labels = json.dumps(sev_counts.index.tolist())
    sev_values = json.dumps(sev_counts.values.tolist())
    cat_counts = anom["category"].value_counts().head(10)
    cat_labels = json.dumps(cat_counts.index.tolist())
    cat_values = json.dumps(cat_counts.values.tolist())
    anomaly_list = anom.head(25).to_dict("records")
    businesses_list = biz["business_name"].tolist()
    return render_template("anomalies.html", anomalies=anomaly_list, total=total, critical=critical, high=high, info=info, sev_labels=sev_labels, sev_values=sev_values, cat_labels=cat_labels, cat_values=cat_values, businesses=businesses_list, selected_biz=biz_filter, selected_sev=sev_filter)

@app.route("/health")
def health_page():
    businesses_list = biz.sort_values("health_score", ascending=False).to_dict("records")
    for b_item in businesses_list:
        b_item["total_revenue_fmt"] = fmt(b_item["total_revenue"])
        b_item["total_profit_fmt"] = fmt(b_item["total_profit"])
    health_names = json.dumps(biz.sort_values("health_score")["business_name"].tolist())
    health_scores = json.dumps(biz.sort_values("health_score")["health_score"].tolist())
    return render_template("health.html", businesses=businesses_list, health_names=health_names, health_scores=health_scores)

@app.route("/recommendations")
def recommendations_page():
    recs = insights[insights["insight_type"]=="Recommendation"].copy()
    biz_filter = request.args.get("business", "All")
    if biz_filter != "All":
        recs = recs[recs["business_name"]==biz_filter]
    rec_list = recs.to_dict("records")
    businesses_list = biz["business_name"].tolist()
    return render_template("recommendations.html", recs=rec_list, businesses=businesses_list, selected_biz=biz_filter)

@app.route("/forecast")
def forecast_page():
    fc = insights[insights["insight_type"]=="Forecast"].copy()
    biz_filter = request.args.get("business", "All")
    if biz_filter != "All":
        fc = fc[fc["business_name"]==biz_filter]
    for idx in fc.index:
        fc.at[idx, "rev_fmt"] = fmt(fc.at[idx, "actual_value"])
        fc.at[idx, "profit_fmt"] = fmt(fc.at[idx, "expected_value"])
    fc_list = fc.to_dict("records")
    businesses_list = biz["business_name"].tolist()
    return render_template("forecast.html", forecasts=fc_list, businesses=businesses_list, selected_biz=biz_filter)

@app.route("/upload", methods=["GET", "POST"])
def upload_page():
    if request.method == "POST":
        if "file" not in request.files:
            return render_template("upload.html", error="No file selected")
        file = request.files["file"]
        if file.filename == "":
            return render_template("upload.html", error="No file selected")
        if not file.filename.endswith(".csv"):
            return render_template("upload.html", error="Only CSV files are allowed")
        filepath = os.path.join("uploads", file.filename)
        file.save(filepath)
        df = pd.read_csv(filepath)
        for c in df.columns:
            if "date" in c.lower():
                df[c] = pd.to_datetime(df[c], errors="coerce", dayfirst=True)
        for c in df.columns:
            if df[c].dtype == "object":
                sample = str(df[c].dropna().iloc[0]) if df[c].notna().any() else ""
                if any(k in sample for k in ["Rs", "INR", "rs", "inr"]):
                    df[c] = df[c].apply(clean_amount)
        numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        if not numeric_cols:
            return render_template("upload.html", error="No numeric columns found in your CSV")
        preview = df.head(10).to_html(classes="table table-striped table-sm", index=False)
        col_info = []
        for c in df.columns:
            col_info.append({"name": c, "type": str(df[c].dtype), "non_null": int(df[c].notna().sum()), "null": int(df[c].isna().sum())})
        return render_template("upload_select.html", filename=file.filename, preview=preview, numeric_cols=numeric_cols, col_info=col_info, total_rows=len(df))
    return render_template("upload.html")

@app.route("/upload/analyze", methods=["POST"])
def upload_analyze():
    filename = request.form.get("filename")
    revenue_col = request.form.get("revenue_col")
    filepath = os.path.join("uploads", filename)
    if not os.path.exists(filepath):
        return render_template("upload.html", error="File not found. Please upload again.")
    df = pd.read_csv(filepath)
    for c in df.columns:
        if "date" in c.lower():
            df[c] = pd.to_datetime(df[c], errors="coerce", dayfirst=True)
    for c in df.columns:
        if df[c].dtype == "object":
            sample = str(df[c].dropna().iloc[0]) if df[c].notna().any() else ""
            if any(k in sample for k in ["Rs", "INR", "rs", "inr"]):
                df[c] = df[c].apply(clean_amount)
    df[revenue_col] = pd.to_numeric(df[revenue_col], errors="coerce")
    results = analyze_uploaded_data(df, revenue_col)
    return render_template("upload_results.html", results=results, filename=filename, revenue_col=revenue_col, chart_labels=json.dumps(results["chart_labels"]), chart_values=json.dumps(results["chart_values"]), mean_val=results["mean"], lower_val=results["lower_bound"], upper_val=results["upper_bound"])

if __name__ == "__main__":
    print("")
    print("=" * 50)
    print("  SME Business Health Dashboard")
    print("  Open: http://127.0.0.1:5000")
    print("=" * 50)
    print("")
    app.run(debug=True, port=5000)
'''

# ============================================
# ALL HTML TEMPLATES
# ============================================

index_html = '''<!DOCTYPE html>
<html>
<head>
<title>SME Business Health Platform</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
<style>
body{background:#f0f2f5;font-family:Segoe UI,sans-serif}
.navbar{background:linear-gradient(135deg,#1a237e,#283593)!important}
.navbar-brand{font-weight:700;font-size:1.3rem}
.kpi{border:none;border-radius:16px;padding:20px;color:#fff;text-align:center;transition:transform .2s}
.kpi:hover{transform:translateY(-4px)}
.kpi h2{font-size:1.8rem;font-weight:700;margin:8px 0}
.kpi p{opacity:.9;margin:0;font-size:.85rem}
.card-custom{background:#fff;border-radius:16px;padding:20px;box-shadow:0 2px 12px rgba(0,0,0,.06);margin-bottom:20px}
.card-custom h5{font-weight:600;color:#1a237e}
.biz-card{background:#fff;border-radius:12px;padding:16px;margin-bottom:12px;border-left:5px solid #1a237e;transition:all .2s;text-decoration:none;color:inherit;display:block}
.biz-card:hover{transform:translateX(8px);box-shadow:0 4px 16px rgba(0,0,0,.1);color:inherit}
.biz-card h6{font-weight:600;color:#1a237e;margin-bottom:4px}
footer{background:#1a237e;color:#fff;padding:16px;text-align:center;margin-top:40px}
</style>
</head>
<body>
<nav class="navbar navbar-dark"><div class="container">
<a class="navbar-brand" href="/">SME Business Health Platform</a>
<div class="navbar-nav d-flex flex-row gap-3">
<a class="nav-link text-white" href="/">Home</a>
<a class="nav-link text-white" href="/anomalies">Anomalies</a>
<a class="nav-link text-white" href="/health">Health</a>
<a class="nav-link text-white" href="/recommendations">Tips</a>
<a class="nav-link text-white" href="/forecast">Forecast</a>
<a class="nav-link text-white fw-bold" href="/upload">Upload Data</a>
</div></div></nav>
<div class="container mt-4">
<div class="row mb-4">
<div class="col-md-3"><div class="kpi" style="background:linear-gradient(135deg,#1b5e20,#2e7d32)"><p>Total Revenue</p><h2>{{total_rev}}</h2></div></div>
<div class="col-md-3"><div class="kpi" style="background:linear-gradient(135deg,#0d47a1,#1565c0)"><p>Total Profit</p><h2>{{total_profit}}</h2></div></div>
<div class="col-md-3"><div class="kpi" style="background:linear-gradient(135deg,#e65100,#ef6c00)"><p>Avg Margin</p><h2>{{avg_margin}}%</h2></div></div>
<div class="col-md-3"><div class="kpi" style="background:linear-gradient(135deg,#4a148c,#6a1b9a)"><p>Avg Health</p><h2>{{avg_health}}/100</h2></div></div>
</div>
<div class="row">
<div class="col-md-8">
<div class="card-custom"><h5>Monthly Revenue vs Expenses vs Profit</h5><canvas id="trendChart" height="120"></canvas></div>
<div class="card-custom"><h5>Revenue by Business</h5><canvas id="bizChart" height="100"></canvas></div>
</div>
<div class="col-md-4">
<h5 style="color:#1a237e;font-weight:700">Select a Business</h5>
{% for b in businesses %}
<a href="/business/{{b.business_id}}" class="biz-card">
<h6>{{b.business_name}}</h6>
<small>{{b.business_type}} | {{b.city}} | Health: {{b.health_score}}/100</small>
</a>
{% endfor %}
<a href="/upload" class="biz-card" style="border-color:#2e7d32;background:#e8f5e9">
<h6 style="color:#2e7d32">Upload Your Business Data</h6>
<small>Get instant anomaly detection and insights for YOUR business</small>
</a>
</div></div></div>
<footer><p style="margin:0">SME Business Health Platform | Nebulon 26 Hackathon</p></footer>
<script>
new Chart(document.getElementById("trendChart"),{type:"line",data:{labels:{{chart_labels|safe}},datasets:[{label:"Revenue",data:{{chart_revenue|safe}},borderColor:"#2e7d32",backgroundColor:"rgba(46,125,50,.1)",fill:true,tension:.3},{label:"Expenses",data:{{chart_expenses|safe}},borderColor:"#c62828",backgroundColor:"rgba(198,40,40,.1)",fill:true,tension:.3},{label:"Profit",data:{{chart_profit|safe}},borderColor:"#1565c0",backgroundColor:"rgba(21,101,192,.1)",fill:true,tension:.3}]},options:{responsive:true,plugins:{legend:{position:"top"}}}});
new Chart(document.getElementById("bizChart"),{type:"bar",data:{labels:{{biz_names|safe}},datasets:[{label:"Revenue",data:{{biz_revenues|safe}},backgroundColor:"#1565c0"}]},options:{responsive:true,indexAxis:"y"}});
</script>
</body></html>'''

business_html = '''<!DOCTYPE html>
<html>
<head>
<title>{{b.business_name}}</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
<style>
body{background:#f0f2f5;font-family:Segoe UI,sans-serif}
.navbar{background:linear-gradient(135deg,#1a237e,#283593)!important}
.kpi{border:none;border-radius:16px;padding:16px;color:#fff;text-align:center}
.kpi h2{font-size:1.5rem;font-weight:700;margin:4px 0}
.card-custom{background:#fff;border-radius:16px;padding:20px;box-shadow:0 2px 12px rgba(0,0,0,.06);margin-bottom:20px}
.card-custom h5{font-weight:600;color:#1a237e}
.anomaly-card{background:#fff;border-radius:12px;padding:12px;margin-bottom:8px;border-left:5px solid}
.anom-Critical{border-color:#d32f2f;background:#ffebee}
.anom-High{border-color:#f57c00;background:#fff3e0}
.anom-Info{border-color:#1976d2;background:#e3f2fd}
.rec-card{background:#f5f5f5;padding:12px;border-radius:10px;border-left:4px solid #1a237e;margin:8px 0}
footer{background:#1a237e;color:#fff;padding:16px;text-align:center;margin-top:40px}
</style>
</head>
<body>
<nav class="navbar navbar-dark"><div class="container"><a class="navbar-brand" href="/">SME Health Platform</a>
<div class="navbar-nav d-flex flex-row gap-3"><a class="nav-link text-white" href="/">Home</a><a class="nav-link text-white" href="/anomalies">Anomalies</a><a class="nav-link text-white" href="/health">Health</a><a class="nav-link text-white" href="/upload">Upload</a></div></div></nav>
<div class="container mt-4">
<div class="d-flex justify-content-between mb-3"><div><h3 style="color:#1a237e;font-weight:700;margin:0">{{b.business_name}}</h3><p class="text-muted">{{b.business_type}} | {{b.city}}</p></div><a href="/" class="btn btn-outline-primary">Back</a></div>
<div class="row mb-4">
<div class="col"><div class="kpi" style="background:#1b5e20"><p>Revenue</p><h2>{{b.total_revenue_fmt}}</h2></div></div>
<div class="col"><div class="kpi" style="background:#b71c1c"><p>Expenses</p><h2>{{b.total_expenses_fmt}}</h2></div></div>
<div class="col"><div class="kpi" style="background:#0d47a1"><p>Profit</p><h2>{{b.total_profit_fmt}}</h2></div></div>
<div class="col"><div class="kpi" style="background:#e65100"><p>Margin</p><h2>{{b.avg_profit_margin}}%</h2></div></div>
<div class="col"><div class="kpi" style="background:#4a148c"><p>Health</p><h2>{{b.health_score}}/100</h2></div></div>
</div>
<div class="row"><div class="col-md-8"><div class="card-custom"><h5>Monthly P&L</h5><canvas id="pnlChart" height="110"></canvas></div></div>
<div class="col-md-4"><div class="card-custom"><h5>Payments</h5><canvas id="payChart" height="180"></canvas></div></div></div>
<div class="row"><div class="col-md-6"><div class="card-custom"><h5>Margin Trend</h5><canvas id="marginChart" height="120"></canvas></div></div>
<div class="col-md-6"><div class="card-custom"><h5>Health Breakdown</h5><canvas id="scoreChart" height="120"></canvas></div></div></div>
<div class="row">
<div class="col-md-4"><h5 style="color:#1a237e;font-weight:700">Insights</h5><div class="card-custom"><p>Best: <strong>{{b.best_month}}</strong></p><p>Worst: <strong>{{b.worst_month}}</strong></p><p>Top: <strong>{{b.top_selling_category}}</strong></p><p>Payment: <strong>{{b.top_payment_method}}</strong></p><p>Loss Days: <strong>{{b.loss_day_pct}}%</strong></p></div></div>
<div class="col-md-4"><h5 style="color:#1a237e;font-weight:700">Anomalies</h5>{% for a in anomalies %}<div class="anomaly-card anom-{{a.severity}}"><strong>[{{a.severity}}] {{a.title}}</strong><br><small>{{a.date}}</small><br><small>{{a.recommendation}}</small></div>{% endfor %}</div>
<div class="col-md-4"><h5 style="color:#1a237e;font-weight:700">Recommendations</h5>{% for r in recs %}<div class="rec-card"><strong>{{r.title}}</strong><br><small>{{r.recommendation}}</small></div>{% endfor %}
<h5 style="color:#1a237e;font-weight:700;margin-top:16px">Forecast</h5>{% for f in forecasts %}<div class="rec-card"><strong>{{f.title}}</strong><br><small>{{f.message}}</small></div>{% endfor %}</div></div></div>
<footer><p style="margin:0">SME Business Health Platform</p></footer>
<script>
new Chart(document.getElementById("pnlChart"),{type:"bar",data:{labels:{{pnl_labels|safe}},datasets:[{label:"Revenue",data:{{pnl_revenue|safe}},backgroundColor:"#2e7d32"},{label:"Expenses",data:{{pnl_expenses|safe}},backgroundColor:"#c62828"},{label:"Profit",data:{{pnl_profit|safe}},type:"line",borderColor:"#1565c0",fill:false,tension:.3}]},options:{responsive:true}});
new Chart(document.getElementById("payChart"),{type:"doughnut",data:{labels:{{pay_labels|safe}},datasets:[{data:{{pay_values|safe}},backgroundColor:["#2e7d32","#1565c0","#c62828"]}]}});
new Chart(document.getElementById("marginChart"),{type:"line",data:{labels:{{pnl_labels|safe}},datasets:[{label:"Margin",data:{{pnl_margin|safe}},borderColor:"#2e7d32",fill:false,tension:.3}]}});
new Chart(document.getElementById("scoreChart"),{type:"bar",data:{labels:{{score_labels|safe}},datasets:[{data:{{score_values|safe}},backgroundColor:["#2e7d32","#1565c0","#f57c00","#6a1b9a","#00838f","#c62828"]}]},options:{scales:{y:{max:18}}}});
</script></body></html>'''

anomalies_html = '''<!DOCTYPE html>
<html><head><title>Anomalies</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
<style>body{background:#f0f2f5;font-family:Segoe UI,sans-serif}.navbar{background:linear-gradient(135deg,#1a237e,#283593)!important}.kpi{border:none;border-radius:16px;padding:16px;color:#fff;text-align:center}.kpi h2{font-size:1.5rem;font-weight:700}.card-custom{background:#fff;border-radius:16px;padding:20px;box-shadow:0 2px 12px rgba(0,0,0,.06);margin-bottom:20px}.anomaly-card{background:#fff;border-radius:12px;padding:12px;margin-bottom:8px;border-left:5px solid}.anom-Critical{border-color:#d32f2f;background:#ffebee}.anom-High{border-color:#f57c00;background:#fff3e0}.anom-Info{border-color:#1976d2;background:#e3f2fd}footer{background:#1a237e;color:#fff;padding:16px;text-align:center;margin-top:40px}</style></head>
<body><nav class="navbar navbar-dark"><div class="container"><a class="navbar-brand" href="/">SME Health</a><div class="navbar-nav d-flex flex-row gap-3"><a class="nav-link text-white" href="/">Home</a><a class="nav-link text-white active" href="/anomalies">Anomalies</a><a class="nav-link text-white" href="/health">Health</a><a class="nav-link text-white" href="/upload">Upload</a></div></div></nav>
<div class="container mt-4"><h3 style="color:#1a237e;font-weight:700">Anomaly Detection</h3>
<form method="get" class="row mb-4"><div class="col-md-4"><select name="business" class="form-select" onchange="this.form.submit()"><option value="All" {% if selected_biz=="All" %}selected{% endif %}>All</option>{% for b in businesses %}<option value="{{b}}" {% if selected_biz==b %}selected{% endif %}>{{b}}</option>{% endfor %}</select></div>
<div class="col-md-4"><select name="severity" class="form-select" onchange="this.form.submit()"><option value="All" {% if selected_sev=="All" %}selected{% endif %}>All</option><option value="Critical" {% if selected_sev=="Critical" %}selected{% endif %}>Critical</option><option value="High" {% if selected_sev=="High" %}selected{% endif %}>High</option><option value="Info" {% if selected_sev=="Info" %}selected{% endif %}>Info</option></select></div></form>
<div class="row mb-4"><div class="col-md-3"><div class="kpi" style="background:#c62828"><p>Total</p><h2>{{total}}</h2></div></div><div class="col-md-3"><div class="kpi" style="background:#b71c1c"><p>Critical</p><h2>{{critical}}</h2></div></div><div class="col-md-3"><div class="kpi" style="background:#f57c00"><p>High</p><h2>{{high}}</h2></div></div><div class="col-md-3"><div class="kpi" style="background:#1976d2"><p>Info</p><h2>{{info}}</h2></div></div></div>
<div class="row"><div class="col-md-6"><div class="card-custom"><h5>By Severity</h5><canvas id="sevChart" height="120"></canvas></div></div><div class="col-md-6"><div class="card-custom"><h5>By Category</h5><canvas id="catChart" height="120"></canvas></div></div></div>
{% for a in anomalies %}<div class="anomaly-card anom-{{a.severity}}"><div class="d-flex justify-content-between"><div><span class="badge bg-{% if a.severity=='Critical' %}danger{% elif a.severity=='High' %}warning{% else %}info{% endif %}">{{a.severity}}</span> <strong>{{a.title}}</strong></div><span class="text-muted">{{a.date}}</span></div><p class="mb-1 mt-1"><small>{{a.business_name}} | {{a.category}}</small></p><p class="mb-1">{{a.message}}</p><small class="text-success"><strong>Action:</strong> {{a.recommendation}}</small></div>{% endfor %}</div>
<footer><p style="margin:0">SME Business Health Platform</p></footer>
<script>new Chart(document.getElementById("sevChart"),{type:"bar",data:{labels:{{sev_labels|safe}},datasets:[{data:{{sev_values|safe}},backgroundColor:["#d32f2f","#f57c00","#fbc02d","#1976d2"]}]},options:{plugins:{legend:{display:false}}}});new Chart(document.getElementById("catChart"),{type:"bar",data:{labels:{{cat_labels|safe}},datasets:[{data:{{cat_values|safe}},backgroundColor:"#1565c0"}]},options:{indexAxis:"y",plugins:{legend:{display:false}}}});</script></body></html>'''

health_html = '''<!DOCTYPE html>
<html><head><title>Health Scores</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
<style>body{background:#f0f2f5;font-family:Segoe UI,sans-serif}.navbar{background:linear-gradient(135deg,#1a237e,#283593)!important}.card-custom{background:#fff;border-radius:16px;padding:20px;box-shadow:0 2px 12px rgba(0,0,0,.06);margin-bottom:20px}.health-row{background:#fff;border-radius:12px;padding:16px;margin-bottom:12px;border-left:5px solid}.health-excellent{border-color:#2e7d32}.health-good{border-color:#1976d2}.health-average{border-color:#f57c00}footer{background:#1a237e;color:#fff;padding:16px;text-align:center;margin-top:40px}</style></head>
<body><nav class="navbar navbar-dark"><div class="container"><a class="navbar-brand" href="/">SME Health</a><div class="navbar-nav d-flex flex-row gap-3"><a class="nav-link text-white" href="/">Home</a><a class="nav-link text-white" href="/anomalies">Anomalies</a><a class="nav-link text-white active" href="/health">Health</a><a class="nav-link text-white" href="/upload">Upload</a></div></div></nav>
<div class="container mt-4"><h3 style="color:#1a237e;font-weight:700">Health Scores</h3><div class="card-custom"><canvas id="healthChart" height="120"></canvas></div>
{% for b in businesses %}<div class="health-row health-{% if b.health_score >= 80 %}excellent{% elif b.health_score >= 60 %}good{% else %}average{% endif %}"><div class="d-flex justify-content-between align-items-center"><div><h5 style="margin:0"><a href="/business/{{b.business_id}}" style="color:#1a237e;text-decoration:none">{{b.business_name}}</a></h5><small>{{b.business_type}} | {{b.city}}</small></div><div class="text-end"><h3 style="margin:0;color:#1a237e">{{b.health_score}}/100</h3><span class="badge bg-{% if b.health_score >= 80 %}success{% elif b.health_score >= 60 %}primary{% else %}warning{% endif %}">{{b.health_status}}</span></div></div><div class="row mt-2"><div class="col"><small>Revenue: <strong>{{b.total_revenue_fmt}}</strong></small></div><div class="col"><small>Profit: <strong>{{b.total_profit_fmt}}</strong></small></div><div class="col"><small>Margin: <strong>{{b.avg_profit_margin}}%</strong></small></div><div class="col"><small>Loss Days: <strong>{{b.loss_day_pct}}%</strong></small></div></div></div>{% endfor %}</div>
<footer><p style="margin:0">SME Business Health Platform</p></footer>
<script>new Chart(document.getElementById("healthChart"),{type:"bar",data:{labels:{{health_names|safe}},datasets:[{label:"Score",data:{{health_scores|safe}},backgroundColor:{{health_scores|safe}}.map(s=>s>=80?"#2e7d32":s>=60?"#1976d2":s>=40?"#f57c00":"#d32f2f")}]},options:{indexAxis:"y",scales:{x:{max:100}},plugins:{legend:{display:false}}}});</script></body></html>'''

recommendations_html = '''<!DOCTYPE html>
<html><head><title>Recommendations</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
<style>body{background:#f0f2f5;font-family:Segoe UI,sans-serif}.navbar{background:linear-gradient(135deg,#1a237e,#283593)!important}.rec-card{background:#fff;padding:16px;border-radius:12px;border-left:5px solid #1a237e;margin-bottom:12px}.rec-critical{border-color:#d32f2f}.rec-high{border-color:#f57c00}.rec-info{border-color:#1976d2}footer{background:#1a237e;color:#fff;padding:16px;text-align:center;margin-top:40px}</style></head>
<body><nav class="navbar navbar-dark"><div class="container"><a class="navbar-brand" href="/">SME Health</a><div class="navbar-nav d-flex flex-row gap-3"><a class="nav-link text-white" href="/">Home</a><a class="nav-link text-white active" href="/recommendations">Tips</a><a class="nav-link text-white" href="/upload">Upload</a></div></div></nav>
<div class="container mt-4"><h3 style="color:#1a237e;font-weight:700">AI Recommendations</h3><form method="get" class="mb-4"><div class="row"><div class="col-md-4"><select name="business" class="form-select" onchange="this.form.submit()"><option value="All" {% if selected_biz=="All" %}selected{% endif %}>All</option>{% for b in businesses %}<option value="{{b}}" {% if selected_biz==b %}selected{% endif %}>{{b}}</option>{% endfor %}</select></div></div></form>
{% for r in recs %}<div class="rec-card rec-{% if r.severity=='Critical' %}critical{% elif r.severity=='High' %}high{% else %}info{% endif %}"><strong>{% if r.severity=="Critical" %}&#x1f534;{% elif r.severity=="High" %}&#x1f7e0;{% else %}&#x1f535;{% endif %} [{{r.category}}] {{r.title}}</strong><br><small class="text-muted">{{r.business_name}}</small><p class="mb-1 mt-1">{{r.message}}</p><p class="mb-0"><strong>Action:</strong> {{r.recommendation}}</p></div>{% endfor %}</div>
<footer><p style="margin:0">SME Business Health Platform</p></footer></body></html>'''

forecast_html = '''<!DOCTYPE html>
<html><head><title>Forecast</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
<style>body{background:#f0f2f5;font-family:Segoe UI,sans-serif}.navbar{background:linear-gradient(135deg,#1a237e,#283593)!important}.forecast-card{background:#fff;border-radius:12px;padding:16px;border-left:5px solid #1565c0;margin-bottom:12px}footer{background:#1a237e;color:#fff;padding:16px;text-align:center;margin-top:40px}</style></head>
<body><nav class="navbar navbar-dark"><div class="container"><a class="navbar-brand" href="/">SME Health</a><div class="navbar-nav d-flex flex-row gap-3"><a class="nav-link text-white" href="/">Home</a><a class="nav-link text-white active" href="/forecast">Forecast</a><a class="nav-link text-white" href="/upload">Upload</a></div></div></nav>
<div class="container mt-4"><h3 style="color:#1a237e;font-weight:700">Revenue Forecast</h3><form method="get" class="mb-4"><div class="row"><div class="col-md-4"><select name="business" class="form-select" onchange="this.form.submit()"><option value="All" {% if selected_biz=="All" %}selected{% endif %}>All</option>{% for b in businesses %}<option value="{{b}}" {% if selected_biz==b %}selected{% endif %}>{{b}}</option>{% endfor %}</select></div></div></form>
{% for f in forecasts %}<div class="forecast-card"><div class="d-flex justify-content-between"><div><h5 style="margin:0;color:#1a237e">{{f.title}}</h5><small>{{f.business_name}} | {{f.date}}</small></div><div class="text-end"><h4 style="margin:0;color:#2e7d32">{{f.rev_fmt}}</h4><small>Profit: {{f.profit_fmt}}</small></div></div><p class="mb-0 mt-2">{{f.message}}</p></div>{% endfor %}</div>
<footer><p style="margin:0">SME Business Health Platform</p></footer></body></html>'''

# NEW: Upload page
upload_html = '''<!DOCTYPE html>
<html><head><title>Upload Data</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
<style>body{background:#f0f2f5;font-family:Segoe UI,sans-serif}.navbar{background:linear-gradient(135deg,#1a237e,#283593)!important}.card-custom{background:#fff;border-radius:16px;padding:30px;box-shadow:0 2px 12px rgba(0,0,0,.06);margin-bottom:20px}.upload-zone{border:3px dashed #1a237e;border-radius:16px;padding:40px;text-align:center;background:#e8eaf6;cursor:pointer;transition:all .3s}.upload-zone:hover{background:#c5cae9;border-color:#283593}footer{background:#1a237e;color:#fff;padding:16px;text-align:center;margin-top:40px}</style></head>
<body><nav class="navbar navbar-dark"><div class="container"><a class="navbar-brand" href="/">SME Health</a><div class="navbar-nav d-flex flex-row gap-3"><a class="nav-link text-white" href="/">Home</a><a class="nav-link text-white" href="/anomalies">Anomalies</a><a class="nav-link text-white active" href="/upload">Upload</a></div></div></nav>
<div class="container mt-4">
<h3 style="color:#1a237e;font-weight:700">Upload Your Business Data</h3>
<div class="row"><div class="col-md-8">
<div class="card-custom">
<h5 style="color:#1a237e">How It Works</h5>
<div class="row mb-4">
<div class="col-md-4 text-center"><div style="background:#e8f5e9;border-radius:50%;width:60px;height:60px;display:flex;align-items:center;justify-content:center;margin:0 auto 10px;font-size:24px">1</div><strong>Upload CSV</strong><p class="text-muted" style="font-size:.85rem">Upload your daily sales/revenue data</p></div>
<div class="col-md-4 text-center"><div style="background:#e3f2fd;border-radius:50%;width:60px;height:60px;display:flex;align-items:center;justify-content:center;margin:0 auto 10px;font-size:24px">2</div><strong>Select Column</strong><p class="text-muted" style="font-size:.85rem">Choose which column has revenue</p></div>
<div class="col-md-4 text-center"><div style="background:#fff3e0;border-radius:50%;width:60px;height:60px;display:flex;align-items:center;justify-content:center;margin:0 auto 10px;font-size:24px">3</div><strong>Get Insights</strong><p class="text-muted" style="font-size:.85rem">Instant anomaly detection and tips</p></div>
</div>
{% if error %}<div class="alert alert-danger">{{error}}</div>{% endif %}
<form method="post" enctype="multipart/form-data">
<div class="upload-zone mb-3"><h4 style="color:#1a237e">Drop your CSV file here or click to browse</h4><p class="text-muted">Supports .csv files with date and revenue columns</p>
<input type="file" name="file" accept=".csv" class="form-control mt-3" style="max-width:400px;margin:0 auto" required></div>
<button type="submit" class="btn btn-primary btn-lg w-100">Upload & Analyze</button>
</form></div></div>
<div class="col-md-4"><div class="card-custom">
<h5 style="color:#1a237e">CSV Format Example</h5>
<table class="table table-sm table-bordered" style="font-size:.8rem"><thead class="table-dark"><tr><th>date</th><th>revenue</th></tr></thead><tbody><tr><td>2024-01-01</td><td>15000</td></tr><tr><td>2024-01-02</td><td>18000</td></tr><tr><td>2024-01-03</td><td>12000</td></tr><tr><td>2024-01-04</td><td>3000</td></tr><tr><td>2024-01-05</td><td>22000</td></tr></tbody></table>
<h6 class="mt-3" style="color:#1a237e">What We Detect</h6>
<ul style="font-size:.85rem"><li>Unusually low revenue days</li><li>Revenue spikes</li><li>Revenue volatility</li><li>Best and worst days</li><li>Actionable recommendations</li></ul>
</div></div></div></div>
<footer><p style="margin:0">SME Business Health Platform</p></footer></body></html>'''

# NEW: Upload select column page
upload_select_html = '''<!DOCTYPE html>
<html><head><title>Select Column</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
<style>body{background:#f0f2f5;font-family:Segoe UI,sans-serif}.navbar{background:linear-gradient(135deg,#1a237e,#283593)!important}.card-custom{background:#fff;border-radius:16px;padding:20px;box-shadow:0 2px 12px rgba(0,0,0,.06);margin-bottom:20px}footer{background:#1a237e;color:#fff;padding:16px;text-align:center;margin-top:40px}</style></head>
<body><nav class="navbar navbar-dark"><div class="container"><a class="navbar-brand" href="/">SME Health</a></div></nav>
<div class="container mt-4">
<h3 style="color:#1a237e;font-weight:700">File Uploaded Successfully!</h3>
<div class="alert alert-success">Loaded <strong>{{total_rows}}</strong> rows from <strong>{{filename}}</strong></div>
<div class="card-custom"><h5 style="color:#1a237e">Data Preview</h5>{{preview|safe}}</div>
<div class="card-custom"><h5 style="color:#1a237e">Column Information</h5>
<table class="table table-sm table-striped"><thead class="table-dark"><tr><th>Column</th><th>Type</th><th>Non-Null</th><th>Null</th></tr></thead><tbody>{% for c in col_info %}<tr><td>{{c.name}}</td><td>{{c.type}}</td><td>{{c.non_null}}</td><td>{{c.null}}</td></tr>{% endfor %}</tbody></table></div>
<div class="card-custom"><h5 style="color:#1a237e">Select Revenue Column</h5><p>Which column contains your daily revenue/sales amount?</p>
<form method="post" action="/upload/analyze">
<input type="hidden" name="filename" value="{{filename}}">
<select name="revenue_col" class="form-select mb-3" style="max-width:400px">{% for c in numeric_cols %}<option value="{{c}}">{{c}}</option>{% endfor %}</select>
<button type="submit" class="btn btn-primary btn-lg">Run Anomaly Detection</button>
</form></div></div>
<footer><p style="margin:0">SME Business Health Platform</p></footer></body></html>'''

# NEW: Upload results page
upload_results_html = '''<!DOCTYPE html>
<html><head><title>Analysis Results</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
<style>body{background:#f0f2f5;font-family:Segoe UI,sans-serif}.navbar{background:linear-gradient(135deg,#1a237e,#283593)!important}.kpi{border:none;border-radius:16px;padding:16px;color:#fff;text-align:center}.kpi h2{font-size:1.5rem;font-weight:700}.card-custom{background:#fff;border-radius:16px;padding:20px;box-shadow:0 2px 12px rgba(0,0,0,.06);margin-bottom:20px}.anomaly-card{background:#fff;border-radius:12px;padding:12px;margin-bottom:8px;border-left:5px solid}.anom-Critical{border-color:#d32f2f;background:#ffebee}.anom-High{border-color:#f57c00;background:#fff3e0}.anom-Medium{border-color:#fbc02d;background:#fffde7}.anom-Info{border-color:#1976d2;background:#e3f2fd}.rec-card{background:#f5f5f5;padding:12px;border-radius:10px;border-left:4px solid #1a237e;margin:8px 0}footer{background:#1a237e;color:#fff;padding:16px;text-align:center;margin-top:40px}</style></head>
<body><nav class="navbar navbar-dark"><div class="container"><a class="navbar-brand" href="/">SME Health</a><div class="navbar-nav d-flex flex-row gap-3"><a class="nav-link text-white" href="/">Home</a><a class="nav-link text-white" href="/upload">Upload More</a></div></div></nav>
<div class="container mt-4">
<h3 style="color:#1a237e;font-weight:700">Analysis Results: {{filename}}</h3>
<p class="text-muted">Revenue column: <strong>{{revenue_col}}</strong> | Total days: <strong>{{results.total_days}}</strong></p>
<div class="row mb-4">
<div class="col-md-3"><div class="kpi" style="background:#1b5e20"><p>Total Revenue</p><h2>{{results.total_revenue}}</h2></div></div>
<div class="col-md-3"><div class="kpi" style="background:#0d47a1"><p>Avg Daily</p><h2>{{results.avg_revenue}}</h2></div></div>
<div class="col-md-3"><div class="kpi" style="background:#2e7d32"><p>Best Day</p><h2>{{results.max_revenue}}</h2></div></div>
<div class="col-md-3"><div class="kpi" style="background:#c62828"><p>Worst Day</p><h2>{{results.min_revenue}}</h2></div></div>
</div>
<div class="card-custom"><h5 style="color:#1a237e">Revenue with Anomaly Detection</h5><canvas id="revenueChart" height="100"></canvas></div>
<div class="row mb-4">
<div class="col-md-3"><div class="kpi" style="background:#c62828"><p>Total Anomalies</p><h2>{{results.total_anomalies}}</h2></div></div>
<div class="col-md-3"><div class="kpi" style="background:#2e7d32"><p>Normal Days</p><h2>{{results.normal_days}}</h2></div></div>
<div class="col-md-3"><div class="kpi" style="background:#f57c00"><p>Low Revenue</p><h2>{{results.low_days}}</h2></div></div>
<div class="col-md-3"><div class="kpi" style="background:#1976d2"><p>Spikes</p><h2>{{results.spike_days}}</h2></div></div>
</div>
<div class="row">
<div class="col-md-8">
<h5 style="color:#1a237e;font-weight:700">Detected Anomalies</h5>
{% if results.anomalies %}
{% for a in results.anomalies %}
<div class="anomaly-card anom-{{a.severity}}">
<div class="d-flex justify-content-between"><div><span class="badge bg-{% if a.severity=='Critical' %}danger{% elif a.severity=='High' %}warning{% elif a.severity=='Medium' %}warning{% else %}info{% endif %}">{{a.severity}}</span> <strong>{{a.type}}</strong></div><span class="text-muted">{{a.date}}</span></div>
<p class="mb-1 mt-1">Value: <strong>Rs {{a.value}}</strong> | Expected: <strong>Rs {{a.expected}}</strong> | Deviation: <strong>{{a.deviation}}</strong></p>
<small class="text-success"><strong>Action:</strong> {{a.recommendation}}</small>
</div>{% endfor %}
{% else %}<div class="card-custom text-center py-4"><h5 style="color:#2e7d32">No Anomalies Detected!</h5><p>Your revenue is very consistent. Great sign!</p></div>{% endif %}
</div>
<div class="col-md-4">
<h5 style="color:#1a237e;font-weight:700">Volatility Analysis</h5>
<div class="card-custom">
<h4>{{results.volatility}}% <span class="badge bg-{% if results.volatility_status=='High' %}danger{% elif results.volatility_status=='Moderate' %}warning{% else %}success{% endif %}">{{results.volatility_status}}</span></h4>
<p>{{results.volatility_message}}</p>
</div>
<h5 style="color:#1a237e;font-weight:700">Recommendations</h5>
{% for r in results.recommendations %}
<div class="rec-card"><strong>{{r.title}}</strong><p class="mb-1">{{r.message}}</p><small class="text-success"><strong>Action:</strong> {{r.action}}</small></div>
{% endfor %}
</div></div>
<div class="text-center mt-4"><a href="/upload" class="btn btn-primary btn-lg">Upload Another File</a> <a href="/" class="btn btn-outline-primary btn-lg">Back to Dashboard</a></div>
</div>
<footer><p style="margin:0">SME Business Health Platform</p></footer>
<script>
var ctx = document.getElementById("revenueChart").getContext("2d");
var labels = {{chart_labels|safe}};
var values = {{chart_values|safe}};
var meanVal = {{mean_val}};
var lowerVal = {{lower_val}};
var upperVal = {{upper_val}};
var bgColors = values.map(v => v < lowerVal ? "rgba(211,47,47,0.7)" : v > upperVal ? "rgba(255,152,0,0.7)" : "rgba(21,101,192,0.3)");
new Chart(ctx, {type:"bar",data:{labels:labels,datasets:[{label:"Revenue",data:values,backgroundColor:bgColors,borderColor:bgColors.map(c=>c.replace("0.3","1").replace("0.7","1")),borderWidth:1}]},options:{responsive:true,plugins:{legend:{display:false},annotation:{}},scales:{x:{display:false}}}});
</script>
</body></html>'''

# ============================================
# WRITE ALL FILES
# ============================================
with open("app.py", "w", encoding="utf-8") as f:
    f.write(app_code)
print("Created: app.py")

templates = {
    "index.html": index_html,
    "business.html": business_html,
    "anomalies.html": anomalies_html,
    "health.html": health_html,
    "recommendations.html": recommendations_html,
    "forecast.html": forecast_html,
    "upload.html": upload_html,
    "upload_select.html": upload_select_html,
    "upload_results.html": upload_results_html,
}

for name, content in templates.items():
    with open(os.path.join("templates", name), "w", encoding="utf-8") as f:
        f.write(content)
    print("Created: templates/" + name)

print("")
print("All files created!")
print("")
print("Pages:")
print("  /              - Home Dashboard")
print("  /business/<id> - Business Detail")
print("  /anomalies     - Anomaly Detection")
print("  /health        - Health Scores")
print("  /recommendations - AI Tips")
print("  /forecast      - Revenue Forecast")
print("  /upload        - UPLOAD YOUR DATA (NEW!)")
print("")
print("Run: python app.py")
print("Open: http://127.0.0.1:5000")