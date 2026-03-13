from flask import Flask
from routes.main_routes import main_bp
from routes.payment_routes import payment_bp
import os
app = Flask(__name__, 
            template_folder=os.path.join(os.path.dirname(__file__), "templates"))
app.secret_key = "fuel_station_final_secret"

app.register_blueprint(main_bp)
app.register_blueprint(payment_bp)


if __name__ == "__main__":
    import os
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
