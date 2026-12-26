from datetime import datetime, timezone

class UserIdentityRepository:

    def __init__(self, db):
        self.collection = db.user_identities

    def find_by_provider_identity(self, provider, provider_account_id):
        return self.collection.find_one({
            "provider": provider,
            "provider_account_id": provider_account_id,
        })

    def create(self, user_id, provider, provider_account_id, email, email_verified):
        now = datetime.now(timezone.utc)

        identity = {
            "user_id": user_id,
            "provider": provider,
            "provider_account_id": provider_account_id,
            "email": email,
            "email_verified": email_verified,
            "created_at": now,
            "updated_at": now,
            "last_login_at": now,
        }

        return self.collection.insert_one(identity)