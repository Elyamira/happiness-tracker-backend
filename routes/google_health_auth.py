from flask import (
    Blueprint,
    request,
    redirect,
    session,
    jsonify,
    current_app,
)

from bson import ObjectId
from app import mongo

from services.google_health.auth import create_google_flow

google_health_auth_bp = Blueprint("google_health_auth", __name__)


@google_health_auth_bp.route(
    "/google-health/connect/<user_id>",
    methods=["GET"]
)
def connect_google_health(user_id):

    if not ObjectId.is_valid(user_id):
        return jsonify({"error": "Invalid user ID"}), 400

    user = mongo.db.users.find_one({
        "_id": ObjectId(user_id)
    })

    if not user:
        return jsonify({"error": "User not found"}), 404

    flow = create_google_flow()

    authorization_url, state = flow.authorization_url(
        access_type="offline",
        prompt="consent",
        include_granted_scopes="true",
    )

    session["google_oauth_state"] = state
    session["google_oauth_user_id"] = user_id

    return redirect(authorization_url)