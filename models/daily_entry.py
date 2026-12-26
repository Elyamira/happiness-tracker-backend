from datetime import datetime

class DailyEntry:
    def __init__(self, data):
        self.date = data.get('date', datetime.now())
        # Convert string date to datetime if needed
        if isinstance(self.date, str):
            self.date = datetime.strptime(self.date, '%Y-%m-%d')
        self.stress_level = data.get('stress_level')  # 0-10
        self.social_activities = data.get('social_activities', [])  # List of activities
        self.sleep_minutes = data.get('sleep_minutes')
        self.sleep_hours = data.get('sleep_hours')
        # self.meals = data.get('meals', [])  # List of meal objects
        self.is_workday = data.get('is_workday', True)
        self.is_holiday = data.get('is_holiday', False)
        self.is_sick_day = data.get('is_sick_day', False)
        self.learning_activities = data.get('learning_activities', [])  # List of learning activity objects
        self.sport_minutes = data.get('sport_minutes', 0)
        # self.phone_usage_hours = data.get('phone_usage_hours', 0)
        self.general_feeling = data.get('general_feeling')  # 1-10
        self.gratitude_notes = data.get('gratitude_notes', '')
        self.day_overview = data.get('day_overview', '')
        self.health_overview = data.get('health_overview', '')
        self.user_id = data.get('user_id', None)  # Object id
        self.menstrual_data = data.get('menstrual_data', None)  # Optional menstrual data field
        self.custom_tags = data.get('custom_tags', [])  # list of custom tags ids
        self.word_of_the_day = data.get('word_of_the_day', '')
        self.fact_of_the_day = data.get('fact_of_the_day', '')

    def to_dict(self):
        return {
            'date': self.date,
            'stress_level': self.stress_level,
            'social_activities': self.social_activities,
            'sleep_minutes': self.sleep_minutes,
            'sleep_hours': self.sleep_hours,
            # 'meals': self.meals,
            'is_workday': self.is_workday,
            'is_holiday': self.is_holiday,
            "is_sick_day": self.is_sick_day,
            'learning_activities': self.learning_activities,
            'sport_minutes': self.sport_minutes,
            # 'phone_usage_hours': self.phone_usage_hours,
            'general_feeling': self.general_feeling,
            'gratitude_notes': self.gratitude_notes,
            'day_overview': self.day_overview,
            'health_overview': self.health_overview,
            'user_id': self.user_id,
            'menstrual_data': self.menstrual_data,
            'custom_tags': self.custom_tags,
            'word_of_the_day': self.word_of_the_day,
            'fact_of_the_day': self.fact_of_the_day
        }