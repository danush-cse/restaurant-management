from flask import Blueprint, Response, jsonify, request

from database import get_db
from routes.helpers import login_required, owner_required
from services.reports_service import bills_csv, build_report, dashboard, items_csv, resolve_range

bp = Blueprint("reports", __name__)


@bp.get("/api/dashboard")
@login_required
def dashboard_stats():
    return jsonify(dashboard(get_db()))


@bp.get("/api/reports")
@owner_required
def reports():
    start, end = resolve_range(request.args.get("from", ""), request.args.get("to", ""))
    return jsonify(build_report(get_db(), start, end))


@bp.get("/api/reports/export.csv")
@owner_required
def export_csv():
    start, end = resolve_range(request.args.get("from", ""), request.args.get("to", ""))
    kind = request.args.get("kind", "bills")
    if kind == "items":
        content = items_csv(get_db(), start, end)
        filename = f"item-sales-{start.isoformat()}-to-{end.isoformat()}.csv"
    elif kind == "bills":
        content = bills_csv(get_db(), start, end)
        filename = f"sales-{start.isoformat()}-to-{end.isoformat()}.csv"
    else:
        from services.errors import AppError

        raise AppError("Choose bills or items to export")
    return Response(
        "\ufeff" + content,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
