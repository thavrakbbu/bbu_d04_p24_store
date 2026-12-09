# Deploy the Django store to PythonAnywhere

This guide is for deploying this project as a test/demo site on PythonAnywhere.
Unlike Vercel Functions, PythonAnywhere provides a persistent home directory,
so the project's SQLite database and uploaded product images can be used for
testing. This is not a recommendation to use SQLite for a busy production
store: use a managed database and external media storage if you need higher
concurrency, larger storage, or stronger operational guarantees.

PythonAnywhere's current free-account documentation lists one web app, one web
worker, 512 MiB of disk, 100 CPU seconds, and a one-month web-app expiry. Check
your account's current limits before deploying.

## Project facts

- The project uses Django 6.1.3, `django-environ`, Pillow, and SQLite.
- `config/settings.py` already reads a `.env` file from the project root.
- `STATIC_ROOT` is already set to `BASE_DIR / "staticfiles"`.
- `MEDIA_ROOT` is already set to `BASE_DIR / "media"`.
- `config/wsgi.py` exposes `application`, but PythonAnywhere requires a
  separate WSGI file from its Web tab.
- PythonAnywhere's current system-image documentation lists Python through
  3.13, not 3.14. Django 6.1 supports Python 3.13, so use 3.13 for this host.

## 1. Prepare and upload the project

Do not upload your local virtual environment, `.env`, or `db.sqlite3`. This
guide starts with a fresh SQLite database on PythonAnywhere. Keep only sample
data in the deployed test site.

From the project directory on macOS, create a new archive. Make sure
`../Test_Ecom.zip` does not already exist: `zip` updates existing archives and
could otherwise retain previously included private files.

```bash
zip -r ../Test_Ecom.zip . \
  -x "venv/*" ".venv/*" "node_modules/*" "db.sqlite3" ".env" ".env.*" "media/*" \
     "staticfiles/*" "*/__pycache__/*" ".DS_Store"
```

Upload `Test_Ecom.zip` with the PythonAnywhere **Files** page to your home
directory, `/home/<username>/`. Open a **Bash console** and unpack it:

```bash
mkdir -p ~/Test_Ecom
unzip -o ~/Test_Ecom.zip -d ~/Test_Ecom
cd ~/Test_Ecom
```

Replace `<username>` in paths below with your case-sensitive PythonAnywhere
username. You can also deploy from a hosted Git repository, but the archive
workflow above does not require this local folder to be a Git repository.

## 2. Create the Python environment and install dependencies

In the Bash console, create a Python 3.13 virtualenv and install the project's
existing requirements:

```bash
mkvirtualenv -p /usr/local/bin/python3.13 test-ecom
cd ~/Test_Ecom
python -m pip install -r requirements.txt
python --version
```

Confirm the version is Python 3.13.x and installation completed. If the
`/usr/local/bin/python3.13` path is not available on your account, check
**Account → System Image** and PythonAnywhere's current supported Python
versions. The Web app and virtualenv must use the same Python version.

If you intend to test KHQR, install Node.js on PythonAnywhere and, from
`~/Test_Ecom`, run `npm ci --ignore-scripts`. The Node executable must also be
available to the web app, not just an interactive shell; set its absolute path
in `KHQR_NODE_EXECUTABLE`. See the KHQR section in
[STITCH_TEMPLATE_MIGRATION.md](./STITCH_TEMPLATE_MIGRATION.md). KHQR is
disabled by default and SQLite is only supported for explicitly enabled
testing, not live operations.

## 3. Configure the site's secret settings: `.env`

Create a new `.env` file inside `~/Test_Ecom` on PythonAnywhere using its Files
editor. Do not upload your local `.env`, and do not add real credentials to
the project archive.

Generate a fresh Django key in the activated virtualenv:

```bash
python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())'
```

Put the generated value and your PythonAnywhere hostname into the server-side
`.env` file:

```dotenv
SECRET_KEY="paste-the-generated-key-here"
DEBUG=False
ALLOWED_HOSTS=yourusername.pythonanywhere.com
```

`django-environ` already loads this file from `BASE_DIR` in
[config/settings.py](../config/settings.py), so no extra environment-variable
package or setting is needed. Keep this file private and out of any uploaded
archive or public static mapping.

For HTTPS-only session cookies, add this directly after `DEBUG` is set in
[config/settings.py](../config/settings.py):

```python
if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
```

PythonAnywhere provides HTTPS for the default `yourusername.pythonanywhere.com`
hostname. If you configure a custom domain, follow PythonAnywhere's custom
domain and certificate steps before enabling secure cookies.

## 4. Create the web app

1. Open PythonAnywhere's **Web** tab and choose **Add a new web app**.
2. Select your account's Python 3.13 version.
3. Choose **Manual configuration** (not the Django quick-start option).
4. After the app is created, set its virtualenv to `test-ecom` or the full path
   `/home/<username>/.virtualenvs/test-ecom`.
5. In **Code**, set both the source code and working directory to
   `/home/<username>/Test_Ecom`.

