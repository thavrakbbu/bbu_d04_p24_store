# Deploy the Django store to Vercel

This guide is tailored to this project and was checked against Vercel's Django
and Python runtime documentation on December 2, 2026.

## Important production requirements

This project currently uses SQLite and saves product images under `media/`.
Neither is persistent on Vercel Functions. Before the first production deploy:

1. Provision a managed PostgreSQL database and set `DATABASE_URL`.
2. Provision external object storage for uploaded product images. The example
   below uses an S3-compatible provider with `django-storages`.
3. Configure the Vercel environment variables before deploying.

Vercel Functions have a read-only filesystem, with only temporary `/tmp`
storage. Do not deploy the local `db.sqlite3` or rely on local `media/` writes.
Vercel automatically detects this Django project from `manage.py`, resolves
`config.wsgi.application`, and runs `collectstatic` because `STATIC_ROOT` is
already configured.

## 1. Pin the Python runtime: `.python-version`

Create `.python-version` in the project root (the folder containing
`manage.py`) with:

```text
3.14
```

The local virtual environment uses Python 3.14.10, and Vercel currently
supports Python 3.14.

## 2. Add production drivers: `requirements.txt`

Add these runtime dependencies:

```text
psycopg[binary]>=3.2,<4
django-storages[s3]>=1.14.6,<2
```

`psycopg` lets Django connect to PostgreSQL. The `s3` extra installs the
dependencies for S3-compatible media storage. Keep the project's dependency
versions pinned after resolving and testing them.

Install and verify locally:

```bash
./venv/bin/python -m pip install -r requirements.txt
./venv/bin/python manage.py check
./venv/bin/python manage.py test store.tests
```

## 3. Keep credentials and local files out of deployments: `.gitignore`

This project already ignores `.env`, `db.sqlite3`, `media/`, `venv/`, and
`staticfiles/`. Add these entries so Vercel CLI metadata and pulled environment
files are not committed:

```gitignore
.vercel/
.env.*
!.env.example
```

Keep the existing ignores. Do not commit `.env`, `.env.local`, database
connection strings, access keys, or the local SQLite database.

## 4. Document local variables: `.env.example`

Create `.env.example` with placeholders only. Copy it to `.env` for local
development and fill in local values; never put production secrets in this
file.

```dotenv
SECRET_KEY=replace-with-a-local-random-key
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost
CSRF_TRUSTED_ORIGINS=http://127.0.0.1,http://localhost
DATABASE_URL=

AWS_STORAGE_BUCKET_NAME=
AWS_S3_REGION_NAME=
AWS_S3_ENDPOINT_URL=
AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=
AWS_S3_CUSTOM_DOMAIN=
```

An empty local `DATABASE_URL` keeps the existing SQLite development database.
An empty local storage bucket name keeps Django's local filesystem media
storage.

## 5. Configure production settings: `config/settings.py`

### 5.1 Read production hosts and security settings

Import `ImproperlyConfigured`:

```python
from django.core.exceptions import ImproperlyConfigured
```

Replace the current `SECRET_KEY`, `DEBUG`, and `ALLOWED_HOSTS` assignments with:

```python
VERCEL_ENV = env("VERCEL_ENV", default="")

SECRET_KEY = env("SECRET_KEY")
DEBUG = env.bool("DEBUG", default=not bool(VERCEL_ENV))
ALLOWED_HOSTS = env.list(
    "ALLOWED_HOSTS",
    default=["127.0.0.1", "localhost"],
)
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])

for variable_name in (
    "VERCEL_URL",
    "VERCEL_BRANCH_URL",
    "VERCEL_PROJECT_PRODUCTION_URL",
):
    host = env(variable_name, default="")
    if host:
        if host not in ALLOWED_HOSTS:
            ALLOWED_HOSTS.append(host)
        origin = f"https://{host}"
        if origin not in CSRF_TRUSTED_ORIGINS:
            CSRF_TRUSTED_ORIGINS.append(origin)

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
```

Vercel's `VERCEL_URL` and related system variables contain hostnames without a
scheme. The code above adds the hostname to `ALLOWED_HOSTS` and adds its HTTPS
origin to `CSRF_TRUSTED_ORIGINS`. Add custom domains to both environment
variables in Vercel as well. Do not use `ALLOWED_HOSTS=["*"]`.

### 5.2 Switch to PostgreSQL on Vercel

Replace the current SQLite-only `DATABASES` block with:

