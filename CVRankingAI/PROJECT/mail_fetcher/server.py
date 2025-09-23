from flask import Flask, send_from_directory
import os
app = Flask(__name__)
UPLOAD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")
@app.route('/cv/<filename>')
def get_cv(filename):
    """ Sert un fichier PDF via une URL. """
    return send_from_directory(UPLOAD_DIR, filename)
if __name__ == "__main__":
    app.run(debug=True, port=5000)
