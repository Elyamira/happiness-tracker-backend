from bson import ObjectId

from app import mongo

def get_workday_average_results(user_id):
    """Calculate average sleep stress feeling and exercise for workdays"""
    pipeline = [
        {
            '$match': {
                'is_workday': True,
                'user_id': ObjectId(user_id)
            }
        },
        {
            '$group': {
                '_id': None,
                'average_general_feeling': {
                    '$avg': '$general_feeling'
                },
                'average_stress_level': {
                    '$avg': '$stress_level'
                },
                'average_sleep_minutes': {
                    '$avg': {
                        '$add': [
                            {'$ifNull': ['$sleep_minutes', 0]},
                            {'$multiply': [{'$ifNull': ['$sleep_hours', 0]}, 60]}
                        ]
                    }
                },
                'average_sport_minutes': {
                    '$avg': '$sport_minutes'
                }
            }
        }
    ]
    result = list(mongo.db.daily_entries.aggregate(pipeline))
    return result[0] if result else {}


def get_weekend_average_results(user_id):
    """Calculate average sleep stress feeling and exercise for weekday"""
    pipeline = [
        {
            '$match': {
                'is_workday': False,
                'user_id': ObjectId(user_id)
            }
        },
        {
            '$group': {
                '_id': None,
                'average_general_feeling': {
                    '$avg': '$general_feeling'
                },
                'average_stress_level': {
                    '$avg': '$stress_level'
                },
                'average_sleep_minutes': {
                    '$avg': {
                        '$add': [
                            {'$ifNull': ['$sleep_minutes', 0]},
                            {'$multiply': [{'$ifNull': ['$sleep_hours', 0]}, 60]}
                        ]
                    }
                },
                'average_sport_minutes': {
                    '$avg': '$sport_minutes'
                }
            }
        }
    ]
    result = list(mongo.db.daily_entries.aggregate(pipeline))
    print(result[0], "RESULT FOR YOU")
    return result[0] if result else {}


def get_general_feeling_all_time(user_id):
    result = list(mongo.db.daily_entries.find({"user_id": ObjectId(user_id)}, {"_id": 0, "general_feeling": 1, "date": 1}))
    return result


def get_sleep_all_time(user_id):
    result = list(mongo.db.daily_entries.find({"user_id": ObjectId(user_id)}, {"_id": 0, "sleep_hours": 1, "sleep_minutes": 1, "date": 1}))
    return result
def get_sleep_between_dates(user_id):
    result = list(mongo.db.daily_entries.find({"user_id": ObjectId(user_id)}, {"_id": 0, "sleep_hours": 1, "sleep_minutes": 1, "date": 1}))
    return result