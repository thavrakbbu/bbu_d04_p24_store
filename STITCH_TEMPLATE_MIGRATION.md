# Applying the Stitch storefront template

This guide analyzes `templates/from_stich/home.html` and applies its storefront
design to the existing Django project in small, verifiable steps. Work on only
the named target file in each step; finish its checks before moving on.

## Current implementation status

The storefront and custom staff management scope are implemented:

- Shared design shell: `templates/base.html`.
- Catalog, including functional availability, maximum-price, and sort filters:
  `templates/store/product_list.html`, `store/forms.py`, and `store/views.py`.
- Product detail: `templates/store/product_detail.html`.
- Cart update, remove, and clear actions:
  `templates/store/cart_detail.html`, `store/views.py`, and `store/urls.py`.
- Checkout and order confirmation:
  `templates/store/checkout.html` and `templates/store/order_success.html`.
- Staff overview, product catalog management, and order fulfillment:
  `templates/store/management/`, with routes under `/manage/`.
- Product staff actions include create, edit, publish, and archive. Archived
  products remain in the database so order history is preserved.
- Order staff actions include search, status filtering, and order details.
  Cancelling pending or paid orders restores their item quantities to stock;
  cancelled orders cannot be reopened, and shipped or delivered orders cannot
  be cancelled through this interface.
- Staff pages require an active staff account and the corresponding Django
  model permissions. Manage those permissions through Django admin.
- Customer registration, sign-in, and POST-based sign-out use Django's auth
  system. Guests can optionally create an account during checkout; that account
  is linked to the order and signed in after a successful purchase.
- The storefront's Manage link appears only for active staff accounts.
- Focused rendering and behavior coverage: `store/tests.py`.

Validation completed:

```bash
./venv/bin/python manage.py check
./venv/bin/python manage.py test store.tests
```

Both commands pass (26 tests). Browser checks confirmed catalog filtering,
product detail and sold-out states, cart and checkout flows, and the custom
staff overview, product list/form, and order list/detail screens. Automated
tests cover storefront behavior, management permissions, product updates,
order cancellation inventory handling, and customer account flows.

## What the Stitch file contains

`templates/from_stich/home.html` is a complete standalone HTML page. Its main
sections are:

- A fixed header with branding, search, navigation, and a cart badge.
- An editorial hero and inventory summary.
- A catalog sidebar with category, stock, and price filters.
- A toolbar, six hard-coded product cards, and an empty state.
- A client-side sorting/filtering script and a fake add-to-cart toast.
- A footer.

It also embeds Tailwind CDN configuration, Google Fonts, Material Symbols,
inline JavaScript, and remote image URLs. Treat the file as a visual reference,
not as a Django-ready page: its `href="#"` links, sample counts/products, and
`addToCart()` function are placeholders and do not use this project's routes or
cart endpoint.

## Existing Django pieces to preserve

- `templates/base.html` is the shared page shell. It already provides the
  Tailwind CDN, search form (`q`), Django messages, cart link, and `{% block
  content %}`.
- `templates/store/product_list.html` is the catalog page. It extends
  `base.html`, renders real categories and products, and submits availability,
  price-ceiling, and sort filters as GET parameters.
- `store/views.py` provides the catalog query, applies search/category/filter
  constraints, and surfaces invalid filter values.
- `Product` has `name`, `description`, `price`, `stock`, `image`, `is_active`,
  `category`, `is_in_stock`, and `get_absolute_url()`.
- `store:cart_add` is a **POST** endpoint. Add-to-cart forms must include
  `{% csrf_token %}` and submit `quantity`; the visible cart is supplied by the
  `cart` context processor. Do not replace this with the Stitch JavaScript
  toast, which only displays a message and does not add anything to the cart.

## Before starting

From the project root, run the current checks and note any pre-existing
failures:

```bash
./venv/bin/python manage.py check
./venv/bin/python manage.py test store.tests
```

Keep `templates/from_stich/home.html` unchanged as the visual reference. Do not
copy its hard-coded products, inventory numbers, fake navigation, or fake
cart behavior into the live catalog.

## Step 1 — Update `templates/base.html` only

Bring the shared shell closer to the Stitch style: typography, forest-green
palette, spacing, header treatment, and (if desired) footer. Keep the existing
Django structure and working behavior:

1. Keep the `<title>` block and the `{% block content %}` insertion point.
2. Keep the search form posting `q` to `store:product_list`.
3. Keep the cart link pointed at `store:cart_detail` and its count based on
   `cart`.
