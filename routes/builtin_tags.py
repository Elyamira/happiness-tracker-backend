from flask import Blueprint, jsonify
from bson.errors import InvalidId
from app import mongo


builtin_tags_bp = Blueprint('builtin_tags', __name__)

@builtin_tags_bp.route('/builtin_tags', methods=['GET'])
def get_builtin_tags():
    try:
        tags = list(mongo.db.builtin_tags.find())
        print(tags[0])
        for tag in tags:
            tag['id'] = str(tag.pop('_id'))
            tag['name'] = tag['display_name']
        return jsonify(tags)
    except (ValueError, InvalidId):
        return jsonify({'error': "Couldn't fetch tags, something went wrong."}), 400