"""
Main entry point for the application.
Run this file to start the Flask server.
"""
from app import create_app

app = create_app()

if __name__ == '__main__':
    app.run(debug=True)