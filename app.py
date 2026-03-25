from flask import Flask, render_template, request, jsonify, redirect, url_for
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
        numbers = re.findall(r"-?[0-9]+\\.?[0-9]*", val)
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
    cash_val = round(bm["cash_pct"].mean(),1) if "cash_pct" in bm.columns else 33
    upi_val = round(bm["upi_pct"].mean(),1) if "upi_pct" in bm.columns else 33
    card_val = round(bm["card_pct"].mean(),1) if "card_pct" in bm.columns else 34
    other_val = round(100 - cash_val - upi_val - card_val, 1)
    if other_val < 0:
        other_val = 0
    pay_labels = json.dumps(["Cash","UPI","Card","Other"])
    pay_values = json.dumps([cash_val, upi_val, card_val, other_val])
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
    print("  Smart Financial Health System for Small Business")
    print("  Open: http://127.0.0.1:5000")
    print("=" * 50)
    print("")
    app.run(debug=True, port=5000)
