# Build an E-commerce Store with Django / បង្កើតហាងលក់ទំនិញជាមួយ Django

This lesson has two complete versions:

1. [English](#english)
2. [ភាសាខ្មែរ](#ភាសាខ្មែរ)

---

# English

## Part 1 — What you will build

You will run and study **Heritage Mercantile**, a Django store with:

- Categories, products, images, search, filters, and stock.
- A session-based shopping cart and checkout.
- Customer registration, login, order history, and printable receipts.
- Staff product/order management and Django admin.
- Cash on delivery and an **optional** Bakong KHQR integration.

The finished source files in this repository are the reference implementation.
First get the complete project running, then follow the rebuild exercise to
create a second project and copy and study each component in order. This avoids
omitting long templates or payment security logic. The lesson does not claim
that a few sample snippets alone reproduce the entire application.

**Prerequisites:** basic Python, HTML, and command-line knowledge; Git; Python
3.12 or newer (the checked Django dependency requires it); Node.js and npm for
KHQR; and a code editor such as VS Code. This project was tested here with
Python 3.14.10 and Node 26.13.1. Install compatible Python packages from
`requirements.txt`; the actual installed versions and platform availability
determine which Python version works.

> **Development only:** SQLite, Django's development server, `DEBUG=True`, and
> the sample environment configuration are not a production deployment.
> Card/digital payment is a checkout choice, not a connected card processor.
> Do not assume it charges a card.

## Part 2 — Get the reference project

Open **PowerShell** on Windows, or **Terminal** on macOS/Linux. Choose a parent
directory where you want the project, then run:

```sh
git clone https://github.com/thavrakbbu/bbu_d04_p24_store.git
cd bbu_d04_p24_store
```

If you already have this repository, open its root directory instead. The root
contains `manage.py`, `requirements.txt`, `package.json`, and `config/`. Run
the following commands from that directory, not from `store/`.

The clone does not include your private `.env`, database, uploaded images,
virtual environment, or installed dependencies. Create your own; do not copy
someone else's credentials or database.

## Part 3A — Windows development (PowerShell)

1. Verify Python. If several versions are installed, select Python 3.12 or newer
   with the Python launcher:

   ```powershell
   py --list
   py -3.14 --version
   ```

   Use an installed compatible version instead of `3.14` if needed.
2. Create and activate an isolated environment:

   ```powershell
   py -3.14 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python --version
   ```

   If PowerShell blocks activation, use this **only in the current terminal**,
   then run the activation command again:

   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .\.venv\Scripts\Activate.ps1
   ```

   Alternatively, without activation, replace `python` in later commands with
   `.\.venv\Scripts\python.exe`.
3. Install Python dependencies and create the local configuration:

   ```powershell
   python -m pip install -r requirements.txt
   Copy-Item .env.example .env
   New-Item -ItemType Directory -Force static, media
   ```

   Do not overwrite an existing `.env` you want to keep. Open `.env` and
   replace the `SECRET_KEY` placeholder with the output of:

   ```powershell
   python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
   ```

   Keep that key private. For this local lesson leave `DEBUG=True`,
   `ALLOWED_HOSTS=127.0.0.1,localhost`, and `KHQR_ENABLED=False`.
4. If you want to run the KHQR tests or use KHQR, install Node.js and npm, open
   a new terminal if needed, reactivate the virtual environment, then run:

   ```powershell
   node --version
   npm --version
   npm ci
   ```

   `npm ci` installs the versions recorded in `package-lock.json`. It is not
   needed for a cash-on-delivery-only demo, but is needed for the full test
   suite because KHQR tests call Node. Check any npm audit warnings before
   deploying.
5. Continue at [Part 4](#part-4--create-the-database-and-start).

## Part 3B — macOS/Linux development (shell)

1. Check that Python is at least 3.12:

   ```sh
   python3 --version
   ```

   Install a compatible Python version and its virtual-environment support
   using your operating system's instructions if `venv` is unavailable.
2. Create and activate the environment:

   ```sh
   python3 -m venv .venv
   source .venv/bin/activate
   python --version
   ```

   Without activation, replace `python` below with `.venv/bin/python`.
3. Install Python dependencies and create the local configuration:

   ```sh
   python -m pip install -r requirements.txt
   cp .env.example .env
   mkdir -p static media
   ```

   Do not overwrite an existing `.env` you want to keep. Open `.env` and
   replace the `SECRET_KEY` placeholder with the output of:

   ```sh
   python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
   ```

   Keep the key private. For this local lesson leave `DEBUG=True`,
   `ALLOWED_HOSTS=127.0.0.1,localhost`, and `KHQR_ENABLED=False`.
4. For KHQR or the full test suite, install Node.js and npm, then:

   ```sh
   node --version
   npm --version
   npm ci
   ```

   The lockfile fixes the Node dependency versions. Review npm audit warnings
   before deployment. `npm ci` is optional only for a COD-only demo.

## Part 4 — Create the database and start

With the virtual environment active and `.env` configured:

```sh
python manage.py check
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Enter a username and password when prompted. The password does not appear as
you type. `migrate` applies the existing migration files to a new local
`db.sqlite3`; it does not import products from the author's database.

Open <http://127.0.0.1:8000/>. Open
<http://127.0.0.1:8000/admin/> and sign in as the superuser. Stop the server
with Ctrl+C; start it again with `python manage.py runserver`. When you open a
new terminal, return to the project root and reactivate `.venv`.

## Part 5 — Add data and test the store

1. In `/admin/`, add a **Category**, for example name `Electronics`, slug
   `electronics`.
2. Add a **Product**: name `Keyboard`, slug `keyboard`, category
   `Electronics`, price `10.00`, stock `5`, and ensure **Is active** is checked.
   An image is optional. Save.
3. At `/`, search for the product, open it, add one to the cart, and inspect
   `/cart/`. Checkout with a name, email, phone, address, and **Cash on
   Delivery**. Submit the order.
4. The confirmation page should show the order. The stock should now be `4`
   in admin. Open the receipt from the order page. A guest order is accessible
   through the browser session that placed it; keep that session.
5. Register at `/accounts/register/`, place another order, and check
   `/accounts/orders/`. Authenticated users see their own orders.
6. Sign in as the superuser and visit `/manage/`. Review products and orders.
   On an eligible pending order, cancelling through the management interface
   returns its quantity to stock. Staff accounts need the relevant Django model
   permissions; a superuser has them.

If the page looks unstyled, check internet access: the base template uses
Tailwind's CDN and Google Fonts. Uploaded images are served by Django in debug
mode; the empty `media/` directory alone contains no sample product images.

## Part 6 — How the application is assembled

Follow the files below in order. The links point to the exact, complete source;
read them rather than substituting the abbreviated examples for the full code.

### 6.1 Configuration and routing

1. [config/settings.py](config/settings.py) loads `.env` using
   `django-environ`, enables `store`, points Django at `templates/`, configures
   SQLite, static/media paths, sessions, and KHQR settings. The cart context
   processor makes the cart available in templates.
2. [config/urls.py](config/urls.py) maps `/admin/` to Django admin and includes
   the store URLs. In debug mode it also serves uploaded media.
3. [store/urls.py](store/urls.py) names the routes. For example, `/` calls
   `product_list`, `/cart/` calls `cart_detail`, `/checkout/` calls `checkout`,
   and `/manage/` calls `admin_dashboard`. Templates use named routes rather
   than hard-coded order IDs.

### 6.2 Models and database

Read [store/models.py](store/models.py):

| Model | Purpose |
| --- | --- |
| `Category` | Named catalog group with a unique slug. |
| `Product` | Category, name, slug, description, decimal price, stock, optional image, visibility. |
| `CustomerContact` | One contact record associated with a user. |
| `Order` | Customer details, payment method, status, and optional user. |
| `OrderItem` | Product, quantity, and the price saved at checkout. |
| `KHQRPayment` | Payment currency, amount, QR payload, verification status, and transaction reference. |

`Order.total_cost` adds the item subtotals using `Decimal`, not floating-point
arithmetic. The order item price is a snapshot: changing a product's later
price does not change the stored order item price. The
[migrations](store/migrations/) record the schema history. On the first build
use `migrate`; after **your own** model changes, use
`python manage.py makemigrations` followed by `python manage.py migrate`.
Commit the resulting migration along with your model change.

### 6.3 Cart, forms, and views

1. [store/cart.py](store/cart.py) stores product IDs, quantities, and price
   strings in the Django session. `Cart.add` limits quantity to available
   stock; the cart context processor is in
   [store/context_processors.py](store/context_processors.py).
2. [store/forms.py](store/forms.py) defines registration, catalog filtering,
   checkout, staff product forms, and order-status validation. Django validates
   submitted data before saving it.
3. [store/views.py](store/views.py) connects requests to models, forms, and
   templates. In particular:
   - Catalog views query active products and apply search/filter/sort options.
   - Cart-changing routes require POST.
   - Checkout validates forms, creates the order and item price snapshots,
     checks stock and reduces it inside a database transaction, and optionally
     creates a customer account or KHQR payment.
   - Order/receipt access checks the owner or the guest's session.
   - Staff views require staff status and the appropriate permissions. Status
     validation prevents fulfillment of an unverified KHQR order.

`select_for_update()` is used for stock and order locking on databases that
support row locks. SQLite is useful for local exercises but does not provide
the same row-locking guarantees; do not use this setup as a concurrency or
real-payment production design.

### 6.4 Templates and administration

1. [templates/base.html](templates/base.html) supplies shared layout,
   navigation, and styling. Django templates extend it and use `{% url %}` and
   `{% csrf_token %}`; include the CSRF token in state-changing forms.
2. [templates/store/](templates/store/) contains the catalog, product, cart,
   checkout, confirmation, payment, receipt, and management pages.
   [templates/registration/](templates/registration/) contains account pages.
   Copy the entire `templates/` tree when rebuilding, including
   `templates/from_stich/`.
3. [store/admin.py](store/admin.py) registers categories, products, and orders
   in Django admin. The separate `/manage/` interface uses the staff views and
   management templates.

### 6.5 Optional KHQR

Read [store/khqr.py](store/khqr.py) and
[store/generate_khqr.js](store/generate_khqr.js). Python validates settings,
calculates the amount, and calls the Node SDK to generate a QR; the payment
page displays an image generated from its payload. The status check queries
Bakong and compares the recipient, currency, and amount. A mismatch or other
review condition is not treated as a successful payment. The SDK's MD5 is an
identifier for a status lookup, not proof by itself that money was received.

To experiment with KHQR you need **your own authorized** Bakong account/API
credentials and a suitable test environment. Set the values in `.env`, restart
the server after changes, and never publish the token:

```dotenv
KHQR_ENABLED=True
KHQR_ALLOW_SQLITE_FOR_TESTING=True
KHQR_ACCOUNT_ID=your-test-account
KHQR_ACCOUNT_NAME=your-test-merchant-name
KHQR_ACCOUNT_CITY=your-test-city
KHQR_API_TOKEN=your-test-token
KHQR_API_BASE_URL=https://sit-api-bakong.nbc.org.kh
KHQR_USD_TO_KHR_RATE=4000
KHQR_NODE_EXECUTABLE=node
```

These are placeholders, not working credentials. Use the approved API URL
appropriate to your credentials; the example SIT host must be accessible and
valid for your account. The exchange rate is an example, not a live rate.
`KHQR_ALLOW_SQLITE_FOR_TESTING=True` is **only** for isolated test transactions
and never for real money. For USD the exchange rate is not needed; KHR uses the
configured positive rate. A QR expires after 15 minutes; the check can still
verify an existing payment after expiry. API availability and actual payment
verification require external credentials and service access; the automated
tests mock the Bakong API and do not prove a live transaction.

If you do not have test credentials, keep `KHQR_ENABLED=False` and finish the
lesson with COD. The project requires an appropriate production database and a
separate production security/deployment review before accepting real payments.

## Part 7 — Rebuild your own copy from a blank folder

The complete repository is your source of truth. This exercise creates the
same project by scaffolding Django and transferring the implementation in
small, understandable stages. Keep the reference clone and your new folder
separate; do not use the same SQLite database or `.env`.

1. Create a new empty folder, e.g. `my-store`, **outside** the reference clone.
   Open a terminal in it. Create and activate `.venv` using Part 3A or 3B.
2. From the reference clone, copy `requirements.txt`, `package.json`,
   `package-lock.json`, `.env.example`, and `.gitignore` into `my-store/`.
   Install Python dependencies:

   ```sh
   python -m pip install -r requirements.txt
   django-admin startproject config .
   python manage.py startapp store
   ```

   The generated settings do not yet need `.env`; do not overwrite the
   generated files until both scaffold commands finish. Create `static/` and
   `media/` as shown for your operating system. For KHQR/tests run `npm ci`.
3. Using your editor's file explorer, **replace** the generated `config/`
   files with all files from the reference `config/`. Copy the complete
   `templates/` directory from the reference. This includes the layouts and
   page markup, not just Python code.
4. In `store/`, replace the generated files with the reference versions and
   copy the remaining source: `__init__.py`, `apps.py`, `models.py`,
   `admin.py`, `forms.py`, `cart.py`, `context_processors.py`, `views.py`,
   `urls.py`, `khqr.py`, `generate_khqr.js`, and `tests.py`. Copy the complete
   `store/migrations/` directory, including `__init__.py` and migrations
   `0001` through `0004`. Do not copy `__pycache__`.
5. Copy `.env.example` to `.env`, generate a new secret, and configure local
   settings as in Part 3. Run the Part 4 commands; add your own data using
   Part 5. There should be no need to run `makemigrations` before the first
   `migrate` because you copied the existing migrations.
6. Open each source file from Part 6 in your new project, trace a request from
   URL → view → model/form → template, and make one small change at a time.
   For example, change a page heading in `templates/base.html`, reload, then
   add a product through admin and trace it through the catalog and checkout.
   Compare your implementation to the reference if behavior differs.

## Part 8 — Tests and troubleshooting

With Python dependencies, Node dependencies, and `.env` installed:

```sh
python manage.py check
python manage.py test store
```

The test runner creates a separate test database. To focus on payment:

```sh
python manage.py test store.tests.KHQRPaymentTests
```

| Symptom | Check |
| --- | --- |
| `No module named django` | Activate the correct `.venv`; run `python -m pip install -r requirements.txt` in it. |
| Missing `SECRET_KEY` | Create `.env` at the project root and set your own key. |
| `Cannot find module 'bakong-khqr'` or Node exits with an error | Run `npm ci` at the project root; check `node --version` and the server logs. A nonzero Node exit alone does not identify the cause. |
| KHQR absent at checkout | It is intentionally hidden while `KHQR_ENABLED=False`; configure it only for authorized testing. |
| KHQR configuration/API error | Check the account, approved API host, token, rate for KHR, test database flag, and service access; never paste tokens into public logs. |
| No products | Create a category and active, in-stock product in admin; a fresh database is empty. |
| Missing table | Run `python manage.py migrate` in the project containing your `.env`. |
| Port in use | Stop your other development server or use `python manage.py runserver 8001` and open port 8001. |
| Broken images/styles | Check the image was uploaded, `media/` exists, debug mode is local, and CDN access works. |

**Completion checklist:** the catalog displays your product; a COD checkout
reduces stock; the receipt and staff management work; tests pass; and you can
explain the URL/view/model/template flow. KHQR is an additional exercise only
when authorized test credentials are available.

---

# ភាសាខ្មែរ

## ផ្នែកទី ១ — អ្វីដែលយើងនឹងបង្កើត

មេរៀននេះបង្ហាញពីការដំណើរការ និងសិក្សាគម្រោង **Heritage Mercantile**៖

- ប្រភេទទំនិញ ផលិតផល រូបភាព ការស្វែងរក តម្រង និងស្តុក។
- កន្ត្រកទំនិញតាម session និងការបញ្ជាទិញ។
- ចុះឈ្មោះ ចូលប្រើ ប្រវត្តិបញ្ជាទិញ និងវិក្កយបត្រសម្រាប់បោះពុម្ព។
- ការគ្រប់គ្រងទំនិញ និងការបញ្ជាទិញដោយបុគ្គលិក និង Django admin។
- បង់ប្រាក់ពេលទទួលទំនិញ (COD) និង Bakong KHQR **ជាជម្រើស**។

ឯកសារពេញលេញក្នុង repository នេះជាគំរូយោង។ ដំបូងត្រូវធ្វើឱ្យគម្រោង
ដំណើរការ បន្ទាប់មកអនុវត្តផ្នែកបង្កើតឡើងវិញដោយចម្លង និងសិក្សាផ្នែកនីមួយៗ
តាមលំដាប់។ វាជួយមិនឱ្យបាត់ template វែងៗ ឬកូដសុវត្ថិភាពសម្រាប់ការទូទាត់។
ឧទាហរណ៍ខ្លីៗមិនអាចជំនួស source code ទាំងមូលបានទេ។

**ចំណេះដឹង និងកម្មវិធីចាំបាច់៖** Python មូលដ្ឋាន, HTML, command line, Git,
Python 3.12 ឬថ្មីជាងនេះ (Django ដែលគម្រោងប្រើទាមទារ), Node.js និង npm
សម្រាប់ KHQR និងកម្មវិធីកែសម្រួលកូដដូចជា VS Code។ គម្រោងនេះត្រូវបាន
សាកល្បងនៅទីនេះជាមួយ Python 3.14.10 និង Node 26.13.1។ ភាពឆបគ្នាក៏អាស្រ័យ
លើ package និងប្រព័ន្ធប្រតិបត្តិការរបស់អ្នកផងដែរ។

> **សម្រាប់រៀនក្នុងម៉ាស៊ីនប៉ុណ្ណោះ៖** SQLite, development server,
> `DEBUG=True` និងការកំណត់គំរូ មិនមែនជាការត្រៀមដាក់ production ទេ។
> ជម្រើស Card/Digital Payment មិនបានភ្ជាប់ទៅសេវាកាត់ប្រាក់កាតទេ។

## ផ្នែកទី ២ — ទាញយកគម្រោងគំរូ

បើក **PowerShell** លើ Windows ឬ **Terminal** លើ macOS/Linux។ ចូលទៅ
ថតដែលអ្នកចង់រក្សាទុកគម្រោង រួចប្រើ៖

```sh
git clone https://github.com/thavrakbbu/bbu_d04_p24_store.git
cd bbu_d04_p24_store
```

បើមាន repository រួចហើយ សូមបើកថត root របស់វា។ ថតនេះមាន `manage.py`,
`requirements.txt`, `package.json` និង `config/`។ រាល់ពាក្យបញ្ជាខាងក្រោម
ត្រូវរត់ពី root មិនមែនពីក្នុង `store/` ទេ។

Clone មិនរួមបញ្ចូល `.env`, database, រូបភាព upload, virtual environment
ឬ dependencies របស់អ្នកដទៃទេ។ បង្កើតដោយខ្លួនឯង និងកុំចម្លង
credentials ឬ database របស់អ្នកផ្សេង។

## ផ្នែកទី ៣A — កំណត់សម្រាប់ Windows (PowerShell)

1. ពិនិត្យ Python ហើយជ្រើសកំណែ 3.12 ឬថ្មីជាងនេះ៖

   ```powershell
   py --list
   py -3.14 --version
   ```

   បើគ្មាន 3.14 សូមជំនួសដោយកំណែដែលបានដំឡើង និងឆបគ្នា។
2. បង្កើត និងបើក virtual environment៖

   ```powershell
   py -3.14 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python --version
   ```

   បើ PowerShell មិនអនុញ្ញាត activation សូមប្រើការកំណត់នេះ
   **សម្រាប់ terminal បច្ចុប្បន្នតែប៉ុណ្ណោះ** ហើយ activate ម្តងទៀត៖

   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .\.venv\Scripts\Activate.ps1
   ```

   ឬមិនចាំបាច់ activate ដោយជំនួស `python` ក្នុងពាក្យបញ្ជាបន្ទាប់
   ជា `.\.venv\Scripts\python.exe`។
3. ដំឡើង Python dependencies និងបង្កើតការកំណត់ក្នុងម៉ាស៊ីន៖

   ```powershell
   python -m pip install -r requirements.txt
   Copy-Item .env.example .env
   New-Item -ItemType Directory -Force static, media
   ```

   កុំសរសេរជាន់ `.env` ចាស់ដែលអ្នកត្រូវការ។ បើក `.env` ហើយជំនួស
   `SECRET_KEY` គំរូដោយលទ្ធផលពី៖

   ```powershell
   python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
   ```

   រក្សា key ជាការសម្ងាត់។ សម្រាប់មេរៀននេះទុក `DEBUG=True`,
   `ALLOWED_HOSTS=127.0.0.1,localhost` និង `KHQR_ENABLED=False`។
4. បើចង់ប្រើ KHQR ឬរត់ test ទាំងអស់ ដំឡើង Node.js និង npm។ បើចាំបាច់
   បើក terminal ថ្មី activate environment ម្តងទៀត រួចរត់៖

   ```powershell
   node --version
   npm --version
   npm ci
   ```

   `npm ci` ដំឡើងកំណែដែលបានកត់ក្នុង `package-lock.json`។ ការសាកល្បង
   COD តែប៉ុណ្ណោះមិនទាមទារ Node ប៉ុន្តែ test KHQR ទាមទារ។ ពិនិត្យ
   npm audit warnings មុន deployment។
5. បន្តទៅ [ផ្នែកទី ៤](#ផ្នែកទី-៤--បង្កើត-database-និងដំណើរការ)។

## ផ្នែកទី ៣B — កំណត់សម្រាប់ macOS/Linux (shell)

1. ពិនិត្យថា Python មានកំណែយ៉ាងតិច 3.12៖

   ```sh
   python3 --version
   ```

   បើមិនមាន `venv` សូមដំឡើង Python និង virtual-environment support
   ដែលឆបគ្នាតាមប្រព័ន្ធប្រតិបត្តិការរបស់អ្នក។
2. បង្កើត និងបើក environment៖

   ```sh
   python3 -m venv .venv
   source .venv/bin/activate
   python --version
   ```

   បើមិន activate សូមជំនួស `python` ខាងក្រោមដោយ `.venv/bin/python`។
3. ដំឡើង dependencies និងបង្កើតការកំណត់៖

   ```sh
   python -m pip install -r requirements.txt
   cp .env.example .env
   mkdir -p static media
   ```

   កុំសរសេរជាន់ `.env` ចាស់ដែលអ្នកត្រូវការ។ បើក `.env` ហើយជំនួស
   `SECRET_KEY` គំរូដោយលទ្ធផលពី៖

   ```sh
   python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
   ```

   រក្សា key ជាការសម្ងាត់។ សម្រាប់ local ទុក `DEBUG=True`,
   `ALLOWED_HOSTS=127.0.0.1,localhost` និង `KHQR_ENABLED=False`។
4. សម្រាប់ KHQR ឬ test ទាំងអស់ ដំឡើង Node.js និង npm រួចរត់៖

   ```sh
   node --version
   npm --version
   npm ci
   ```

   Lockfile កំណត់កំណែ Node dependencies។ ពិនិត្យ npm audit warnings
   មុន deployment។ បើសាកល្បង COD ប៉ុណ្ណោះ អាចរំលង `npm ci`។

## ផ្នែកទី ៤ — បង្កើត database និងដំណើរការ

នៅពេល environment សកម្ម និង `.env` បានកំណត់ សូមរត់៖

```sh
python manage.py check
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

បញ្ចូល username និង password ពេលកម្មវិធីស្នើ។ ពេលវាយ password នឹងមិន
បង្ហាញអក្សរទេ។ `migrate` អនុវត្ត migration ដែលមានស្រាប់ទៅលើ
`db.sqlite3` ថ្មី ហើយមិននាំចូលទំនិញពី database របស់អ្នកបង្កើតទេ។

បើក <http://127.0.0.1:8000/>។ បើក
<http://127.0.0.1:8000/admin/> ហើយចូលដោយ superuser។ ចុច Ctrl+C
ដើម្បីបញ្ឈប់ server និងប្រើ `python manage.py runserver` ដើម្បីបើកវិញ។
ពេលបើក terminal ថ្មី ត្រូវចូល project root និង activate `.venv` ម្តងទៀត។

## ផ្នែកទី ៥ — បន្ថែមទិន្នន័យ និងសាកល្បងហាង

1. ក្នុង `/admin/` បន្ថែម **Category** ឧទាហរណ៍ name `Electronics`,
   slug `electronics`។
2. បន្ថែម **Product**៖ name `Keyboard`, slug `keyboard`, category
   `Electronics`, price `10.00`, stock `5` និងធីក **Is active**។
   អាចបន្ថែមរូបភាព ឬទុកទទេ។ ចុច Save។
3. នៅ `/` ស្វែងរកទំនិញ បើកទំព័រវា បន្ថែមមួយទៅកន្ត្រក និងពិនិត្យ
   `/cart/`។ នៅ checkout បញ្ចូលឈ្មោះ អ៊ីមែល លេខទូរស័ព្ទ អាសយដ្ឋាន
   និងជ្រើស **Cash on Delivery** រួចបញ្ជាទិញ។
4. ទំព័របញ្ជាក់គួរបង្ហាញ order ហើយ stock ក្នុង admin គួរថយទៅ `4`។
   បើក receipt ពីទំព័រ order។ Order របស់ភ្ញៀវអាចបើកតាម browser
   session ដែលបានបញ្ជាទិញ ដូច្នេះត្រូវរក្សា session នោះ។
5. ចុះឈ្មោះនៅ `/accounts/register/` បញ្ជាទិញម្ដងទៀត ហើយមើល
   `/accounts/orders/`។ អ្នកប្រើដែលបានចូលមើលតែ order របស់ខ្លួន។
6. ចូលជា superuser ហើយបើក `/manage/` ដើម្បីមើលទំនិញ និង order។
   ការលុបចោល order ដែលអនុញ្ញាតតាម management នឹងបន្ថែមចំនួន
   ទំនិញត្រឡប់ទៅស្តុក។ បុគ្គលិកត្រូវមាន Django permissions ពាក់ព័ន្ធ។

បើ style មិនបង្ហាញ សូមពិនិត្យ internet ព្រោះ base template ប្រើ Tailwind
CDN និង Google Fonts។ រូបភាព upload ត្រូវបានបម្រើដោយ Django ក្នុង
debug mode ហើយ `media/` ថ្មីមិនមានរូបភាពទំនិញគំរូទេ។

## ផ្នែកទី ៦ — របៀបផ្គុំកម្មវិធី

សូមអានឯកសារតាមលំដាប់ខាងក្រោម។ តំណភ្ជាប់នាំទៅ source ពេញលេញ។

### ៦.១ ការកំណត់ និង URL

1. [config/settings.py](config/settings.py) អាន `.env` តាម
   `django-environ`, បើក `store`, កំណត់ `templates/`, SQLite, static,
   media, session និង KHQR។ Cart context processor ផ្តល់ cart ទៅ template។
2. [config/urls.py](config/urls.py) ភ្ជាប់ `/admin/` និង store URLs។
   ក្នុង debug mode វាបម្រើ uploaded media ផងដែរ។
3. [store/urls.py](store/urls.py) កំណត់ឈ្មោះ route៖ `/` ទៅ
   `product_list`, `/cart/` ទៅ `cart_detail`, `/checkout/` ទៅ
   `checkout`, និង `/manage/` ទៅ `admin_dashboard`។

### ៦.២ Models និង database

អាន [store/models.py](store/models.py)៖

| Model | តួនាទី |
| --- | --- |
| `Category` | ក្រុមទំនិញ មានឈ្មោះ និង slug មិនស្ទួន។ |
| `Product` | ប្រភេទ ឈ្មោះ slug ព័ត៌មាន តម្លៃ ស្តុក រូបភាព និងស្ថានភាពបង្ហាញ។ |
| `CustomerContact` | ព័ត៌មានទំនាក់ទំនងមួយសម្រាប់ user ម្នាក់។ |
| `Order` | ព័ត៌មានអតិថិជន វិធីបង់ប្រាក់ ស្ថានភាព និង user បើមាន។ |
| `OrderItem` | ទំនិញ ចំនួន និងតម្លៃដែលរក្សាទុកពេលបញ្ជាទិញ។ |
| `KHQRPayment` | រូបិយប័ណ្ណ ចំនួន QR ស្ថានភាព និងលេខយោងប្រតិបត្តិការ។ |

`Order.total_cost` បូក subtotal ដោយប្រើ `Decimal` ជំនួស floating point។
តម្លៃក្នុង order item ជា snapshot៖ ការកែតម្លៃផលិតផលពេលក្រោយ
មិនប្តូរតម្លៃ item ចាស់ទេ។ [migrations](store/migrations/) រក្សាប្រវត្តិ
schema។ ដំបូងប្រើ `migrate`។ បន្ទាប់ពី **អ្នក** កែ model សូមប្រើ
`python manage.py makemigrations` រួច `python manage.py migrate` និង
commit migration ជាមួយការកែ model។

### ៦.៣ Cart, form និង view

1. [store/cart.py](store/cart.py) រក្សា product ID, ចំនួន និងតម្លៃជា
   string ក្នុង Django session។ `Cart.add` កំណត់ចំនួនមិនឱ្យលើសស្តុក។
   Context processor ស្ថិតនៅ
   [store/context_processors.py](store/context_processors.py)។
2. [store/forms.py](store/forms.py) មាន form សម្រាប់ចុះឈ្មោះ តម្រង
   checkout គ្រប់គ្រងទំនិញ និងពិនិត្យស្ថានភាព order។
3. [store/views.py](store/views.py) ភ្ជាប់ request ទៅ model, form និង
   template៖
   - Catalog ទាញយកទំនិញសកម្ម ហើយអនុវត្តការស្វែងរក តម្រង និង sort។
   - Route ដែលកែ cart ត្រូវប្រើ POST។
   - Checkout ពិនិត្យ form បង្កើត order និង price snapshot ពិនិត្យ និង
     បន្ថយស្តុកក្នុង transaction ហើយអាចបង្កើត account ឬ KHQR។
   - ការមើល order/receipt ត្រូវពិនិត្យម្ចាស់ ឬ session របស់ភ្ញៀវ។
   - Staff view ទាមទារសិទ្ធិ។ Order KHQR មិនអាចបញ្ជូនទំនិញដោយគ្មាន
     ការបញ្ជាក់ការទូទាត់បានទេ។

`select_for_update()` ប្រើសម្រាប់ lock ស្តុក និង order នៅលើ database
ដែលគាំទ្រ row locking។ SQLite សមស្របសម្រាប់រៀន ប៉ុន្តែមិនផ្តល់
row-locking guarantee ដូចគ្នា និងមិនគួរប្រើសម្រាប់ real-payment production។

### ៦.៤ Templates និង administration

1. [templates/base.html](templates/base.html) ផ្តល់ layout, navigation និង
   style រួម។ Django templates ប្រើ `{% url %}` និង `{% csrf_token %}`។
   Form ដែលផ្លាស់ប្តូរទិន្នន័យត្រូវមាន CSRF token។
2. [templates/store/](templates/store/) មានទំព័រ catalog, product, cart,
   checkout, confirmation, payment, receipt និង management។
   [templates/registration/](templates/registration/) មានទំព័រ account។
   ពេលបង្កើតឡើងវិញ ត្រូវចម្លង `templates/` ទាំងមូល រួមទាំង
   `templates/from_stich/`។
3. [store/admin.py](store/admin.py) ចុះបញ្ជី category, product និង order
   ក្នុង Django admin។ `/manage/` ជា interface ដាច់ដោយឡែកសម្រាប់ staff។

### ៦.៥ KHQR ជាជម្រើស

អាន [store/khqr.py](store/khqr.py) និង
[store/generate_khqr.js](store/generate_khqr.js)។ Python ពិនិត្យការ
កំណត់ គណនាចំនួន ហើយហៅ Node SDK ដើម្បីបង្កើត QR។ ទំព័រទូទាត់បង្ហាញ
រូបភាពពី payload។ ការពិនិត្យស្ថានភាពហៅ Bakong ហើយប្រៀបធៀបអ្នកទទួល
រូបិយប័ណ្ណ និងចំនួន។ បើមិនត្រូវគ្នា ឬត្រូវពិនិត្យដោយបុគ្គលិក នោះមិន
ចាត់ទុកថាបានបង់ជោគជ័យទេ។ MD5 របស់ SDK ជាលេខសម្គាល់សម្រាប់ស្វែងរក
ស្ថានភាព មិនមែនជាភស្តុតាងថាបានទទួលប្រាក់ដោយខ្លួនវាឡើយ។

សម្រាប់សាកល្បង KHQR ត្រូវមានគណនី/API credentials របស់ Bakong ដែល
**អ្នកមានសិទ្ធិប្រើ** និង test environment សមស្រប។ កំណត់ក្នុង `.env`
ហើយ restart server បន្ទាប់ពីកែ។ កុំផ្សព្វផ្សាយ token៖

```dotenv
KHQR_ENABLED=True
KHQR_ALLOW_SQLITE_FOR_TESTING=True
KHQR_ACCOUNT_ID=your-test-account
KHQR_ACCOUNT_NAME=your-test-merchant-name
KHQR_ACCOUNT_CITY=your-test-city
KHQR_API_TOKEN=your-test-token
KHQR_API_BASE_URL=https://sit-api-bakong.nbc.org.kh
KHQR_USD_TO_KHR_RATE=4000
KHQR_NODE_EXECUTABLE=node
```

តម្លៃខាងលើជាឧទាហរណ៍ មិនមែន credentials ពិតទេ។ ប្រើ API URL ដែល
អនុញ្ញាត និងត្រូវនឹង credentials របស់អ្នក; SIT host ឧទាហរណ៍ត្រូវអាច
ភ្ជាប់ និងមានសុពលភាពសម្រាប់គណនីអ្នក។ អត្រាប្តូរប្រាក់ជាឧទាហរណ៍
មិនមែនអត្រាបច្ចុប្បន្នទេ។ `KHQR_ALLOW_SQLITE_FOR_TESTING=True`
ប្រើ **តែសម្រាប់ test ដាច់ដោយឡែក** មិនមែនប្រាក់ពិតទេ។ USD មិនទាមទារ
អត្រាប្តូរប្រាក់; KHR ប្រើអត្រាវិជ្ជមានដែលបានកំណត់។ QR ផុតកំណត់ក្រោយ
15 នាទី ប៉ុន្តែអាចពិនិត្យការទូទាត់ដែលមានរួចក្រោយផុតកំណត់។ Test
ស្វ័យប្រវត្តិ mock Bakong API ដូច្នេះមិនបញ្ជាក់ថាប្រតិបត្តិការពិតជោគជ័យទេ។

បើគ្មាន test credentials សូមទុក `KHQR_ENABLED=False` និងបញ្ចប់មេរៀន
ជាមួយ COD។ មុនប្រើប្រាក់ពិត ត្រូវមាន production database សមស្រប និង
ការត្រួតពិនិត្យសុវត្ថិភាព/deployment ដាច់ដោយឡែក។

## ផ្នែកទី ៧ — បង្កើតច្បាប់ចម្លងពីថតទទេ

Repository ពេញលេញគឺជាគំរូយោង។ លំហាត់នេះបង្កើត Django scaffold ហើយ
ផ្ទេរ source ជាផ្នែកតូចៗ។ រក្សា reference clone និងថតថ្មីឱ្យដាច់ពីគ្នា;
កុំប្រើ SQLite database ឬ `.env` រួមគ្នា។

1. បង្កើតថតទទេថ្មី ឧទាហរណ៍ `my-store` **នៅក្រៅ** reference clone។
   បើក terminal ក្នុងថតនោះ។ បង្កើត និង activate `.venv` តាមផ្នែក ៣A
   ឬ ៣B។
2. ចម្លង `requirements.txt`, `package.json`, `package-lock.json`,
   `.env.example` និង `.gitignore` ពី reference ទៅ `my-store/`។
   ដំឡើង dependencies ហើយបង្កើត scaffold៖

   ```sh
   python -m pip install -r requirements.txt
   django-admin startproject config .
   python manage.py startapp store
   ```

   ការកំណត់ដែល Django បង្កើតមិនទាន់ត្រូវការ `.env` ទេ។ កុំសរសេរជាន់
   ឯកសារ scaffold មុនបញ្ចប់ពាក្យបញ្ជាទាំងពីរ។ បង្កើត `static/` និង
   `media/` តាមប្រព័ន្ធរបស់អ្នក។ សម្រាប់ KHQR/test ប្រើ `npm ci`។
3. ប្រើ file explorer របស់ editor ដើម្បី **ជំនួស** ឯកសារទាំងអស់ក្នុង
   `config/` ដោយឯកសារពី reference។ ចម្លងថត `templates/` ទាំងមូល
   រួមទាំង layout និង markup។
4. ក្នុង `store/` ជំនួសឯកសារ scaffold ដោយឯកសារពី reference និងចម្លង
   source ដែលនៅសល់៖ `__init__.py`, `apps.py`, `models.py`, `admin.py`,
   `forms.py`, `cart.py`, `context_processors.py`, `views.py`, `urls.py`,
   `khqr.py`, `generate_khqr.js` និង `tests.py`។ ចម្លង
   `store/migrations/` ទាំងមូល រួម `__init__.py` និង migration `0001`
   ដល់ `0004`។ កុំចម្លង `__pycache__`។
5. ចម្លង `.env.example` ទៅ `.env` បង្កើត secret ថ្មី និងកំណត់ local
   ដូចផ្នែកទី ៣។ រត់ពាក្យបញ្ជានៅផ្នែកទី ៤ ហើយបន្ថែមទិន្នន័យតាម
   ផ្នែកទី ៥។ មិនចាំបាច់ `makemigrations` មុន `migrate` ដំបូងទេ
   ព្រោះបានចម្លង migrations រួចហើយ។
6. បើក source នីមួយៗក្នុងផ្នែកទី ៦ ហើយតាមដាន request ពី URL → view →
   model/form → template។ កែបន្តិចម្តងៗ ឧទាហរណ៍កែចំណងជើងក្នុង
   `templates/base.html` និង reload បន្ទាប់មកបន្ថែមទំនិញក្នុង admin
   ហើយតាមដានវាតាម catalog និង checkout។ ប្រៀបធៀបជាមួយ reference
   បើលទ្ធផលខុសគ្នា។

## ផ្នែកទី ៨ — Test និងដោះស្រាយបញ្ហា

បន្ទាប់ពីដំឡើង Python dependencies, Node dependencies និង `.env`៖

```sh
python manage.py check
python manage.py test store
```

Test runner បង្កើត test database ដាច់ដោយឡែក។ សម្រាប់តែ KHQR៖

```sh
python manage.py test store.tests.KHQRPaymentTests
```

| បញ្ហា | អ្វីដែលត្រូវពិនិត្យ |
| --- | --- |
| `No module named django` | Activate `.venv` ត្រឹមត្រូវ ហើយរត់ `python -m pip install -r requirements.txt`។ |
| មិនមាន `SECRET_KEY` | បង្កើត `.env` នៅ project root និងកំណត់ key ផ្ទាល់ខ្លួន។ |
| `Cannot find module 'bakong-khqr'` ឬ Node error | រត់ `npm ci` នៅ root ពិនិត្យ `node --version` និង server logs។ Exit code មិនអាចបញ្ជាក់មូលហេតុដោយខ្លួនវាទេ។ |
| មិនឃើញ KHQR នៅ checkout | វាត្រូវបានលាក់ពេល `KHQR_ENABLED=False`; កំណត់តែសម្រាប់ test ដែលមានការអនុញ្ញាត។ |
| KHQR configuration/API error | ពិនិត្យ account, API host ដែលអនុញ្ញាត, token, rate សម្រាប់ KHR, test database flag និងការភ្ជាប់សេវា; កុំបង្ហាញ token ជាសាធារណៈ។ |
| គ្មានទំនិញ | បង្កើត category និង active product មានស្តុកក្នុង admin; database ថ្មីគ្មានទិន្នន័យ។ |
| Missing table | រត់ `python manage.py migrate` ក្នុង project ដែលមាន `.env` របស់អ្នក។ |
| Port កំពុងប្រើ | បិទ development server ផ្សេង ឬប្រើ `python manage.py runserver 8001` ហើយបើក port 8001។ |
| រូបភាព/style មិនដំណើរការ | ពិនិត្យការបញ្ចូលរូបភាព ថត `media/`, local debug mode និងការភ្ជាប់ CDN។ |

**បញ្ជីបញ្ចប់៖** catalog បង្ហាញទំនិញ; COD checkout បន្ថយស្តុក;
receipt និង staff management ដំណើរការ; test ជោគជ័យ; និងអ្នកអាចពន្យល់
លំហូរ URL/view/model/template។ KHQR ជាលំហាត់បន្ថែមនៅពេលមាន
credentials សម្រាប់ test ដែលត្រូវបានអនុញ្ញាតប៉ុណ្ណោះ។
