from flask import Blueprint, request, jsonify
from bson import ObjectId
from bson.errors import InvalidId
from datetime import datetime
from models.daily_entry import DailyEntry
from app import mongo
from dateutil.parser import parse


entries_bp = Blueprint('entries', __name__)


@entries_bp.route('/entry/<user_id>', methods=['POST'])
def create_entry(user_id):
    data = request.get_json()
    entry = DailyEntry(data)
    try:
        entry.user_id = ObjectId(user_id)
    except (ValueError, InvalidId):
        return jsonify({'error': 'Invalid user id format'}), 400

    # Validation
    if entry.stress_level is None or not 0 <= entry.stress_level <= 10:
        return jsonify({'error': 'Stress level must be between 0 and 10'}), 400
    if entry.general_feeling is None or not 1 <= entry.general_feeling <= 10:
        return jsonify({'error': 'General feeling must be between 1 and 10'}), 400
    if not entry.user_id:
        return jsonify({'error': 'User id is not provided'}), 400

    result = mongo.db.daily_entries.insert_one(entry.to_dict())
    return jsonify({'id': str(result.inserted_id)}), 201


@entries_bp.route('/entry/<user_id>/<entry_id>', methods=['GET'])
def get_entry(entry_id, user_id):
    try:
        entry = mongo.db.daily_entries.find_one({
            '$and': [
                {"user_id": ObjectId(user_id)},
                {"_id": ObjectId(entry_id)}
            ]})

        if entry:
            entry['_id'] = str(entry['_id'])
            entry['user_id'] = str(entry['user_id'])
            # Convert datetime objects to string format for JSON serialization
            entry['date'] = entry['date'].strftime('%Y-%m-%d')
            print(entry["menstrual_data"])
            return jsonify(entry)

        return jsonify({'error': 'Entry not found'}), 404
    except (ValueError, InvalidId):
        return jsonify({'error': 'Invalid format. Please check your parameters.'}), 400
# date should be Date object 2025-01-05T00:00:00.000+00:00

@entries_bp.route('/entry_by_date/<user_id>/<date>', methods=['GET'])
def getEntryByUserIdAndDate(user_id, date):
    try:
        parsed_date = parse(date)
        # Normalize time to midnight if necessary
        # normalized_date = parsed_date.replace(hour=0, minute=0, second=0, microsecond=0)
        entry = mongo.db.daily_entries.find_one({
            '$and': [
                {"user_id": ObjectId(user_id)},
                {"date": parse(date)}
            ]})
        if entry:
            entry['_id'] = str(entry['_id'])
            entry['user_id'] = str(entry['user_id'])
            # Convert datetime objects to string format for JSON serialization
            entry['date'] = entry['date'].strftime('%Y-%m-%d')
            return jsonify(entry)

        return jsonify({'error': 'Entry not found'}), 404
    except (ValueError, InvalidId):
        return jsonify({'error': 'Invalid format. Please check your parameters.'}), 400

@entries_bp.route('/entry/<entry_id>', methods=['PUT'])
def update_entry(entry_id):
    try:
        data = request.get_json()
        data['user_id'] = ObjectId(data["user_id"])
        entry = DailyEntry(data)
        print(entry,"entry")
        print(entry.to_dict(),"entry")
        result = mongo.db.daily_entries.update_one(
            {'_id': ObjectId(entry_id)},
            {'$set': entry.to_dict()}
        )
        if result.matched_count:
            return jsonify({
                'message': 'Entry updated successfully',
                'modified': result.modified_count > 0
            })
        return jsonify({'error': 'Entry not found'}), 404
    except (ValueError, InvalidId):
        return jsonify({'error': 'Invalid format. Please check your parameters.'}), 400


