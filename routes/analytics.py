from flask import Blueprint, jsonify, request
from app import mongo
from services.anlytics_service import get_workday_average_results, get_weekend_average_results,get_general_feeling_all_time, get_sleep_all_time

analytics_bp = Blueprint('analytics', __name__)

@analytics_bp.route('/analytics/<user_id>/workday_weekend_comparison', methods=["GET"])
def workday_weekday_comparison_data(user_id):
    print(user_id, "USER_ID")
    workday_data = get_workday_average_results(user_id)
    weekend_data = get_weekend_average_results(user_id)
    print(workday_data, weekend_data)
    result = {
        "workday": {
            "avgStress": workday_data.get("average_stress_level", 0),
            "avgSleep": workday_data.get("average_sleep_minutes", 0),
            "avgFeeling": workday_data.get("average_general_feeling", 0),
            "avgExercise": workday_data.get("average_sport_minutes", 0)
        },
        "weekend": {
            "avgStress": weekend_data.get("average_stress_level", 0),
            "avgSleep": weekend_data.get("average_sleep_minutes", 0),
            "avgFeeling": weekend_data.get("average_general_feeling", 0),
            "avgExercise": weekend_data.get("average_sport_minutes", 0)
        }
    }

    return jsonify(result)


@analytics_bp.route('/analytics/<user_id>/general_feeling_all_time', methods=["GET"])
def general_feeling_all_time(user_id):
    result = get_general_feeling_all_time(user_id)
    for entry in result:
        entry['date'] = entry['date'].strftime('%Y-%m-%d')
        entry['value'] = entry['general_feeling']
        del entry['general_feeling']
    return jsonify(result)


@analytics_bp.route('/analytics/<user_id>/sleep', methods=["GET"])
def sleep_all_time(user_id):
    start = request.args.get('start')
    end = request.args.get('end')
    result = get_sleep_all_time(user_id)
    for entry in result:
        entry['date'] = entry['date'].strftime('%Y-%m-%d')
        hours = entry.get('sleep_hours') or 0
        minutes = entry.get('sleep_minutes') or 0
        entry['value'] = round(hours + minutes / 60, 2)
        del entry['sleep_hours']
        del entry['sleep_minutes']
    return jsonify(result)