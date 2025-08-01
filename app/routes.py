from flask import (
    Blueprint,
    render_template,
    request,
    send_file,
    flash,
    redirect,
    url_for,
)
import pandas as pd
import os
from .utils import (
    parse_pdf_statement,
    compute_quant_metrics,
    compute_position_metrics,
    get_sp500_metrics,
)
from . import EXCEL_MASTER, db
from .models import Transaction

bp = Blueprint("main", __name__)


@bp.route("/", methods=["GET"])
def landing():
    return render_template("landing.html")


@bp.route("/upload", methods=["POST"])
def upload_statement():
    file = request.files.get("statement")
    if not file or file.filename == "":
        flash("Please upload a valid PDF file.", "error")
        return redirect(url_for("main.landing"))

    try:
        # Parse PDF
        df_new = parse_pdf_statement(file.stream)

        if df_new.empty:
            flash("No transactions detected.", "error")
            return redirect(url_for("main.landing"))

        # Save to DB
        for _, row in df_new.iterrows():
            tx = Transaction(
                date=row["date"].date(),
                ticker=row["ticker"],
                quantity=row["quantity"],
                price=row["price"],
                action=row["action"],
                value=row["value"],
            )
            db.session.add(tx)
        db.session.commit()

        df_all = pd.read_sql(Transaction.__table__, db.session.bind)

        metrics = compute_quant_metrics(df_all)
        positions = compute_position_metrics(df_all)
        benchmark = get_sp500_metrics(df_all["date"].min(), df_all["date"].max())

        with pd.ExcelWriter(EXCEL_MASTER, engine="openpyxl") as writer:
            df_all.to_excel(writer, sheet_name="Transactions", index=False)
            positions.to_excel(writer, sheet_name="Positions", index=False)
            pd.DataFrame([metrics]).to_excel(
                writer, sheet_name="Portfolio_Metrics", index=False
            )
            pd.DataFrame([benchmark]).to_excel(
                writer, sheet_name="Benchmark", index=False
            )

        return render_template(
            "landing.html", filename=file.filename, metrics=metrics, benchmark=benchmark
        )

    except Exception as e:
        flash(f"Error processing file: {e}", "error")
        return redirect(url_for("main.landing"))


@bp.route("/download", methods=["GET"])
def download_master():
    if os.path.exists(EXCEL_MASTER):
        return send_file(
            str(EXCEL_MASTER),
            as_attachment=True,
            download_name="portfolio_analysis.xlsx",
        )
    flash("No report available for download.", "error")
    return redirect(url_for("main.landing"))
