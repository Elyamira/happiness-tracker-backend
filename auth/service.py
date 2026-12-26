class AuthService:

    def __init__(self, identity_repository):
        self.identity_repository = identity_repository

    def find_or_create_identity(self, provider, profile):
        provider_account_id = profile["sub"]

        identity = self.identity_repository.find_by_provider_identity(
            provider,
            provider_account_id,
        )

        if identity:
            return identity["user_id"]

        # New identity:
        # Apply your account-linking / user-provisioning policy here.
        raise NotImplementedError("User provisioning not implemented")