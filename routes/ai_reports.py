from flask import Blueprint, jsonify,request
from services.ai_report_service import generate_monthly_report, get_latest_report,has_recent_report

ai_reports_bp = Blueprint("ai_reports", __name__)

@ai_reports_bp.route('/reports/monthly/<user_id>', methods=['POST'])
def get_monthly_ai_report(user_id):
    try:
        data = request.get_json(silent=True) or {}
        force = data.get("force", False)

        recent = has_recent_report(user_id)

        if recent and not force:
            return jsonify({
                "warning": "recent_report_exists",
                "created_at": recent["created_at"].isoformat()
            }), 409

        result, status = generate_monthly_report(user_id)

        # 🛡️ Safety check
        if result is None:
            return jsonify({"error": "Empty response from report generator"}), 500

        return jsonify(result), status

    except Exception as e:
        print("🔥 REPORT ERROR:", e)
        return jsonify({
            "error": "Internal server error"
        }), 500

@ai_reports_bp.route('/reports/latest/<user_id>', methods=['GET'])
def latest_report(user_id):
    data, status = get_latest_report(user_id)
    return jsonify(data), status