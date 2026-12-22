import os
import re
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from flask_login import (
    LoginManager,
    UserMixin,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash

load_dotenv()


def get_database_url() -> str:
    url = os.environ.get("DATABASE_URL", "sqlite:///todo.db").strip()
    # SQLAlchemy 2.x requires postgresql:// instead of legacy postgres://
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    return url


app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

is_production = bool(os.environ.get("RENDER") or os.environ.get("COOKIE_SECURE", "").lower() == "true")
secret_key = os.environ.get("SECRET_KEY")
if not secret_key:
    if is_production:
        raise RuntimeError("SECRET_KEY environment variable must be set in production.")
    secret_key = "dev-only-change-before-deploy"

app.config.update(
    SECRET_KEY=secret_key,
    SQLALCHEMY_DATABASE_URI=get_database_url(),
    SQLALCHEMY_TRACK_MODIFICATIONS=False,
    SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True},
    PERMANENT_SESSION_LIFETIME=timedelta(days=7),
    REMEMBER_COOKIE_DURATION=timedelta(days=7),
    # CSRF tokens last as long as the session, so forms on a long-open tab keep working
    WTF_CSRF_TIME_LIMIT=None,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=is_production,
    REMEMBER_COOKIE_HTTPONLY=True,
    REMEMBER_COOKIE_SAMESITE="Lax",
    REMEMBER_COOKIE_SECURE=is_production,
)

db = SQLAlchemy(app)
csrf = CSRFProtect(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Please log in to access your lists."
login_manager.login_message_category = "info"

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# --- Models ---

class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    lists = db.relationship("TodoList", backref="owner", cascade="all, delete-orphan", lazy=True)

    def set_password(self, raw_password: str) -> None:
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)


class TodoList(db.Model):
    __tablename__ = "todo_lists"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    items = db.relationship("TodoItem", backref="todo_list", cascade="all, delete-orphan", lazy=True)

    @property
    def open_count(self) -> int:
        return sum(1 for item in self.items if not item.is_done)


class TodoItem(db.Model):
    __tablename__ = "todo_items"

    id = db.Column(db.Integer, primary_key=True)
    list_id = db.Column(db.Integer, db.ForeignKey("todo_lists.id"), nullable=False, index=True)
    text = db.Column(db.String(500), nullable=False)
    is_done = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


@login_manager.user_loader
def load_user(user_id: str):
    return db.session.get(User, int(user_id))


def get_owned_list_or_404(list_id: int) -> TodoList:
    todo_list = TodoList.query.filter_by(id=list_id, user_id=current_user.id).first()
    if not todo_list:
        abort(404)
    return todo_list


def get_owned_item_or_404(item_id: int) -> TodoItem:
    item = (
        TodoItem.query.join(TodoList)
        .filter(TodoItem.id == item_id, TodoList.user_id == current_user.id)
        .first()
    )
    if not item:
        abort(404)
    return item


# --- Auth Routes ---

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    error = None
    email = ""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            error = "Please enter both an email address and a password."
        elif not EMAIL_RE.match(email):
            error = "Please enter a valid email address."
        elif len(password) < 8:
            error = "Password must be at least 8 characters long."
        elif User.query.filter_by(email=email).first():
            error = "An account with that email already exists. Please log in instead."
        else:
            user = User(email=email)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            session.permanent = True
            login_user(user, remember=True)
            flash("Welcome! Your account has been created.", "success")
            return redirect(url_for("dashboard"))

    return render_template("auth.html", mode="signup", error=error, email=email)


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    error = None
    email = ""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            error = "Please enter both your email and password."
        else:
            user = User.query.filter_by(email=email).first()
            if not user or not user.check_password(password):
                error = "Invalid email or password."
            else:
                session.permanent = True
                login_user(user, remember=True)
                return redirect(url_for("dashboard"))

    return render_template("auth.html", mode="login", error=error, email=email)


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


# --- App Routes ---

