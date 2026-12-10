import os

from application import create_app


os.environ.setdefault("FLASK_CONFIG", "development")
app = create_app()


if __name__ == "__main__":
    app.run(debug=app.config["DEBUG"], port=5000)