```python
DATABASE_URL = env("DATABASE_URL", default="")

if DATABASE_URL:
    DATABASES = {"default": env.db("DATABASE_URL")}
elif VERCEL_ENV:
    raise ImproperlyConfigured(
        "Set DATABASE_URL to a persistent PostgreSQL database on Vercel."
    )
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }
```

Use the PostgreSQL connection URL supplied by your database provider. Prefer
its pooled/serverless connection URL when it offers one. Do not put the URL in
source control.

### 5.3 Send product uploads to persistent object storage

After the `INSTALLED_APPS` list, add:

```python
AWS_STORAGE_BUCKET_NAME = env("AWS_STORAGE_BUCKET_NAME", default="")

if AWS_STORAGE_BUCKET_NAME:
    INSTALLED_APPS.append("storages")
    STORAGES = {
        "default": {
            "BACKEND": "storages.backends.s3.S3Storage",
            "OPTIONS": {
                "bucket_name": AWS_STORAGE_BUCKET_NAME,
                "region_name": env("AWS_S3_REGION_NAME", default=None),
                "endpoint_url": env("AWS_S3_ENDPOINT_URL", default=None),
                "access_key": env("AWS_ACCESS_KEY_ID", default=None),
                "secret_key": env("AWS_SECRET_ACCESS_KEY", default=None),
                "custom_domain": env("AWS_S3_CUSTOM_DOMAIN", default=None),
                "querystring_auth": False,
                "file_overwrite": False,
            },
        },
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }
elif VERCEL_ENV:
    raise ImproperlyConfigured(
        "Set AWS_STORAGE_BUCKET_NAME to persistent object storage on Vercel."
    )
```

Configure a bucket/domain that serves product images publicly, since storefront
visitors must be able to load them. Do not put private documents in that public
bucket. For an S3-compatible provider, set its endpoint URL and region; for AWS
S3, the endpoint can be left empty. `AWS_S3_CUSTOM_DOMAIN` is the public
hostname without `https://`. The storage backend supplies each `ImageField`'s
URL; keep `MEDIA_ROOT` for local development.

This uses the S3-compatible API, not Vercel Blob's Python SDK. If you choose
Vercel Blob instead, add and test a Django storage adapter for that SDK rather
than pointing `django-storages` at it as though it were S3.

### 5.4 Leave static collection to Vercel

Keep the existing `STATIC_URL`, `STATIC_ROOT`, and `STATICFILES_DIRS`. Vercel
automatically runs `collectstatic` during the build and serves collected files
from its CDN. Do not add a custom build command just to run `collectstatic`.

## 6. Keep the existing entrypoints: `manage.py` and `config/wsgi.py`

No changes are required:

- `manage.py` sets `DJANGO_SETTINGS_MODULE=config.settings`.
- `config/wsgi.py` exposes the WSGI callable named `application`.
- `config/settings.py` already sets `WSGI_APPLICATION =
  "config.wsgi.application"`.

Vercel detects these files automatically. Do not add an `api/index.py` wrapper
or a `runserver`/`gunicorn` start command for this deployment.

## 7. Keep local-only media routing: `config/urls.py`

No change is required. The existing `static(...MEDIA_URL...)` route is guarded
by `if settings.DEBUG`; production image URLs come from the configured object
storage backend instead.

## 8. `vercel.json` is optional

Do not add `vercel.json` for ordinary routing or static files. Vercel detects
the Django WSGI application and handles static collection automatically.

Only add a function override if you have a measured need and your Vercel plan
supports the requested duration. For example, the Django WSGI function can be
given a 60-second limit with:

```json
{
  "$schema": "https://openapi.vercel.sh/vercel.json",
  "functions": {
    "config/wsgi.py": {
      "maxDuration": 60
    }
  }
}
```

Do not add a catch-all rewrite; it can interfere with Django/static routing.

## 9. Create the Vercel project and set environment variables

The project root must be the directory containing `manage.py` and
`requirements.txt`. Keep the Vercel Build Command and Output Directory on their
automatic/default settings.

This workspace is not currently a Git repository. To deploy directly from this
folder with the CLI:

```bash
npm install --global vercel@latest
vercel login
vercel link
```

Alternatively, create and push a Git repository, then import it in Vercel for
automatic deployments and Git-branch previews.

In the Vercel project dashboard, open **Settings → Environment Variables** and
set the following for the appropriate environments:

