# Improvement Guide

A step-by-step, self-contained guide to hardening and cleaning up this Flask +
MongoDB wellbeing API. Work top to bottom — items are ordered by priority.
Each task has **why**, **where**, and **how** (with copy-pasteable code).

> **Local dev vs. before deploy.** This project currently runs locally only, so
> the 🔴 "security" items are not emergencies yet. Locally, the order that gives
> you the most value is: **6 (bugs) → 10 (hygiene) → 7–9 (polish)**. Treat the
> items marked **🚀 BEFORE DEPLOY** as a checklist to complete *before this ever
> leaves your machine* — at that point they become mandatory. The privacy
> section (#11) also only fully matters once real users and a real server are
> involved, but a few habits are worth adopting now.

Check things off as you go:

- [x] 6. Fix the correctness bugs  ← **done** (see "What's already fixed" below)
- [ ] 10. Project hygiene (requirements, gitignore, README, tests)
- [ ] 7. Replace `print()` with logging
- [ ] 8. Add input validation (Pydantic)
- [ ] 9. De-duplicate code
- [ ] 1. Rotate & move the Fitbit secret out of source  🚀 BEFORE DEPLOY
- [ ] 2. Lock down CORS  🚀 BEFORE DEPLOY
- [ ] 3. Make debug mode env-driven  🚀 BEFORE DEPLOY
- [ ] 4. Remove / guard `/init-db`  🚀 BEFORE DEPLOY
- [ ] 5. Add authentication  🚀 BEFORE DEPLOY
- [ ] 11. Protect user privacy (health notes, overviews)  🚀 BEFORE DEPLOY

---

## What's already fixed (step 6)

These correctness bugs have been fixed in the code for you:

- **Route slashes** — `routes/users.py` and `routes/fitbit.py` routes now start
  with `/` (were producing `/apiuser/...`).
- **Status code typo** — `routes/users.py` now returns `400`, not `40`.
- **None-crash on validation** — `routes/entries.py` checks `stress_level` /
  `general_feeling` for `None` before the range comparison, and the message now
  matches the range. `create_entry` also wraps the `ObjectId(user_id)` conversion.
- **Bad ObjectId handling** — all handlers now catch `(ValueError, InvalidId)`
  so a malformed id returns 400 instead of an unhandled 500.
- **Sleep formatting** — `routes/analytics.py` now returns real decimal hours
  (`8h30m → 8.5`), not the misleading `"8.30"` string.
- **Datetimes** — `services/ai_report_service.py` uses timezone-aware
  `datetime.now(timezone.utc)` instead of the deprecated, naive `datetime.utcnow()`.
- **Fitbit refresh** — `services/fitbit.py` `refresh_fitbit` now returns
  `True`/`False`, keeps the in-memory user in sync with the new token, and logs
  failures; the routes return **502** when a refresh fails instead of silently
  using the stale token.

---

## 1. Rotate & move the Fitbit secret out of source  🔴

**Why:** `CLIENT_ID` / `CLIENT_SECRET` are hardcoded in `services/fitbit.py`.
Anyone with the source has your Fitbit app credentials. Because the secret is
already exposed, you must **rotate it**, not just hide it.

**How:**

1. Go to <https://dev.fitbit.com/apps>, open your app, and regenerate the
   client secret.
2. Add both values to your `.env` file (never commit this file):

   ```dotenv
   FITBIT_CLIENT_ID=23QPJQ
   FITBIT_CLIENT_SECRET=<your-new-rotated-secret>
   ```

3. Expose them through `config.py`:

   ```python
   class Config:
       MONGO_URI = os.environ.get('MONGO_URI')
       GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
       FITBIT_CLIENT_ID = os.environ.get("FITBIT_CLIENT_ID")
       FITBIT_CLIENT_SECRET = os.environ.get("FITBIT_CLIENT_SECRET")
       DEBUG = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
   ```

4. In `services/fitbit.py`, delete the two hardcoded constants and read from
   config instead:

   ```python
   from flask import current_app

   def refresh_fitbit(user):
       client_id = current_app.config["FITBIT_CLIENT_ID"]
       client_secret = current_app.config["FITBIT_CLIENT_SECRET"]
       credentials = f"{client_id}:{client_secret}"
       ...
   ```

---

## 2. Lock down CORS  🔴

**Why:** In `app.py`, `origins: "*"` plus the manual `after_request` headers lets
**any** website call your API, and the two mechanisms emit duplicate/conflicting
`Access-Control-Allow-*` headers.

**How:** Delete the entire `@app.after_request` block (lines ~28-34) and
configure `flask-cors` once with your real frontend origin:

```python
CORS(app, resources={
    r"/api/*": {
        "origins": ["http://localhost:5173", "https://your-frontend.com"],
        "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        "allow_headers": ["Content-Type", "Authorization"],
        "max_age": 3600,
    }
})
```

Put the origin list in an env var (e.g. `CORS_ORIGINS`) so dev and prod differ.

---

## 3. Make debug mode env-driven  🔴

**Why:** `debug=True` is hardcoded in `run.py`, `app.py`, and `config.py`. Debug
mode exposes the Werkzeug interactive console — remote code execution if it ever
runs in production.

**How:**

- `config.py`: already handled in step 1 (`DEBUG` read from `FLASK_DEBUG`).
- `run.py` and the `__main__` block in `app.py`: let Flask use the config value
  instead of a literal:

  ```python
  if __name__ == '__main__':
      app = create_app()
      app.run(debug=app.config["DEBUG"])
  ```

Keep `FLASK_DEBUG=true` in your local `.env`; leave it unset in production.

---

## 4. Remove / guard `/init-db`  🔴

**Why:** `POST /api/init-db` (`routes/entries.py`) calls
`delete_many({})` — it wipes the entire `daily_entries` collection and is
publicly callable with no auth.

**How:** The cleanest fix is to delete the route and move the seed data into a
standalone script (e.g. `scripts/seed.py`) you run manually. If you must keep an
endpoint, gate it behind an admin token and never register it in production:

```python
import os
if os.environ.get("FLASK_DEBUG", "false").lower() == "true":
    app.register_blueprint(dev_bp, url_prefix='/api')
```

---

## 5. Add authentication  🟠

**Why:** Every endpoint takes `user_id` straight from the URL with no verification.
Anyone can read, update, or delete any user's data by guessing an ObjectId. This
is the biggest architectural gap.

**How (JWT, the common choice):**

1. Install: `pip install flask-jwt-extended`
2. Initialize in `app.py`:

   ```python
   from flask_jwt_extended import JWTManager
   jwt = JWTManager()
   # inside create_app:
   app.config["JWT_SECRET_KEY"] = os.environ["JWT_SECRET_KEY"]  # from .env
   jwt.init_app(app)
   ```

3. Add a login route that verifies credentials and issues a token:

   ```python
   from flask_jwt_extended import create_access_token
   access_token = create_access_token(identity=str(user["_id"]))
   ```

4. Protect routes and derive the user from the token instead of the URL:

   ```python
   from flask_jwt_extended import jwt_required, get_jwt_identity

   @entries_bp.route('/entries', methods=['GET'])
   @jwt_required()
   def get_user_entries():
       user_id = get_jwt_identity()   # trusted, not from the URL
       ...
   ```

   Then drop `<user_id>` from the URL patterns. At minimum, until you refactor
   all routes, add `@jwt_required()` and assert
   `get_jwt_identity() == user_id` inside each handler.

---

## 6. Fix the correctness bugs  🟠

Work through each — they're small and independent.

**6a. Missing leading slash on routes** — `routes/users.py` and `routes/fitbit.py`
use `@..._bp.route('user/...')`. With `url_prefix='/api'` this produces
`/apiuser/...`. Add the slash:

```python
@users_bp.route('/user/<user_id>', methods=['GET'])
```

**6b. Invalid status code** — `routes/users.py:82` returns `400` written as `40`.
Fix the typo.

**6c. Validation message & None handling** — `routes/entries.py:19-22`:
- The range check `0 <= stress_level <= 10` contradicts the message "between 1
  and 10". Decide on one range and make them agree.
- `stress_level` / `general_feeling` default to `None` in `DailyEntry`, so the
  comparison raises `TypeError` (uncaught → 500). Validate presence first:

  ```python
  if entry.stress_level is None or not 0 <= entry.stress_level <= 10:
      return jsonify({'error': 'Stress level must be between 0 and 10'}), 400
  ```

**6d. Catch the right exception for bad ObjectIds** — an invalid id raises
`bson.errors.InvalidId`, not `ValueError`, so your `except ValueError` misses it.

```python
from bson.errors import InvalidId
...
except (ValueError, InvalidId):
    return jsonify({'error': 'Invalid format. Please check your parameters.'}), 400
```

**6e. Sleep value formatting** — `routes/analytics.py:48` builds
`f"{hours}.{minutes}"`, so 8h30m becomes `"8.30"` and reads as 8.3 hours. Return
total minutes or a true decimal instead:

```python
entry['value'] = round(entry['sleep_hours'] + entry['sleep_minutes'] / 60, 2)
```

**6f. Deprecated / mixed datetimes** — `services/ai_report_service.py` mixes
`datetime.now(timezone.utc)` (aware) with `datetime.utcnow()` (naive, and
deprecated in 3.12+). Standardize on timezone-aware UTC everywhere:

```python
now = datetime.now(timezone.utc)
# replace every datetime.utcnow() with the above
```

**6g. `refresh_fitbit` failure is silent** — if the refresh call fails it returns
`None` and the caller keeps using the expired token. Raise or return a status the
caller checks, and surface a 502 to the client.

---

## 7. Replace `print()` with logging  🟡

**Why:** There are dozens of debug `print()`s (`"RESULT FOR YOU"`, `"IDDDDD"`,
emoji logs) scattered through routes and services. They clutter output and can't
be filtered or silenced.

**How:** Configure logging once in `app.py`:

```python
import logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
```

Then in each module:

```python
import logging
logger = logging.getLogger(__name__)
...
logger.debug("workday data: %s", workday_data)
```

Delete the throwaway prints entirely. Find them all with:

```bash
grep -rn "print(" --include="*.py" .
```

---

## 8. Add input validation (Pydantic)  🟡

**Why:** Raw JSON is passed straight into model constructors. `models/user.py` is
mostly hand-written camelCase↔snake_case mapping that a schema library replaces
for free, with real validation and clear error messages.

**How:**

1. `pip install pydantic`
2. Define a model per payload, using aliases for camelCase:

   ```python
   from pydantic import BaseModel, Field, field_validator

   class UserSettingsIn(BaseModel):
       age: int | None = Field(default=None, ge=0, le=150)
       weight: float | None = Field(default=None, gt=0)
       menstruation_length: int | None = Field(default=None, ge=1, le=15, alias="menstruationLength")
       cycle_length: int | None = Field(default=None, ge=15, le=50, alias="cycleLength")
       # ...
   ```

3. In the route, parse and let validation errors become 400s:

   ```python
   from pydantic import ValidationError

   try:
       settings = UserSettingsIn.model_validate(request.get_json())
   except ValidationError as e:
       return jsonify({"error": e.errors()}), 400
   ```

This removes the manual range checks in `routes/users.py` and most of the mapping
code in `models/user.py`.

---

## 9. De-duplicate code  🟡

- **`services/anlytics_service.py` is misspelled** → rename to
  `analytics_service.py` and update the import in `routes/analytics.py`.
- **`get_workday_average_results` / `get_weekend_average_results`** are identical
  except for `is_workday`. Collapse into one:

  ```python
  def get_average_results(user_id, is_workday):
      pipeline = [
          {'$match': {'is_workday': is_workday, 'user_id': ObjectId(user_id)}},
          {'$group': { ... }},   # unchanged
      ]
      result = list(mongo.db.daily_entries.aggregate(pipeline))
      return result[0] if result else {}
  ```

- **`get_general_feeling_all_time` / `get_sleep_all_time` /
  `get_sleep_between_dates`** are near-identical finders — parameterize the
  projection.
- **Entry serialization** (stringify `_id`/`user_id`, format `date`) is copy-pasted
  in every handler in `routes/entries.py`. Extract one helper:

  ```python
  def serialize_entry(entry):
      entry['_id'] = str(entry['_id'])
      entry['user_id'] = str(entry['user_id'])
      entry['date'] = entry['date'].strftime('%Y-%m-%d')
      return entry
  ```

---

## 10. Project hygiene  🟢

**10a. Pin dependencies.** There's no `requirements.txt`. Generate one from your
working venv:

```bash
pip freeze > requirements.txt
```

Or, better, maintain a `pyproject.toml` with top-level deps only.

**10b. Add `.gitignore`.** This isn't a git repo yet. Run `git init`, then create
`.gitignore`:

```gitignore
.venv/
__pycache__/
*.pyc
.env
.DS_Store
.idea/
```

Verify `.env` is ignored **before** your first commit so the secret never lands
in history.

**10c. Write a README** covering: what the app does, required env vars
(`MONGO_URI`, `GEMINI_API_KEY`, `FITBIT_CLIENT_ID`, `FITBIT_CLIENT_SECRET`,
`JWT_SECRET_KEY`, `FLASK_DEBUG`, `CORS_ORIGINS`), how to install, and how to run.

**10d. Add tests.** Start with `pytest` + `mongomock` against the service
functions — they hold the logic worth protecting:

```bash
pip install pytest mongomock
```

```python
# tests/test_analytics.py
def test_average_results_empty(monkeypatch):
    # mock mongo, assert get_average_results returns {} with no entries
    ...
```

Even five tests covering the bugs in step 6 will stop them from regressing.

---

## 11. Protect user privacy  🚀 BEFORE DEPLOY

**Why:** `gratitude_notes`, `day_overview`, `health_overview`, `menstrual_data`,
meals, medicines and moods are **sensitive personal health data**. In many
jurisdictions (GDPR, and health-data rules like HIPAA-adjacent regimes) this is a
"special category" that carries legal obligations once real users exist. The goal
is simple: **only the owning user (and the systems they consent to) can ever see
their entries, and even you the operator minimize what you can see.**

Work through these roughly in order. Items marked *(adopt now)* are cheap habits
worth starting even in local dev.

### 11a. Access control is the foundation *(adopt now: design for it)*
Privacy is meaningless without step **5 (authentication)**. Every read must be
scoped to the authenticated user. The pattern to enforce everywhere:

```python
@entries_bp.route('/entries', methods=['GET'])
@jwt_required()
def get_user_entries():
    user_id = get_jwt_identity()          # from the token, never the URL
    query = {'user_id': ObjectId(user_id)}
    ...
```

Never let a client pass a `user_id` that selects *whose* data is returned. The
owner is always derived from the token. Audit every query in `routes/` and
`services/` with this lens.

### 11b. Encrypt in transit — HTTPS only
When you deploy, terminate TLS (HTTPS) at your proxy/host so notes never travel
in plaintext. Then tell Flask the cookies/sessions are HTTPS-only:

```python
app.config.update(
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)
```

Redirect all HTTP → HTTPS at the load balancer or with `flask-talisman`.

### 11c. Encrypt at rest
- **Database level:** enable encryption-at-rest on your MongoDB
  (MongoDB Atlas enables it by default; self-hosted supports WiredTiger
  encryption). This protects against stolen disks/backups.
- **Field level (defense in depth):** for the most sensitive free-text
  (`health_overview`, `menstrual_data`), consider application-layer encryption so
  even a DB breach yields ciphertext. MongoDB has
  [Client-Side Field Level Encryption](https://www.mongodb.com/docs/manual/core/csfle/);
  a lighter option is encrypting those fields yourself before insert:

  ```python
  from cryptography.fernet import Fernet   # pip install cryptography
  fernet = Fernet(current_app.config["FIELD_ENCRYPTION_KEY"])  # key from .env, NOT code

  encrypted = fernet.encrypt(health_overview.encode())   # store this
  plaintext = fernet.decrypt(stored).decode()            # on read
  ```

  Trade-off: encrypted fields can't be queried/aggregated server-side, so only do
  this for text you never filter on.

### 11d. Secure the AI report path
`services/ai_report_service.py` sends entries to the Gemini API — i.e. private
health data leaves your server to a third party.

- **Disclose it.** Users must know (and ideally consent) that their data is sent
  to Google for analysis. Put it in your privacy policy and a settings toggle.
- **Send the minimum.** You already use `compact_entry` and truncate notes to 200
  chars — good. Consider dropping `menstrual_data` and medicine names from the
  payload unless they're essential to the report.
- **Check data-retention terms** of the Gemini API tier you use (whether prompts
  are retained or used for training) and pick one that doesn't retain health data.

### 11e. Minimize logging of sensitive data *(adopt now)*
This ties into step 7. Several `print()`s currently dump whole entries/users
(e.g. `print(entry["menstrual_data"])` in `routes/entries.py`, `print(user)` in
`services/fitbit.py`). **Never log note/health content or tokens.** When you move
to `logging`, log IDs and counts, not bodies:

```python
logger.info("fetched %d entries for user %s", len(entries), user_id)   # good
logger.debug("entry: %s", entry)                                       # bad — leaks content
```

### 11f. Data lifecycle & user rights *(design now, implement before deploy)*
GDPR-style rights are much easier if you plan for them:
- **Deletion ("right to be forgotten"):** one endpoint that removes a user and
  *all* their `daily_entries` and `ai_reports` in one go. You already delete
  entries by id — add a cascade on user deletion.
- **Export ("data portability"):** an endpoint returning all of a user's data as
  JSON.
- **Retention:** decide how long to keep `ai_reports` and old entries; delete or
  archive beyond that window instead of keeping everything forever.

### 11g. Lock down secrets & the DB *(partly adopt now)*
- The `FIELD_ENCRYPTION_KEY`, `JWT_SECRET_KEY`, Mongo credentials and API keys all
  live in `.env` / a secrets manager — never in code or git (see step 1 and 10b).
- In production, bind MongoDB to a private network, require auth, and don't expose
  port 27017 publicly. Locally, at least enable auth so your dev DB isn't wide open.

**Minimum privacy bar before any real user data touches this app:** 11a (auth
scoping) + 11b (HTTPS) + 11c database-level encryption + 11d (AI disclosure) +
11e (no sensitive logging).

---

## Suggested order of attack

**Right now (local dev):**
1. ~~**Correctness bugs** (step 6)~~ — done.
2. **Hygiene** (step 10) — requirements, gitignore, README so the project is
   reproducible and safe to commit. Do 10b (`.gitignore` + `.env`) first so the
   Fitbit secret never lands in git history.
3. **Polish** (steps 7–9) — logging (also a privacy win, 11e), validation,
   de-duplication. One at a time, ideally with a test or two.
4. **Adopt-now privacy habits** — 11a (design every query to scope by the
   token-derived user) and 11e (never log sensitive content).

**Before this ever leaves your machine (🚀 BEFORE DEPLOY):**
5. Security pass — steps 1–4 (secret, CORS, debug, `/init-db`).
6. **Authentication** (step 5) — the foundation for all privacy.
7. **Privacy hardening** (step 11) — HTTPS, encryption at rest, AI disclosure,
   data-lifecycle endpoints.
