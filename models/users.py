from models.util import one


def get_by_username(db, username):
    return one(db, "SELECT * FROM users WHERE username = ?", (username,))


def get_by_id(db, user_id):
    return one(db, "SELECT * FROM users WHERE id = ?", (user_id,))


def update_password(db, user_id, password_hash):
    db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (password_hash, user_id))
