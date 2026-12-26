# services/user_service.py
from bson import ObjectId
from app import mongo

def get_user_document(user_id):
    try:
        user = mongo.db.users.find_one({'_id': ObjectId(user_id)})
        print(user_id)
        if user:
            user['id'] = str(user.pop('_id'))
            return user
        return None
    except Exception:
        return None