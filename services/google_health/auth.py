import logging
from time import time

import requests
from bson import ObjectId, errors as bson_errors
from flask import Blueprint, request, jsonify, current_app
from google_auth_oauthlib.flow import Flow

from extensions import mongo

logger = logging.getLogger(__name__)

google_health_auth_bp = Blueprint(
    "google_health_auth",
    __name__,
)

GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_IDENTITY_URL = "https://health.googleapis.com/v4/users/me/identity"

# Refresh the token slightly before it actually expires.
TOKEN_EXPIRY_BUFFER_MS = 5 * 60 * 1000


class GoogleHealthAuthError(Exception):
    """Raised when Google Health authentication cannot be completed."""

    def __init__(self, message, code="GOOGLE_AUTH_ERROR", status_code=401):
        super().__init__(message)
        self.code = code
        self.status_code = status_code


def _get_google_oauth_config():
    """Return Google OAuth configuration from Flask app config."""

    client_id = current_app.config.get("GOOGLE_CLIENT_ID")
    client_secret = current_app.config.get("GOOGLE_CLIENT_SECRET")
    redirect_uri = current_app.config.get("GOOGLE_REDIRECT_URI")

    if not all([client_id, client_secret, redirect_uri]):
        logger.error("Google OAuth configuration is incomplete")
        raise GoogleHealthAuthError(
            "Google OAuth is not configured",
            code="GOOGLE_OAUTH_NOT_CONFIGURED",
            status_code=500,
        )

    return client_id, client_secret, redirect_uri


def create_google_flow():
    """Create a Google OAuth flow for connecting a Google Health account."""

    client_id, client_secret, redirect_uri = _get_google_oauth_config()

    client_config = {
        "web": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": GOOGLE_TOKEN_URL,
            "redirect_uris": [redirect_uri],
        }
    }

    return Flow.from_client_config(
        client_config,
        scopes=[
            "https://www.googleapis.com/auth/googlehealth.activity_and_fitness.readonly"
        ],
        redirect_uri=redirect_uri,
    )

def _get_user_object_id(user_id):
    """Validate and convert a user ID to MongoDB ObjectId."""

    try:
        return ObjectId(user_id)
    except (bson_errors.InvalidId, TypeError):
        raise GoogleHealthAuthError(
            "Invalid user ID",
            code="INVALID_USER_ID",
            status_code=400,
        )


def _get_user(user_id):
    """Retrieve a user by ID."""

    object_id = _get_user_object_id(user_id)
    user = mongo.db.users.find_one({"_id": object_id})

    if not user:
        raise GoogleHealthAuthError(
            "User not found",
            code="USER_NOT_FOUND",
            status_code=404,
        )

    return object_id, user


def refresh_google_health_token(user_id):
    """
    Exchange the stored refresh token for a new access token.

    Updates the user's Google Health credentials in MongoDB.
    Returns the new access token.
    """

    object_id, user = _get_user(user_id)

    google_health = user.get("google_health") or {}
    refresh_token = google_health.get("refresh_token")

    if not refresh_token:
        raise GoogleHealthAuthError(
            "Google Health refresh token is missing. Please reconnect your account.",
            code="RECONNECT_REQUIRED",
            status_code=401,
        )

    client_id, client_secret, _ = _get_google_oauth_config()

    try:
        response = requests.post(
            GOOGLE_TOKEN_URL,
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
            timeout=15,
        )
    except requests.RequestException:
        logger.exception("Google access token refresh request failed")
        raise GoogleHealthAuthError(
            "Could not contact Google token service",
            code="GOOGLE_TOKEN_SERVICE_UNAVAILABLE",
            status_code=502,
        )

    if not response.ok:
        error_data = response.json() if response.content else {}
        error_code = error_data.get("error")

        if error_code == "invalid_grant":
            logger.warning(
                "Google refresh token is invalid or revoked for user %s",
                object_id,
            )
            raise GoogleHealthAuthError(
                "Google Health connection has expired. Please reconnect your account.",
                code="RECONNECT_REQUIRED",
                status_code=401,
            )

        logger.error(
            "Google token refresh failed with status %s",
            response.status_code,
        )

        raise GoogleHealthAuthError(
            "Google access token refresh failed",
            code="TOKEN_REFRESH_FAILED",
            status_code=502,
        )

    tokens = response.json()

    access_token = tokens.get("access_token")
    expires_in = tokens.get("expires_in")

    if not access_token or not expires_in:
        logger.error("Google returned an incomplete refresh token response")
        raise GoogleHealthAuthError(
            "Google returned an incomplete token response",
            code="INVALID_TOKEN_RESPONSE",
            status_code=502,
        )

    now = int(time() * 1000)

    # Google usually does not return a new refresh token during refresh.
    # Preserve the existing one.
    updated_credentials = {
        "access_token": access_token,
        "refresh_token": tokens.get("refresh_token") or refresh_token,
        "token_type": tokens.get(
            "token_type",
            google_health.get("token_type", "Bearer"),
        ),
        "scope": tokens.get("scope") or google_health.get("scope"),
        "expires_at": now + int(expires_in) * 1000,
    }

    mongo.db.users.update_one(
        {"_id": object_id},
        {
            "$set": {
                "google_health.access_token": updated_credentials["access_token"],
                "google_health.refresh_token": updated_credentials["refresh_token"],
                "google_health.token_type": updated_credentials["token_type"],
                "google_health.scope": updated_credentials["scope"],
                "google_health.expires_at": updated_credentials["expires_at"],
            }
        },
    )

    logger.info("Google Health access token refreshed for user %s", object_id)

    return access_token