| Variable | Value |
| --- | --- |
| `SECRET_KEY` | A newly generated, private Django secret; use a different value from local development |
| `DEBUG` | `False` |
| `ALLOWED_HOSTS` | Comma-separated hostnames only, e.g. `your-project.vercel.app,shop.example.com` |
| `CSRF_TRUSTED_ORIGINS` | Comma-separated full HTTPS origins, e.g. `https://your-project.vercel.app,https://shop.example.com` |
| `DATABASE_URL` | PostgreSQL URL from the managed database provider |
| `AWS_STORAGE_BUCKET_NAME` | Bucket name for product images |
| `AWS_S3_REGION_NAME` | Bucket region |
| `AWS_S3_ENDPOINT_URL` | S3-compatible API endpoint; leave unset for AWS S3 |
| `AWS_ACCESS_KEY_ID` | Storage access key |
| `AWS_SECRET_ACCESS_KEY` | Storage secret key |
| `AWS_S3_CUSTOM_DOMAIN` | Public hostname for product image URLs, without a scheme |

Generate a Django secret locally with:

```bash
./venv/bin/python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())'
```

Enable **System Environment Variables** in Vercel so `VERCEL_URL` is available.
Set database and storage variables separately for Preview and Production;
preview deployments should use non-production database/storage resources so
tests or staff actions there cannot change live orders or inventory.

## 10. Run migrations and create the first staff account

After linking the project and configuring its Production environment variables,
run migrations once against the production database:

```bash
vercel env run -e production -- ./venv/bin/python manage.py migrate --noinput
```

Create the initial staff/superuser account interactively:

```bash
vercel env run -e production -- ./venv/bin/python manage.py createsuperuser
```

Do not run migrations as part of every Vercel build. Builds can run concurrently
for previews and production; apply schema changes deliberately before
promoting the code that depends on them.

`migrate` creates tables but does not copy data from `db.sqlite3`. If the
production store needs the local catalog, export only the reviewed categories
and products, import them after migrations, and copy image files to object
storage while preserving their `products/...` object keys. Do not blindly
import local test orders, customer details, or users.

## 11. Move existing product images

The existing files under `media/products/` are local and ignored by Git. Before
launch, upload the required files to the object-storage bucket while preserving
paths such as `products/2026/12/example.webp`. The database's
`Product.image` value stores that relative path; preserving it lets existing
records resolve through the new storage backend.

## 12. Test and deploy

Run local checks:

```bash
./venv/bin/python manage.py check
./venv/bin/python manage.py test store.tests
```

With production variables available through the linked Vercel project, check
deployment settings and apply migrations:

```bash
vercel env run -e production -- ./venv/bin/python manage.py check --deploy
vercel env run -e production -- ./venv/bin/python manage.py migrate --noinput
```

Review any `check --deploy` warnings before going live. Then deploy from the
project root:

```bash
vercel
```

The first deployment of a new Vercel project is a Production deployment.
Subsequent Production deployments use:

```bash
vercel --prod
```

After deployment, verify:

1. The homepage, product detail, cart, checkout, and static assets load.
2. Product images load from the configured object-storage domain.
3. Register, sign in/out, and checkout account creation work.
4. A staff account can open `/manage/`; a normal customer cannot.
5. A test order persists after a new request/function instance.
6. Admin product image uploads still load after redeployment.

## Project files at a glance

| File | Deployment change |
| --- | --- |
| `.python-version` | Create with `3.14` |
| `requirements.txt` | Add PostgreSQL and S3 storage dependencies |
| `.gitignore` | Ignore `.vercel/` and `.env.*`; keep `.env.example` trackable |
| `.env.example` | Create placeholders for local setup only |
| `config/settings.py` | Read Vercel hosts, PostgreSQL, secure cookies, and external media storage |
| `config/wsgi.py` | No change; Vercel autodetects the existing callable |
| `config/urls.py` | No change; media routing is already development-only |
| `manage.py` | No change |
| `vercel.json` | Not required unless setting a function override |
| `store/models.py` | No schema change for moving `ImageField` storage |

## Official references

- [Deploy a Django app on Vercel](https://vercel.com/docs/frameworks/full-stack/django)
- [Vercel Python runtime](https://vercel.com/docs/functions/runtimes/python)
- [Vercel Python versions](https://vercel.com/docs/functions/runtimes/python/python-version)
- [Vercel filesystem and runtime limits](https://vercel.com/docs/functions/runtimes#file-system-support)
- [Vercel system environment variables](https://vercel.com/docs/environment-variables/system-environment-variables)
- [Vercel CLI environment variables](https://vercel.com/docs/cli/env)
- [Vercel CLI deploy](https://vercel.com/docs/cli/deploy)
- [django-environ database URLs](https://django-environ.readthedocs.io/en/latest/quickstart.html)
- [django-storages S3 backend](https://django-storages.readthedocs.io/en/latest/backends/amazon-S3.html)