@entries_bp.route('/entry/<entry_id>', methods=['DELETE'])
def delete_entry(entry_id):
    try:
        result = mongo.db.daily_entries.delete_one(
            {'_id': ObjectId(entry_id)}
        )
        if result.deleted_count:
            return jsonify({'message': 'Entry deleted successfully'})
        return jsonify({'error': 'Entry not found'}), 404
    except (ValueError, InvalidId):
        return jsonify({'error': 'Invalid format. Please check your parameters.'}), 400


@entries_bp.route('/entries/<user_id>', methods=['GET'])
def get_user_entries(user_id):
    print(request.args)
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    print(start_date)
    print(end_date)

    query = {}
    if start_date and end_date and user_id:
        try:
            start = datetime.strptime(start_date, '%Y-%m-%d')
            end = datetime.strptime(end_date, '%Y-%m-%d').replace(hour=23, minute=59, second=59)
            query['date'] = {'$gte': start, '$lte': end}
            query['user_id'] = ObjectId(user_id)
        except ValueError:
            return jsonify({'error': 'Invalid date format. Use YYYY-MM-DD'}), 400

    entries = list(mongo.db.daily_entries.find(query).sort('date', -1))

    for entry in entries:
        entry['_id'] = str(entry['_id'])
        entry['user_id'] = str(entry['user_id'])
        entry['date'] = entry['date'].strftime('%Y-%m-%d')

    return jsonify(entries)


@entries_bp.route('/init-db', methods=['POST'])
def initialize_database():
    try:
        example_entries = [
            {
                "date": datetime(2024, 1, 5),
                "stress_level": 5,
                "social_activities": [
                    {
                        "activity_type": "coffee with friends",
                        "duration_minutes": 60
                    },
                    {
                        "activity_type": "family dinner",
                        "duration_minutes": 120
                    }
                ],
                "sleep_hours": 8,
                "sleep_minutes": 0,
                "meals": [
                    {
                        "type": "breakfast",
                        "is_healthy": True,
                        "notes": "Oatmeal with fruits"
                    },
                    {
                        "type": "lunch",
                        "is_healthy": True,
                        "notes": "Grilled chicken salad"
                    },
                    {
                        "type": "dinner",
                        "is_healthy": False,
                        "notes": "Pizza"
                    }
                ],
                "is_workday": True,
                "is_holiday": False,
                "learning_activities": [
                    {
                        "activity": "Python programming",
                        "minutes": 45
                    },
                    {
                        "activity": "Reading tech blogs",
                        "minutes": 30
                    }
                ],
                "sport_minutes": 30,
                # "phone_usage_hours": 2.5,
                "general_feeling": 8,
                "gratitude_notes": "Grateful for completing my project on time and having dinner with family"
            },
            {
                "date": datetime(2024, 1, 6),
                "stress_level": 3,
                "social_activities": [
                    {
                        "activity_type": "movie with friends",
                        "duration_minutes": 180
                    }
                ],
                "sleep_hours": 8,
                "sleep_minutes": 0,
                # "meals": [
                #     {
                #         "type": "breakfast",
                #         "is_healthy": True,
                #         "notes": "Smoothie bowl"
                #     },
                #     {
                #         "type": "lunch",
                #         "is_healthy": True,
                #         "notes": "Quinoa bowl"
                #     },
                #     {
                #         "type": "dinner",
                #         "is_healthy": True,
                #         "notes": "Grilled fish with vegetables"
                #     }
                # ],
                "is_workday": False,
                "is_holiday": False,
                "learning_activities": [
                    {
                        "activity": "Online course",
                        "minutes": 60
                    }
                ],
                "sport_minutes": 45,
                # "phone_usage_hours": 3.0,
                "general_feeling": 9,
                "gratitude_notes": "Enjoyed a relaxing weekend with friends and made healthy choices"
            }
        ]

        # Clear existing entries
        mongo.db.daily_entries.delete_many({})

        # Insert example entries
        mongo.db.daily_entries.insert_many(example_entries)

        return jsonify({'message': 'Database initialized successfully with example data'}), 200
    except Exception as e:
        return jsonify({'error': f'Failed to initialize database: {str(e)}'}), 500