def get_google_health_token(user_id):
    """
    Return a valid Google Health access token.

    If the stored token is expired or about to expire, refresh it automatically.
    """

    _, user = _get_user(user_id)

    google_health = user.get("google_health") or {}

    access_token = google_health.get("access_token")
    expires_at = google_health.get("expires_at")

    if not access_token or not expires_at:
        raise GoogleHealthAuthError(
            "Google Health is not connected. Please connect your account.",
            code="GOOGLE_HEALTH_NOT_CONNECTED",
            status_code=401,
        )

    now = int(time() * 1000)

    # Use the existing access token if it has not expired
    # and is not within the expiry buffer.
    if now < int(expires_at) - TOKEN_EXPIRY_BUFFER_MS:
        return access_token

    # Otherwise refresh it automatically.
    return refresh_google_health_token(user_id)


@google_health_auth_bp.route(
    "/google-health/exchange",
    methods=["POST"],
)
def exchange_google_health():
    """
    Exchange the authorization code received from Google
    for access and refresh tokens.
    """

    data = request.get_json(silent=True) or {}

    code = data.get("code")
    user_id = data.get("user_id")

    if not code or not user_id:
        return jsonify({
            "error": "Missing authorization code or user ID"
        }), 400

    try:
        object_id, user = _get_user(user_id)
    except GoogleHealthAuthError as error:
        return jsonify({
            "error": str(error),
            "code": error.code,
        }), error.status_code

    try:
        client_id, client_secret, redirect_uri = _get_google_oauth_config()
    except GoogleHealthAuthError as error:
        return jsonify({
            "error": str(error),
            "code": error.code,
        }), error.status_code

    # 1. Exchange authorization code for Google tokens.
    try:
        token_response = requests.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": client_id,
                "client_secret": client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
            timeout=15,
        )
    except requests.RequestException:
        logger.exception("Google token request failed")
        return jsonify({
            "error": "Could not contact Google token service"
        }), 502

    if not token_response.ok:
        logger.error(
            "Google token exchange failed with status %s",
            token_response.status_code,
        )
        return jsonify({
            "error": "Google token exchange failed"
        }), 400

    tokens = token_response.json()

    access_token = tokens.get("access_token")
    expires_in = tokens.get("expires_in")

    if not access_token or not expires_in:
        return jsonify({
            "error": "Google returned an incomplete token response"
        }), 502

    # 2. Verify that the user has a linked Google Health account.
    try:
        identity_response = requests.get(
            GOOGLE_IDENTITY_URL,
            headers={
                "Authorization": f"Bearer {access_token}",
            },
            timeout=15,
        )
    except requests.RequestException:
        logger.exception("Google Health identity request failed")
        return jsonify({
            "error": "Could not verify Google Health account"
        }), 502

    if not identity_response.ok:
        logger.error(
            "Google Health identity verification failed with status %s",
            identity_response.status_code,
        )

        if identity_response.status_code == 400:
            return jsonify({
                "error": "Google Health account is not linked",
                "code": "ACCOUNT_NOT_LINKED",
            }), 412

        return jsonify({
            "error": "Google Health identity verification failed"
        }), 400

    identity = identity_response.json()

    # 3. Preserve an existing refresh token if Google doesn't return one.
    existing_health = user.get("google_health") or {}

    refresh_token = (
        tokens.get("refresh_token")
        or existing_health.get("refresh_token")
    )

    if not refresh_token:
        return jsonify({
            "error": (
                "Google did not provide a refresh token. "
                "Reconnect with consent."
            )
        }), 400

    now = int(time() * 1000)

    google_health = {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": tokens.get("token_type", "Bearer"),
        "scope": tokens.get("scope"),
        "expires_at": now + int(expires_in) * 1000,
        "connected_at": now,
        "identity": identity,
    }

    # 4. Save credentials under a separate Google Health field.
    mongo.db.users.update_one(
        {"_id": object_id},
        {
            "$set": {
                "google_health": google_health,
            }
        },
    )

    return jsonify({
        "message": "Google Health connected successfully",
        "connected": True,
    }), 200