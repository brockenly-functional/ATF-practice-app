import os
from app import TodoItem, TodoList, User, app, db

DEMO_EMAIL = os.environ.get("DEMO_EMAIL", "judge@example.com")
DEMO_PASSWORD = os.environ.get("DEMO_PASSWORD", "JudgePass123!")


def seed():
    with app.app_context():
        db.create_all()
        user = User.query.filter_by(email=DEMO_EMAIL).first()
        if user:
            print(f"Test user {DEMO_EMAIL} already exists.")
            return

        user = User(email=DEMO_EMAIL)
        user.set_password(DEMO_PASSWORD)
        db.session.add(user)
        db.session.flush()

        work_list = TodoList(user_id=user.id, name="ATF Launch Checklist")
        personal_list = TodoList(user_id=user.id, name="Weekend Errands")
        db.session.add_all([work_list, personal_list])
        db.session.flush()

        db.session.add_all([
            TodoItem(list_id=work_list.id, text="Verify login and session persistence", is_done=True),
            TodoItem(list_id=work_list.id, text="Confirm per-user data isolation", is_done=True),
            TodoItem(list_id=work_list.id, text="Test mobile layout on phone screen", is_done=False),
            TodoItem(list_id=work_list.id, text="Submit live HTTPS URL and repo link", is_done=False),
            TodoItem(list_id=personal_list.id, text="Buy coffee beans", is_done=True),
            TodoItem(list_id=personal_list.id, text="Pick up dry cleaning", is_done=False),
        ])
        db.session.commit()
        print(f"Seeded test user: {DEMO_EMAIL} / {DEMO_PASSWORD}")


if __name__ == "__main__":
    seed()


