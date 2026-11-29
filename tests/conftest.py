import os
import tempfile

# app.py initialises its database when imported. Point it at a throw-away file first,
# so running the tests never creates a tickets.db inside the project folder.
os.environ.setdefault("DATABASE_PATH", os.path.join(tempfile.mkdtemp(), "import-time.db"))
