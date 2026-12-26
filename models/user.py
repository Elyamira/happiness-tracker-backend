from typing import Optional, List, Dict, Any
from dataclasses import dataclass


@dataclass
class CustomTag:
    id: str
    name: str
    color: str

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'color': self.color
        }
@dataclass
class SelfDiscovery:
    id: str
    name: str
    type: str
    strength: str
    speed: str
    impact: str
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'type': self.type,
            "strength": self.strength,
            "speed": self.speed,
            "impact": self.impact
        }
@dataclass
class FitbitConnection:
    access_token: str
    expires_in: int
    refresh_token: str
    scope: str
    user_id: str

    def to_dict(self):
        return {
            'access_token': self.access_token,
            'expires_in': self.expires_in,
            'refresh_token': self.refresh_token,
            'scope': self.scope,
            'user_id': self.user_id
        }


class Medicine:
    def __init__(self, id, name, frequency, status, dosage=None, start_date=None, end_date=None, notes=None, dosage_history=None):
        self.id = id
        self.name = name
        self.dosage = dosage
        self.frequency = frequency
        self.start_date = start_date
        self.end_date = end_date
        self.status = status
        self.notes = notes
        self.dosage_history = dosage_history or []

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "dosage": self.dosage,
            "frequency": self.frequency,
            "startDate": self.start_date,
            "endDate": self.end_date,
            "status": self.status,
            "notes": self.notes,
            "dosageHistory": [h.to_dict() for h in self.dosage_history]
        }





@dataclass
class UserSettings:
    age: Optional[int] = None
    gender: Optional[str] = None
    track_menstrual_cycle: Optional[bool] = None
    track_word_of_the_day: Optional[bool] = None
    track_fact_of_the_day: Optional[bool] = None
    has_completed_questionnaire: Optional[bool] = None
    weight: Optional[float] = None
    custom_tags: Optional[List[CustomTag]] = None
    menstruation_length: Optional[int] = None
    cycle_length: Optional[int] = None
    medicines: Optional[List[Medicine]] = None

    def to_dict(self):
        result = {}
        if self.age is not None:
            result['age'] = self.age
        if self.gender is not None:
            result['gender'] = self.gender
        if self.track_menstrual_cycle is not None:
            result['trackMenstrualCycle'] = self.track_menstrual_cycle
        if self.track_word_of_the_day is not None:
            result['trackWordOfTheDay'] = self.track_word_of_the_day
        if self.track_fact_of_the_day is not None:
            result['trackFactOfTheDay'] = self.track_fact_of_the_day
        if self.has_completed_questionnaire is not None:
            result['hasCompletedQuestionnaire'] = self.has_completed_questionnaire
        if self.weight is not None:
            result['weight'] = self.weight
        if self.custom_tags is not None:
            result['customTags'] = [tag.to_dict() for tag in self.custom_tags]
        if self.menstruation_length is not None:
            result['menstruationLength'] = self.menstruation_length
        if self.cycle_length is not None:
            result['cycleLength'] = self.cycle_length
        if self.medicines is not None:
            result['medicines'] = [m.to_dict() for m in self.medicines]
        return result

class DosageHistory:
    def __init__(self, dosage, frequency, start_date, end_date):
        self.dosage = dosage
        self.frequency = frequency
        self.start_date = start_date
        self.end_date = end_date

    def to_dict(self):
        return {
            "dosage": self.dosage,
            "frequency": self.frequency,
            "startDate": self.start_date,
            "endDate": self.end_date
        }


class User:
    def __init__(self, data: Dict[str, Any]):
        self.id = data.get('id')
        self.name = data.get('name')

        # Handle settings
        settings_data = data.get('settings', {})
        if isinstance(settings_data, dict):
            # Convert camelCase to snake_case for Python
            python_settings = {
                'age': settings_data.get('age'),
                'gender': settings_data.get('gender'),
                'track_menstrual_cycle': settings_data.get('trackMenstrualCycle'),
                'track_fact_of_the_day': settings_data.get('trackFactOfTheDay'),
                'track_word_of_the_day': settings_data.get('trackWordOfTheDay'),
                'has_completed_questionnaire': settings_data.get('hasCompletedQuestionnaire'),
                'weight': settings_data.get('weight'),
                'menstruation_length': settings_data.get('menstruationLength'),
                'cycle_length': settings_data.get('cycleLength'),


            }

            # Handle custom tags
            custom_tags_data = settings_data.get('customTags', [])
            if custom_tags_data:
                python_settings['custom_tags'] = [CustomTag(**tag) for tag in custom_tags_data]

            # Manually map medicines to handle camelCase -> snake_case
            medicines_data = settings_data.get('medicines', [])
            if medicines_data:
                processed_medicines = []
                for m in medicines_data:
                    # Map history first
                    history_data = m.get('dosageHistory', [])
                    history = [
                        DosageHistory(
                            dosage=h.get('dosage'),
                            frequency=h.get('frequency'),
                            start_date=h.get('startDate'),
                            end_date=h.get('endDate')
                        ) for h in history_data
                    ]

                    # Create Medicine object with explicit mapping
                    processed_medicines.append(Medicine(
                        id=m.get('id'),
                        name=m.get('name'),
                        dosage=m.get('dosage'),
                        frequency=m.get('frequency'),
                        start_date=m.get('startDate'),
                        end_date=m.get('endDate'),
                        status=m.get('status'),
                        notes=m.get('notes'),
                        dosage_history=history
                    ))
                python_settings['medicines'] = processed_medicines

            self.settings = UserSettings(**{k: v for k, v in python_settings.items() if v is not None})

        else:
            self.settings = UserSettings()

        # Handle Fitbit connection
        fitbit_data = data.get('fitbit_connection_token')
        if fitbit_data and isinstance(fitbit_data, dict):
            self.fitbit_connection_token = FitbitConnection(**fitbit_data)
        else:
            self.fitbit_connection_token = None
        # -------- SELF DISCOVERIES --------
        discoveries_data = data.get('selfDiscoveries') or []

        self.self_discoveries: List[SelfDiscovery] = [
            SelfDiscovery(**d) for d in discoveries_data
        ]

    def to_dict(self):
        result = {
            'id': self.id,
            'name': self.name,
            'settings': self.settings.to_dict(),
            'selfDiscoveries': [d.to_dict() for d in self.self_discoveries]
        }

        if self.fitbit_connection_token:
            result['fitbit_connection_token'] = self.fitbit_connection_token.to_dict()

        return result