@app.route("/")
@login_required
def dashboard():
    lists = (
        TodoList.query.filter_by(user_id=current_user.id)
        .order_by(TodoList.created_at.asc())
        .all()
    )

    active_list = None
    requested_list_id = request.args.get("list_id", type=int)
    if requested_list_id is not None:
        active_list = get_owned_list_or_404(requested_list_id)
    elif lists:
        active_list = lists[0]

    status_filter = request.args.get("status", "all")
    if status_filter not in {"all", "open", "done"}:
        status_filter = "all"

    items = []
    done_count = 0
    if active_list:
        query = TodoItem.query.filter_by(list_id=active_list.id)
        if status_filter == "open":
            query = query.filter_by(is_done=False)
        elif status_filter == "done":
            query = query.filter_by(is_done=True)
        # Open items first, completed items moved to the bottom
        items = query.order_by(TodoItem.is_done.asc(), TodoItem.created_at.asc()).all()
        done_count = sum(1 for i in active_list.items if i.is_done)

    return render_template(
        "dashboard.html",
        lists=lists,
        active_list=active_list,
        items=items,
        status_filter=status_filter,
        done_count=done_count,
    )


@app.route("/lists", methods=["POST"])
@login_required
def create_list():
    name = request.form.get("name", "").strip()
    if not name:
        flash("List name cannot be empty.", "error")
        return redirect(url_for("dashboard"))

    new_list = TodoList(user_id=current_user.id, name=name[:120])
    db.session.add(new_list)
    db.session.commit()
    return redirect(url_for("dashboard", list_id=new_list.id))


@app.route("/lists/<int:list_id>/rename", methods=["POST"])
@login_required
def rename_list(list_id: int):
    todo_list = get_owned_list_or_404(list_id)
    new_name = request.form.get("name", "").strip()
    if not new_name:
        flash("List name cannot be empty.", "error")
    else:
        todo_list.name = new_name[:120]
        db.session.commit()
    return redirect(url_for("dashboard", list_id=todo_list.id))


@app.route("/lists/<int:list_id>/delete", methods=["POST"])
@login_required
def delete_list(list_id: int):
    todo_list = get_owned_list_or_404(list_id)
    db.session.delete(todo_list)
    db.session.commit()
    flash(f'Deleted list "{todo_list.name}".', "info")
    return redirect(url_for("dashboard"))


@app.route("/lists/<int:list_id>/items", methods=["POST"])
@login_required
def create_item(list_id: int):
    todo_list = get_owned_list_or_404(list_id)
    status_filter = request.form.get("status", "all")
    text = request.form.get("text", "").strip()

    if not text:
        flash("Item text cannot be empty.", "error")
    else:
        item = TodoItem(list_id=todo_list.id, text=text[:500])
        db.session.add(item)
        db.session.commit()

    return redirect(url_for("dashboard", list_id=todo_list.id, status=status_filter))


@app.route("/items/<int:item_id>/toggle", methods=["POST"])
@login_required
def toggle_item(item_id: int):
    item = get_owned_item_or_404(item_id)
    status_filter = request.form.get("status", "all")
    item.is_done = not item.is_done
    db.session.commit()
    return redirect(url_for("dashboard", list_id=item.list_id, status=status_filter))


@app.route("/items/<int:item_id>/edit", methods=["POST"])
@login_required
def edit_item(item_id: int):
    item = get_owned_item_or_404(item_id)
    status_filter = request.form.get("status", "all")
    new_text = request.form.get("text", "").strip()

    if not new_text:
        flash("Item text cannot be empty.", "error")
    else:
        item.text = new_text[:500]
        db.session.commit()

    return redirect(url_for("dashboard", list_id=item.list_id, status=status_filter))


@app.route("/items/<int:item_id>/delete", methods=["POST"])
@login_required
def delete_item(item_id: int):
    item = get_owned_item_or_404(item_id)
    status_filter = request.form.get("status", "all")
    list_id = item.list_id
    db.session.delete(item)
    db.session.commit()
    return redirect(url_for("dashboard", list_id=list_id, status=status_filter))


@app.route("/lists/<int:list_id>/clear-completed", methods=["POST"])
@login_required
def clear_completed(list_id: int):
    todo_list = get_owned_list_or_404(list_id)
    status_filter = request.form.get("status", "all")
    TodoItem.query.filter_by(list_id=todo_list.id, is_done=True).delete()
    db.session.commit()
    return redirect(url_for("dashboard", list_id=todo_list.id, status=status_filter))


@app.route("/health")
def health():
    return {"status": "ok"}, 200


@app.errorhandler(404)
def not_found(_error):
    if not current_user.is_authenticated:
        return redirect(url_for("login"))
    flash("The requested list or item was not found.", "error")
    return redirect(url_for("dashboard"))


with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=int(os.environ.get("PORT", 5000)))


