from flask import Blueprint, request, jsonify
from bson import ObjectId
from bson.errors import InvalidId
from app import mongo
from models.user import UserSettings, CustomTag, SelfDiscovery, Medicine, DosageHistory
from services.user_service import get_user_document
from time import time

users_bp = Blueprint('users', __name__)

@users_bp.route('/user/<user_id>', methods=['GET'])
def get_user_by_id(user_id):
    user = get_user_document(user_id)
    if user:
        print(user,"USER")
        print(user.get("settings").get("customTags"), "user.get(customTags)")
        if user.get("settings").get("customTags"):
            tags = user.get("settings").get("customTags")

            for tag in tags:
                print(tag, 'TAG')
                tag["id"] = str(tag["id"])
        return jsonify(user)
    return jsonify({'error': 'User not found'}), 404

@users_bp.route('/user/<user_id>/update_settings', methods=['PUT'])
def update_user_settings(user_id):
    data = request.get_json()

    try:
        # Check if user exists
        user = mongo.db.users.find_one({'_id': ObjectId(user_id)})
        if not user:
            return jsonify({'error': 'User not found'}), 404

        # Create UserSettings object from data
        user_settings = UserSettings(
            age=data.get('age'),
            gender=data.get('gender'),
            track_menstrual_cycle=data.get('trackMenstrualCycle'),
            track_fact_of_the_day = data.get('trackFactOfTheDay'),
            track_word_of_the_day = data.get('trackWordOfTheDay'),
            has_completed_questionnaire=data.get('hasCompletedQuestionnaire'),
            weight=data.get('weight'),
            menstruation_length=data.get('menstruationLength'),
            cycle_length=data.get('cycleLength'),
            # custom_tags=[CustomTag(id=tag['id'], name=tag['name'], color=tag['color'])
            #              for tag in data.get('customTags', [])]
            custom_tags=[CustomTag(**tag) for tag in data.get('customTags', [])],
            medicines=[
                Medicine(
                    id=m.get('id'),
                    name=m.get('name'),
                    dosage=m.get('dosage'),
                    frequency=m.get('frequency'),
                    start_date=m.get('startDate'),  # Maps camelCase to snake_case
                    end_date=m.get('endDate'),  # Maps camelCase to snake_case
                    status=m.get('status'),
                    notes=m.get('notes'),
                    dosage_history=[
                        DosageHistory(
                            dosage=h.get('dosage'),
                            frequency=h.get('frequency'),
                            start_date=h.get('startDate'),
                            end_date=h.get('endDate')
                        ) for h in m.get('dosageHistory', [])
                    ]
                ) for m in data.get('medicines', [])
            ]
        )

        # Validation
        if user_settings.age is not None and (user_settings.age < 0 or user_settings.age > 150):
            return jsonify({'error': 'Age must be between 0 and 150'}), 400
        if user_settings.weight is not None and user_settings.weight <= 0:
            return jsonify({'error': 'Weight must be greater than 0'}), 400
        if user_settings.menstruation_length is not None and not (1 <= user_settings.menstruation_length <= 15):
            return jsonify({'error': 'Menstruation length must be between 1 and 15 days'}), 400
        if user_settings.cycle_length is not None and not (15 <= user_settings.cycle_length <= 50):
            return jsonify({'error': 'Cycle length must be between 15 and 50 days'}), 400

        # Update user settings in database
        result = mongo.db.users.update_one(
            {'_id': ObjectId(user_id)},
            {'$set': {'settings': user_settings.to_dict()}}
        )

        return jsonify({'message': 'User settings updated successfully'}), 200

    except (ValueError, InvalidId):
        return jsonify({'error': 'Invalid user ID format'}), 400

@users_bp.route('/user/<user_id>/add_discovery', methods=['PUT'])
def update_self_discoveries(user_id):
    data = request.get_json()

    try:
        # Check if user exists
        user = mongo.db.users.find_one({'_id': ObjectId(user_id)})
        if not user:
            return jsonify({'error': 'User not found'}), 404
        discovery = SelfDiscovery(**data)
        print(discovery)
        mongo.db.users.update_one(
            {'_id': ObjectId(user_id)},
            {'$push': {'selfDiscoveries': discovery.to_dict()}}
        )

        return jsonify({'message': 'Discovery added successfully'}), 200

    except (ValueError, InvalidId):
        return jsonify({'error': 'Invalid user ID format'}), 400

@users_bp.route('/user/<user_id>/delete_discovery', methods=['PUT'])
def delete_self_discovery_by_id(user_id):
    data = request.get_json()

    try:
        # Check if user exists
        user = mongo.db.users.find_one({'_id': ObjectId(user_id)})
        if not user:
            return jsonify({'error': 'User not found'}), 404
        discovery_id = data
        print(discovery_id, "IDDDDD")
        mongo.db.users.update_one(
            {'_id': ObjectId(user_id)},
            {'$pull': {'selfDiscoveries': {'id': discovery_id}}}
        )

        return jsonify({'message': 'Discovery added successfully'}), 200

    except (ValueError, InvalidId):
        return jsonify({'error': 'Invalid user ID format'}), 400


#To REMOVE THE DISCOVERY BY ID
# mongo.db.users.update_one(
#     {'_id': object_id},
#     {'$pull': {'selfDiscoveries': {'id': discovery_id}}}
# )

@users_bp.route('/user/<user_id>/connect_fitbit', methods=['POST'])
def connect_fitbit(user_id):
    data = request.get_json()
    # Validation
    try:
        user = mongo.db.users.find_one({'_id': ObjectId(user_id)})
        if user:
            tokens = data["tokens"]
            milliseconds = int(time() * 1000)
            tokens["expires_at"] = milliseconds + (data["tokens"]["expires_in"] * 1000)
            result = mongo.db.users.update_one(
                {'_id': ObjectId(user_id)},
                {'$set': {"fitbit": tokens}}
            )
            if result.modified_count:
                return jsonify({'message': 'Token added successfully'})
        return jsonify({'error': 'Entry not found'}), 404
    except ValueError:
        return jsonify({'error': 'Invalid format. Please check your parameters.'}), 400
    # result = mongo.db.users.insert_one(entry.to_dict())
    # return jsonify({'id': str(result.inserted_id)}), 201
