from dotenv import load_dotenv
load_dotenv()

from services.google_health.auth import google_health_auth_bp
from flask import Flask
from flask_pymongo import PyMongo
from flask_cors import CORS
from config import Config



# Initialize global variables
from extensions import mongo


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Initialize extensions
    mongo.init_app(app)

    # Setup CORS
    CORS(app, resources={
        r"/api/*": {
            "origins": "*",
            "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
            "allow_headers": ["Content-Type", "Authorization"],
            "max_age": 3600
        }
    })

    # Add CORS headers to all responses
    @app.after_request
    def after_request(response):
        response.headers.add('Access-Control-Allow-Origin', '*')
        response.headers.add('Access-Control-Allow-Headers', 'Content-Type,Authorization')
        response.headers.add('Access-Control-Allow-Methods', 'GET,PUT,POST,DELETE,OPTIONS')
        return response

    # Register blueprints
    from routes.entries import entries_bp
    from routes.analytics import analytics_bp
    from routes.users import users_bp
    from routes.fitbit import google_health_bp
    from routes.ai_reports import ai_reports_bp
    from routes.builtin_tags import builtin_tags_bp

    app.register_blueprint(entries_bp, url_prefix='/api')
    app.register_blueprint(analytics_bp, url_prefix='/api')
    app.register_blueprint(users_bp, url_prefix='/api')
    app.register_blueprint(google_health_bp, url_prefix='/api')
    app.register_blueprint(ai_reports_bp, url_prefix='/api')
    app.register_blueprint(builtin_tags_bp, url_prefix='/api')
    app.register_blueprint(google_health_auth_bp, url_prefix='/api')
    return app


if __name__ == '__main__':
    app = create_app()
    app.run(debug=True)