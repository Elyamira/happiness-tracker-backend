# from datetime import datetime, timedelta
# from flask import Blueprint, jsonify
# import requests
#
# from services.google_health.auth import get_google_health_token
# from services.user_service import get_user_document
#
# google_health_bp = Blueprint("google_health", __name__)
#
# GOOGLE_HEALTH_BASE_URL = "https://health.googleapis.com/v4/users/me"
#
#
# def fetch_health_data(user, user_id, data_type, date, reconcile=False):
#
#     access_token = get_google_health_token(user_id)
#     if not access_token:
#         return jsonify({"error": "Google Health access token not found"}), 401
#
#     try:
#         selected_date = datetime.strptime(date, "%Y-%m-%d").date()
#     except ValueError:
#         return jsonify({"error": "Invalid date format. Use YYYY-MM-DD."}), 400
#
#     next_date = selected_date + timedelta(days=1)
#     filter_expression = " "
#     if data_type == "sleep":
#         filter_expression = (
#             f'sleep.interval.civil_end_time >= "{date}" AND '
#             f'sleep.interval.civil_end_time < "{next_date}"'
#         )
#     if data_type == "active-minutes":
#         filter_expression = (
#             f'active_minutes.interval.civil_start_time >= "{date}" AND '
#             f'active_minutes.interval.civil_start_time < "{next_date}"'
#         )
#
#     endpoint = f"{GOOGLE_HEALTH_BASE_URL}/dataTypes/{data_type}/dataPoints"
#     if data_type == "active-minutes":
#         endpoint += ":dailyRollUp"
#     if reconcile:
#         endpoint += ":reconcile"
#
#     params = {"filter": filter_expression}
#
#     if reconcile:
#         params["dataSourceFamily"] = "users/me/dataSourceFamilies/google-wearables"
#     headers = {
#         "Authorization": f"Bearer {access_token}",
#         "Accept": "application/json",
#     }
#
#     try:
#         response = requests.get(
#             endpoint,
#             headers=headers,
#             params=params,
#             timeout=20,
#         )
#         print(response, "Elya")
#
#         if response.status_code == 401:
#             return jsonify({"error": "Google Health access token expired"}), 401
#         response.raise_for_status()
#
#         return jsonify(response.json()), 200
#
#     except requests.exceptions.RequestException as error:
#         status_code = (
#             error.response.status_code
#             if error.response is not None
#             else 502
#         )
#
#         return jsonify({
#             "error": "Failed to communicate with Google Health API",
#             "details": str(error),
#         }), status_code
#
# @google_health_bp.route(
#     "/google-health/<user_id>/sleep/<date>",
#     methods=["GET"],
# )
# def get_sleep_by_date(user_id, date):
#     user = get_user_document(user_id)
#
#     if not user:
#         return jsonify({"error": "User not found"}), 404
#
#     return fetch_health_data(
#         user,
#         user_id,
#         data_type="sleep",
#         date=date,
#         reconcile=True,
#     )
#
#
# @google_health_bp.route(
#     "/google-health/<user_id>/exercise/<date>",
#     methods=["POST"],
# )
# def get_exercise_by_date(user_id, date):
#     user = get_user_document(user_id)
#
#     if not user:
#         return jsonify({"error": "User not found"}), 404
#
#     return fetch_health_data(
#         user,
#         user_id,
#         data_type="active-minutes",
#         date=date,
#         reconcile=True,
#     )

from datetime import datetime, timedelta

import requests
from flask import Blueprint, jsonify

from services.google_health.auth import get_google_health_token
from services.user_service import get_user_document


google_health_bp = Blueprint("google_health", __name__)

GOOGLE_HEALTH_BASE_URL = "https://health.googleapis.com/v4/users/me"

GOOGLE_WEARABLES_SOURCE = (
    "users/me/dataSourceFamilies/google-wearables"
)


def get_google_headers(user_id):
    access_token = get_google_health_token(user_id)

    if not access_token:
        return None

    return {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/json",
    }


