import os

os.environ.setdefault("FLASK_CONFIG", "production")

from application import create_app


app = create_app()
