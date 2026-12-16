
from flask import Flask, render_template

from database import initialize_database
from repositories.dashboard_repository import DashboardRepository

app = Flask(__name__)

# Initialize the database when the application starts
initialize_database()


@app.route("/")
def dashboard():

    dashboard_data = DashboardRepository.get_dashboard_data()

    return render_template(
        "dashboard.html",
        **dashboard_data
    )


if __name__ == "__main__":
    app.run(debug=True)