def fetch_sleep_data(user_id, date, reconcile=False):
    """Fetch sleep data for a specific date."""

    try:
        selected_date = datetime.strptime(date, "%Y-%m-%d").date()
    except ValueError:
        return jsonify({
            "error": "Invalid date format. Use YYYY-MM-DD."
        }), 400

    next_date = selected_date + timedelta(days=1)

    headers = get_google_headers(user_id)

    if not headers:
        return jsonify({
            "error": "Google Health access token not found"
        }), 401

    endpoint = (
        f"{GOOGLE_HEALTH_BASE_URL}/dataTypes/sleep/dataPoints"
    )

    if reconcile:
        endpoint += ":reconcile"

    params = {
        "filter": (
            f'sleep.interval.civil_end_time >= "{date}" AND '
            f'sleep.interval.civil_end_time < "{next_date}"'
        )
    }

    if reconcile:
        params["dataSourceFamily"] = GOOGLE_WEARABLES_SOURCE

    try:
        response = requests.get(
            endpoint,
            headers=headers,
            params=params,
            timeout=20,
        )

        if response.status_code == 401:
            return jsonify({
                "error": "Google Health access token expired"
            }), 401

        response.raise_for_status()

        return jsonify(response.json()), 200

    except requests.exceptions.RequestException as error:
        status_code = (
            error.response.status_code
            if error.response is not None
            else 502
        )

        return jsonify({
            "error": "Failed to communicate with Google Health API",
            "details": str(error),
        }), status_code


def fetch_active_minutes_daily_rollup(user_id, date):
    """Fetch daily aggregated active minutes."""

    try:
        selected_date = datetime.strptime(date, "%Y-%m-%d").date()
    except ValueError:
        return jsonify({
            "error": "Invalid date format. Use YYYY-MM-DD."
        }), 400

    next_date = selected_date + timedelta(days=1)

    headers = get_google_headers(user_id)

    if not headers:
        return jsonify({
            "error": "Google Health access token not found"
        }), 401

    endpoint = (
        f"{GOOGLE_HEALTH_BASE_URL}/dataTypes/"
        "active-minutes/dataPoints:dailyRollUp"
    )

    payload = {
        "range": {
            "start": {
                "date": {
                    "year": selected_date.year,
                    "month": selected_date.month,
                    "day": selected_date.day,
                },
                "time": {
                    "hours": 0,
                    "minutes": 0,
                    "seconds": 0,
                    "nanos": 0,
                },
            },
            "end": {
                "date": {
                    "year": next_date.year,
                    "month": next_date.month,
                    "day": next_date.day,
                },
                "time": {
                    "hours": 0,
                    "minutes": 0,
                    "seconds": 0,
                    "nanos": 0,
                },
            },
        },
        "windowSizeDays": 1,
        "dataSourceFamily": GOOGLE_WEARABLES_SOURCE,
    }

    try:
        response = requests.post(
            endpoint,
            headers=headers,
            json=payload,
            timeout=20,
        )

        if response.status_code == 401:
            return jsonify({
                "error": "Google Health access token expired"
            }), 401

        response.raise_for_status()

        data = response.json()
        rollup_points = data.get("rollupDataPoints", [])

        if not rollup_points:
            return jsonify({
                "date": date,
                "total_active_minutes": None,
                "by_activity_level": [],
            }), 200

        active_minutes = rollup_points[0].get("activeMinutes")

        if active_minutes is None:
            return jsonify({
                "date": date,
                "total_active_minutes": None,
                "by_activity_level": [],
            }), 200

        activity_levels = active_minutes.get(
            "activeMinutesRollupByActivityLevel",
            [],
        )

        total_active_minutes = sum(
            int(item["activeMinutesSum"])
            for item in activity_levels
        )

        return jsonify({
            "date": date,
            "total_active_minutes": total_active_minutes,
            "by_activity_level": activity_levels,
        }), 200

    except requests.exceptions.RequestException as error:
        status_code = (
            error.response.status_code
            if error.response is not None
            else 502
        )

        return jsonify({
            "error": "Failed to communicate with Google Health API",
            "details": str(error),
        }), status_code


# --------------------------------------------------
# Routes
# --------------------------------------------------

@google_health_bp.route(
    "/google-health/<user_id>/sleep/<date>",
    methods=["GET"],
)
def get_sleep_by_date(user_id, date):
    user = get_user_document(user_id)

    if not user:
        return jsonify({"error": "User not found"}), 404

    return fetch_sleep_data(
        user_id,
        date,
        reconcile=True,
    )


@google_health_bp.route(
    "/google-health/<user_id>/exercise/<date>",
    methods=["POST"],
)
def get_exercise_by_date(user_id, date):
    user = get_user_document(user_id)

    if not user:
        return jsonify({"error": "User not found"}), 404

    return fetch_active_minutes_daily_rollup(
        user_id,
        date,
    )