4. Keep rendering Django `messages`.
5. Add Stitch font/icon links and shared design tokens here rather than
   duplicating the page shell in the catalog template.
6. Avoid adding Stitch's placeholder links or hard-coded cart count.

**Checkpoint:** Open the current product list, product detail, cart, checkout,
and order-success pages. Confirm they still render through the shared base,
and that search, cart navigation, and messages still work. Run:

```bash
./venv/bin/python manage.py check
./venv/bin/python manage.py test store.tests
```

Do not begin Step 2 until this checkpoint passes.

## Step 2 — Update `templates/store/product_list.html` only

Replace the catalog's visual structure with the Stitch hero/sidebar/toolbar/
grid design while keeping its current Django data and behavior:

1. Keep `{% extends "base.html" %}`, the title block, and the content block.
2. Build category links from `categories`; use each category's
   `get_absolute_url` and preserve the active-category styling.
3. Render products with `{% for product in products %}` and retain `{% empty %}`
   for the no-results state.
4. For every card, use the product's real fields: `product.name`,
   `product.description`, `product.price`, `product.category.name`,
   `product.stock`, and `product.image`. Keep an image fallback when no image
   is uploaded.
5. Link product images/titles and the “View Item” action to
   `product.get_absolute_url`.
6. For products with stock, use a POST form targeting
   `{% url 'store:cart_add' product.id %}`. Include `{% csrf_token %}` and a
   quantity input. For zero-stock products, show a disabled sold-out action.
7. Keep the search query visible and keep category/search headings based on
   `category` and `query`.
8. Use `products.count` for the displayed result count; do not use the sample
   “6 items”, category totals, or inventory figures from the Stitch mock.
9. Keep availability, maximum-price, and sorting controls as GET filters.
   Preserve the search query and selected values, use the actual catalog price
   range, and show validation errors for invalid values. Do not copy the
   mock's hard-coded client-side product sorting/filtering script.

**Checkpoint:** Test the catalog with at least one product with stock, one
without stock, an uploaded image and a product without an image, a category
page, a search with results, and a search with no results. Confirm adding an
in-stock product uses the real cart flow and the sold-out action cannot submit.
Then run:

```bash
./venv/bin/python manage.py check
./venv/bin/python manage.py test store.tests
```

## Step 3 — Apply the remaining storefront screens

Use the Stitch pages as visual references and update the matching Django
templates one at a time:

| Stitch source | Django destination | Keep functional |
| --- | --- | --- |
| `templates/from_stich/product_detail.html` | `templates/store/product_detail.html` | Live image, stock, price, and CSRF-protected quantity form |
| `templates/from_stich/shoping_cart.html` | `templates/store/cart_detail.html` | Session cart values, quantity update, remove, clear, and checkout |
| `templates/from_stich/checkout.html` | `templates/store/checkout.html` | `OrderCreateForm`, validation errors, and current cart summary |
| `templates/from_stich/order_confirmation.html` | `templates/store/order_success.html` | Real order state, contact details, item price snapshots, and total |

Do not copy sample customer/order data, hard-coded prices or totals, fake
payment success, or placeholder links. The project does not have multiple
product images, shipping/tax calculations, or a payment gateway; avoid
presenting those mock features as live functionality. In particular, the
digital payment method records a preference only and does not charge a card.

The cart clear action uses a POST endpoint and CSRF protection. Keep cart
quantity updates and checkout stock validation on the existing server-side
routes; do not replace them with client-only state.

## Step 4 — Final verification

After all chosen steps are complete:

```bash
./venv/bin/python manage.py check
./venv/bin/python manage.py test store.tests
```

Verify responsive layout and all flows: category navigation, search, filters,
product detail, add/update/remove/clear cart, checkout validation, order
confirmation, flash messages, and zero-stock handling. Keep the Stitch source
files as references.

## Custom staff management

The Stitch files `templates/from_stich/admin_product_management.html` and
`templates/from_stich/admin_order_management.html` are visual references, not
working admin pages: their counts, records, navigation, and actions are mock
content. The project-backed custom management screens live under
`templates/store/management/` and use the real `Product`, `Order`, and
`OrderItem` data.

Open `/manage/` as a staff account with the appropriate model permissions.
Product management supports search, category/visibility filters, create, edit,
publish, and archive. Order management supports search, status filtering,
customer and item details, and status updates. Permanent product deletion and
manual order creation are intentionally omitted; archiving preserves historic
order references.

Customers can register or sign in from the storefront navigation. Guests may
also opt into account creation in checkout; the account is only saved if the
order succeeds, and the order is associated with that account.
