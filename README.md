# Heritage Mercantile Store

A Django e-commerce project with product browsing, carts, checkout, order
management, and optional KHQR payments.

## Local setup

1. Create and activate a virtual environment:

   ```sh
   python -m venv .venv
   source .venv/bin/activate
   ```

2. Install dependencies and configure local settings:

   ```sh
   pip install -r requirements.txt
   cp .env.example .env
   ```

   Replace the placeholder `SECRET_KEY` in `.env` with a unique development
   key.

   For KHQR payments, install Node.js and the locked Node dependencies from
   the project root:

   ```sh
   npm ci
   ```

   Configure the `KHQR_*` settings in `.env` before enabling KHQR. SQLite is
   supported only for isolated testing, not real-money operations.

3. Initialize the database and start the development server:

   ```sh
   python manage.py migrate
   python manage.py runserver
   ```

## Project layout

- `config/` — Django project settings and entry points.
- `store/` — store application, models, views, and migrations.
- `templates/` and `static/` — HTML templates and static assets.
- `media/` — uploaded product images.
- `lesson/` — project guides, implementation notes, and deployment instructions.

See [`lesson/`](lesson/) for the project documentation.