## 5. Configure PythonAnywhere's WSGI file

In the **Web** tab, open the WSGI configuration file linked under **Code**.
Replace its contents with the following, updating the home directory:

```python
import os
import sys

project_home = "/home/<username>/Test_Ecom"
if project_home not in sys.path:
    sys.path.insert(0, project_home)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

from django.core.wsgi import get_wsgi_application

application = get_wsgi_application()
```

This is the host-specific WSGI file, typically under `/var/www/`. Do not
replace [config/wsgi.py](../config/wsgi.py); PythonAnywhere's Web tab uses its
own WSGI configuration file to load this project.

## 6. Create the SQLite database and staff account

In the Bash console, activate the virtualenv and migrate:

```bash
workon test-ecom
cd ~/Test_Ecom
python manage.py check
python manage.py migrate
python manage.py createsuperuser
```

The SQLite database is created at `~/Test_Ecom/db.sqlite3`, under the
PythonAnywhere home directory. It persists between web requests and reloads,
but keep backups and avoid concurrent writes from multiple workers or
deployments. The default local database is not copied by the archive command.

Create only test users, products, and orders here. Do not copy real customer
or order data into a demo site.

## 7. Collect and map static files

The project already defines `STATIC_ROOT`. In the activated virtualenv:

```bash
cd ~/Test_Ecom
python manage.py collectstatic
```

In the **Web** tab, under **Static files**, add:

| URL | Directory |
| --- | --- |
| `/static/` | `/home/<username>/Test_Ecom/staticfiles` |

Save the mapping and reload the web app. Re-run `collectstatic` and reload
after changing CSS, JavaScript, or other static assets.

## 8. Make product images persistent and accessible

The project saves product uploads under `MEDIA_ROOT`, which resolves to
`/home/<username>/Test_Ecom/media`. Create that folder if needed:

```bash
mkdir -p ~/Test_Ecom/media
```

In the Web tab's **Static files** section, add a second mapping:

| URL | Directory |
| --- | --- |
| `/media/` | `/home/<username>/Test_Ecom/media` |

This project uses product images that are intended to be visible to storefront
visitors. Do not place private files in this mapped directory. The media folder
and SQLite file count toward the account's disk quota; back them up before
replacing or removing project files.

No change is required in [config/urls.py](../config/urls.py). Its development
media route is enabled only when `DEBUG=True`; PythonAnywhere serves the
production mapping directly.

## 9. Reload and verify

In the **Web** tab, click **Reload** after setting the virtualenv, WSGI file,
and static mappings. Visit `https://yourusername.pythonanywhere.com` and check:

1. Homepage, product detail, cart, and checkout pages load.
2. CSS, JavaScript, and product images load.
3. Registration, login, and logout work.
4. A regular user is denied access to `/manage/`; a staff user can manage
   products and orders.
5. Test orders and product changes remain after reloading the site.
6. A product image uploaded through management remains available on a later
   request.

If the site shows an error, inspect the **Error log** link in the Web tab first.
For Django import errors, verify that the Web tab points to the correct
virtualenv and that its WSGI file adds `/home/<username>/Test_Ecom` to
`sys.path`.

## Files and changes at a glance

| File/folder | PythonAnywhere action |
| --- | --- |
| `requirements.txt` | No dependency changes required; install it in the 3.13 virtualenv |
| `.env` | Create only on the server with a new secret, `DEBUG=False`, and the site hostname |
| `config/settings.py` | No database/storage rewrite needed for a small SQLite test; optionally enable secure cookies |
| `config/wsgi.py` | No change; configure PythonAnywhere's separate WSGI file |
| `config/urls.py` | No change; map `/media/` directly in the Web tab |
| `staticfiles/` | Generated on PythonAnywhere by `collectstatic`, then mapped to `/static/` |
| `media/` | Persistent home-directory uploads, mapped to `/media/` |
| `db.sqlite3` | Created on the server by `migrate`; back it up and use test data only |

## Official references

- [Deploying an existing Django project](https://help.pythonanywhere.com/pages/DeployExistingDjangoProject/)
- [PythonAnywhere supported Python versions](https://help.pythonanywhere.com/pages/PythonVersions/)
- [PythonAnywhere virtualenvs](https://help.pythonanywhere.com/pages/VirtualenvsExplained/)
- [Django static files on PythonAnywhere](https://help.pythonanywhere.com/pages/DjangoStaticFiles/)
- [Uploading and downloading files](https://help.pythonanywhere.com/pages/UploadingAndDownloadingFiles/)
- [PythonAnywhere free-account features](https://help.pythonanywhere.com/pages/FreeAccountsFeatures/)
- [Environment variables for web apps](https://help.pythonanywhere.com/pages/EnvironmentVariables/)
- [Custom domains](https://help.pythonanywhere.com/pages/CustomDomains/)
- [HTTPS certificates for custom domains](https://help.pythonanywhere.com/pages/HTTPSSetup/)
- [Django 6.1 release notes](https://docs.djangoproject.com/en/6.1/releases/6.1/)
