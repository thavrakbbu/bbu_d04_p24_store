from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from .models import Category, Product, Order


class EcommerceFlowTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Gear", slug="gear")
        self.product = Product.objects.create(
            category=self.category,
            name="Weatherproof Jacket",
            slug="weatherproof-jacket",
            price=Decimal("40.00"),
            stock=2,
            is_active=True,
        )
        self.sold_out_product = Product.objects.create(
            category=self.category,
            name="Limited Cap",
            slug="limited-cap",
            price=Decimal("15.00"),
            stock=0,
            is_active=True,
        )

    def test_cannot_add_sold_out_product_to_cart(self):
        response = self.client.post(
            reverse("store:cart_add", args=[self.sold_out_product.id]),
            {"quantity": 1},
        )
        self.assertRedirects(response, self.sold_out_product.get_absolute_url())
        self.assertEqual(self.client.session.get("cart", {}), {})

    def test_product_list_renders_products_with_real_cart_actions(self):
        response = self.client.get(reverse("store:product_list"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "store/product_list.html")
        self.assertContains(response, self.product.name)
        self.assertContains(
            response,
            f'action="{reverse("store:cart_add", args=[self.product.id])}"',
            html=False,
        )
        self.assertContains(response, 'name="quantity"', html=False)
        self.assertContains(response, self.sold_out_product.name)
        self.assertContains(response, "Sold out")

    def test_catalog_stock_filter_only_shows_available_products(self):
        response = self.client.get(
            reverse("store:product_list"),
            {"availability": "in_stock"},
        )

        self.assertContains(response, self.product.name)
        self.assertNotContains(response, self.sold_out_product.name)

    def test_catalog_price_ceiling_filters_products(self):
        response = self.client.get(
            reverse("store:product_list"),
            {"price_max": "20.00"},
        )

        self.assertContains(response, self.sold_out_product.name)
        self.assertNotContains(response, self.product.name)

        above_catalog = self.client.get(
            reverse("store:product_list"),
            {"price_max": "5000.00"},
        )
        self.assertContains(above_catalog, self.product.name)
        self.assertEqual(
            above_catalog.context["selected_price_max"],
            Decimal("40.00"),
        )

    def test_catalog_sort_orders_by_price_and_reports_invalid_filter(self):
        response = self.client.get(
            reverse("store:product_list"),
            {"sort": "price-asc"},
        )
        content = response.content.decode()
        self.assertLess(
            content.index(self.sold_out_product.name),
            content.index(self.product.name),
        )

        invalid_response = self.client.get(
            reverse("store:product_list"),
            {"price_max": "not-a-price"},
        )
        self.assertContains(
            invalid_response,
            "Some filter values were invalid.",
        )

    def test_product_detail_renders_stock_and_quantity_form(self):
        response = self.client.get(self.product.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "store/product_detail.html")
        self.assertContains(response, self.product.name)
        self.assertContains(response, 'name="quantity"', html=False)
        self.assertContains(response, 'max="2"', html=False)
        self.assertContains(response, "In stock")

    def test_cart_renders_items_and_clear_action(self):
        self.client.post(
            reverse("store:cart_add", args=[self.product.id]),
            {"quantity": 1},
        )

        response = self.client.get(reverse("store:cart_detail"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "store/cart_detail.html")
        self.assertContains(response, self.product.name)
        self.assertContains(
            response,
            f'action="{reverse("store:cart_clear")}"',
            html=False,
        )

    def test_cart_clear_requires_post_and_removes_session_items(self):
        self.client.post(
            reverse("store:cart_add", args=[self.product.id]),
            {"quantity": 1},
        )

        get_response = self.client.get(reverse("store:cart_clear"))
        self.assertEqual(get_response.status_code, 405)

        response = self.client.post(reverse("store:cart_clear"))

        self.assertRedirects(response, reverse("store:cart_detail"))
        self.assertEqual(self.client.session.get("cart", {}), {})

    def test_checkout_renders_form_and_live_summary(self):
        self.client.post(
            reverse("store:cart_add", args=[self.product.id]),
            {"quantity": 1},
        )

        response = self.client.get(reverse("store:checkout"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "store/checkout.html")
        self.assertContains(response, self.product.name)
        self.assertContains(response, 'name="payment_method"', html=False)
        self.assertContains(response, "Online card processing is not configured")

    def test_order_success_renders_order_snapshot(self):
        order = Order.objects.create(
            full_name="Jane Doe",
            email="jane@example.com",
            phone="555-0199",
            address="123 Market St",
            payment_method=Order.PaymentMethod.COD,
        )
        order.items.create(
            product=self.product,
            price=Decimal("40.00"),
            quantity=2,
        )

        response = self.client.get(
            reverse("store:order_success", args=[order.id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "store/order_success.html")
        self.assertContains(response, "Jane Doe")
        self.assertContains(response, self.product.name)
        self.assertContains(response, "$80.00")

    def test_cart_caps_quantity_at_available_stock(self):
        self.client.post(
            reverse("store:cart_add", args=[self.product.id]),
            {"quantity": 99},
        )
        cart = self.client.session["cart"]
        self.assertEqual(cart[str(self.product.id)]["quantity"], 2)

    def test_empty_cart_redirects_away_from_checkout(self):
        response = self.client.get(reverse("store:checkout"))
        self.assertRedirects(response, reverse("store:product_list"))

    def test_atomic_checkout_deducts_stock_and_snapshots_price(self):
        # Add 2 units to cart
        self.client.post(
            reverse("store:cart_add", args=[self.product.id]),
            {"quantity": 2},
        )

        # Submit valid checkout form
        response = self.client.post(
            reverse("store:checkout"),
            {
                "full_name": "Jane Doe",
                "email": "jane@example.com",
                "phone": "555-0199",
                "address": "123 Market St",
                "payment_method": Order.PaymentMethod.COD,
            },
        )

        order = Order.objects.get()
        self.assertRedirects(response, reverse("store:order_success", args=[order.id]))

        # Verify stock reached 0 and cart cleared
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 0)
        self.assertEqual(self.client.session.get("cart", {}), {})

        # Verify historical price snapshot holds even if catalog price changes
        self.product.price = Decimal("55.00")
        self.product.save()
        order_item = order.items.first()
        self.assertEqual(order_item.price, Decimal("40.00"))
        self.assertEqual(order.total_cost, Decimal("80.00"))

    def test_checkout_rolls_back_if_stock_depleted_mid_session(self):
        self.client.post(
            reverse("store:cart_add", args=[self.product.id]),
            {"quantity": 2},
        )

        # Simulate another buyer buying 1 unit before checkout submits
        self.product.stock = 1
        self.product.save()

        response = self.client.post(
            reverse("store:checkout"),
            {
                "full_name": "Late Buyer",
                "email": "late@example.com",
                "phone": "555-0100",
                "address": "456 Side Ave",
                "payment_method": Order.PaymentMethod.COD,
            },
        )

        # Transaction must roll back: 0 orders created, stock remains 1
        self.assertRedirects(response, reverse("store:cart_detail"))
        self.assertEqual(Order.objects.count(), 0)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 1)


class StoreManagementTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Field Gear", slug="field-gear")
        self.product = Product.objects.create(
            category=self.category,
            name="Canvas Tote",
            slug="canvas-tote",
            description="A durable everyday bag.",
            price=Decimal("24.50"),
            stock=3,
            is_active=True,
        )
        self.admin = get_user_model().objects.create_superuser(
            username="store-admin",
            email="admin@example.com",
            password="test-password",
        )

    def test_management_hub_requires_staff_access(self):
        dashboard_url = reverse("store:admin_dashboard")
        response = self.client.get(dashboard_url)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response["Location"])

        customer = get_user_model().objects.create_user(
            username="customer",
            password="test-password",
        )
        self.client.force_login(customer)
        response = self.client.get(dashboard_url)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response["Location"])

    def test_staff_without_model_permission_cannot_view_products(self):
        staff_user = get_user_model().objects.create_user(
            username="limited-staff",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(staff_user)

        response = self.client.get(reverse("store:admin_product_list"))

        self.assertEqual(response.status_code, 403)

    def test_product_management_creates_edits_and_archives_products(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("store:admin_product_list"))
        self.assertTemplateUsed(response, "store/management/product_list.html")
        self.assertContains(response, self.product.name)

        response = self.client.post(
            reverse("store:admin_product_create"),
            {
                "name": "Wool Blanket",
                "slug": "",
                "category": self.category.id,
                "description": "A warm camp blanket.",
                "price": "89.95",
                "stock": "7",
                "is_active": "on",
            },
        )
        self.assertRedirects(response, reverse("store:admin_product_list"))
        created_product = Product.objects.get(name="Wool Blanket")
        self.assertEqual(created_product.slug, "wool-blanket")

        response = self.client.post(
            reverse("store:admin_product_edit", args=[created_product.id]),
            {
                "name": "Wool Camp Blanket",
                "slug": "wool-camp-blanket",
                "category": self.category.id,
                "description": "Updated blanket details.",
                "price": "95.00",
                "stock": "5",
                "is_active": "on",
            },
        )
        self.assertRedirects(response, reverse("store:admin_product_list"))
        created_product.refresh_from_db()
        self.assertEqual(created_product.price, Decimal("95.00"))

        response = self.client.post(
            reverse(
                "store:admin_product_toggle_active",
                args=[created_product.id],
            )
        )
        self.assertRedirects(response, reverse("store:admin_product_list"))
        created_product.refresh_from_db()
        self.assertFalse(created_product.is_active)

    def test_product_form_surfaces_invalid_values_without_saving(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("store:admin_product_create"),
            {
                "name": "Invalid Product",
                "slug": "",
                "category": self.category.id,
                "description": "",
                "price": "-1.00",
                "stock": "-2",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ensure this value is greater than or equal to 0.01.")
        self.assertFalse(Product.objects.filter(name="Invalid Product").exists())

    def test_order_management_search_and_cancel_return_stock_once(self):
        self.product.stock = 2
        self.product.save(update_fields=["stock"])
        order = Order.objects.create(
            full_name="Taylor Buyer",
            email="taylor@example.com",
            phone="555-0123",
            address="10 Market Street",
        )
        order.items.create(
            product=self.product,
            price=self.product.price,
            quantity=1,
        )
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse("store:admin_order_list"),
            {"q": "Taylor"},
        )
        self.assertTemplateUsed(response, "store/management/order_list.html")
        self.assertContains(response, "Taylor Buyer")
        self.assertContains(response, f"Manage order #{order.id}")

        response = self.client.get(
            reverse("store:admin_order_detail", args=[order.id])
        )
        self.assertTemplateUsed(response, "store/management/order_detail.html")
        self.assertContains(response, "10 Market Street")

        response = self.client.post(
            reverse("store:admin_order_status_update", args=[order.id]),
            {"status": Order.Status.CANCELLED},
        )
        self.assertRedirects(
            response,
            reverse("store:admin_order_detail", args=[order.id]),
        )
        self.product.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(self.product.stock, 3)
        self.assertEqual(order.status, Order.Status.CANCELLED)

        response = self.client.post(
            reverse("store:admin_order_status_update", args=[order.id]),
            {"status": Order.Status.PAID},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Cancelled orders cannot be reopened.")
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 3)

    def test_shipped_order_cannot_be_cancelled(self):
        self.product.stock = 2
        self.product.save(update_fields=["stock"])
        order = Order.objects.create(
            full_name="Morgan Buyer",
            email="morgan@example.com",
            phone="555-0124",
            address="11 Market Street",
            status=Order.Status.SHIPPED,
        )
        order.items.create(
            product=self.product,
            price=self.product.price,
            quantity=1,
        )
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("store:admin_order_status_update", args=[order.id]),
            {"status": Order.Status.CANCELLED},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Only pending or paid orders can be cancelled")
        self.product.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(self.product.stock, 2)
        self.assertEqual(order.status, Order.Status.SHIPPED)


class CustomerAccountTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Everyday", slug="everyday")
        self.product = Product.objects.create(
            category=self.category,
            name="Travel Mug",
            slug="travel-mug",
            price=Decimal("18.00"),
            stock=3,
            is_active=True,
        )
        self.password = "MarketRidge#47-Durable"

    def add_product_to_cart(self):
        self.client.post(
            reverse("store:cart_add", args=[self.product.id]),
            {"quantity": 1},
        )

    def test_guest_can_register_login_and_logout(self):
        response = self.client.get(reverse("store:register"))
        self.assertTemplateUsed(response, "registration/register.html")
        response = self.client.post(
            reverse("store:register"),
            {
                "username": "new-customer",
                "email": "new@example.com",
                "password1": self.password,
                "password2": self.password,
            },
        )
        self.assertRedirects(response, reverse("store:product_list"))

        user = get_user_model().objects.get(username="new-customer")
        self.assertEqual(user.email, "new@example.com")
        self.assertFalse(user.is_staff)
        self.assertEqual(
            self.client.session["_auth_user_id"],
            str(user.pk),
        )

        response = self.client.post(reverse("store:logout"))
        self.assertRedirects(response, reverse("store:product_list"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_existing_customer_can_sign_in(self):
        user = get_user_model().objects.create_user(
            username="returning-customer",
            password=self.password,
        )
        response = self.client.get(reverse("store:login"))
        self.assertTemplateUsed(response, "registration/login.html")

        response = self.client.post(
            reverse("store:login"),
            {
                "username": user.username,
                "password": self.password,
            },
        )

        self.assertRedirects(response, reverse("store:product_list"))
        self.assertEqual(
            self.client.session["_auth_user_id"],
            str(user.pk),
        )

    def test_manage_link_is_only_shown_to_staff(self):
        response = self.client.get(reverse("store:product_list"))
        self.assertContains(response, "Sign in")
        self.assertContains(response, "Register")
        self.assertNotContains(response, 'href="/manage/"')

        staff_user = get_user_model().objects.create_user(
            username="store-staff",
            password=self.password,
            is_staff=True,
        )
        self.client.force_login(staff_user)
        response = self.client.get(reverse("store:product_list"))
        self.assertContains(response, 'href="/manage/"')

    def test_guest_can_register_during_checkout(self):
        self.add_product_to_cart()
        response = self.client.get(reverse("store:checkout"))
        self.assertContains(response, "Create an account with this order")

        response = self.client.post(
            reverse("store:checkout"),
            {
                "full_name": "Checkout Customer",
                "email": "checkout@example.com",
                "phone": "555-0155",
                "address": "55 Market Street",
                "payment_method": Order.PaymentMethod.COD,
                "create_account": "on",
                "account-username": "checkout-customer",
                "account-password1": self.password,
                "account-password2": self.password,
            },
        )

        user = get_user_model().objects.get(username="checkout-customer")
        order = Order.objects.get()
        self.assertRedirects(
            response,
            reverse("store:order_success", args=[order.id]),
        )
        self.assertEqual(user.email, "checkout@example.com")
        self.assertEqual(order.user, user)
        self.assertEqual(
            self.client.session["_auth_user_id"],
            str(user.pk),
        )
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 2)
        self.assertEqual(self.client.session.get("cart", {}), {})

    def test_invalid_checkout_account_does_not_create_order_or_user(self):
        self.add_product_to_cart()

        response = self.client.post(
            reverse("store:checkout"),
            {
                "full_name": "Checkout Customer",
                "email": "checkout@example.com",
                "phone": "555-0155",
                "address": "55 Market Street",
                "payment_method": Order.PaymentMethod.COD,
                "create_account": "on",
                "account-username": "mismatched-customer",
                "account-password1": self.password,
                "account-password2": "DifferentPassword#958",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "The two password fields didn’t match.")
        self.assertFalse(
            get_user_model().objects.filter(username="mismatched-customer").exists()
        )
        self.assertEqual(Order.objects.count(), 0)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 3)

    def test_checkout_stock_failure_rolls_back_new_account_and_order(self):
        self.add_product_to_cart()
        self.product.stock = 0
        self.product.save(update_fields=["stock"])

        response = self.client.post(
            reverse("store:checkout"),
            {
                "full_name": "Checkout Customer",
                "email": "checkout@example.com",
                "phone": "555-0155",
                "address": "55 Market Street",
                "payment_method": Order.PaymentMethod.COD,
                "create_account": "on",
                "account-username": "stock-failure-customer",
                "account-password1": self.password,
                "account-password2": self.password,
            },
        )

        self.assertRedirects(response, reverse("store:cart_detail"))
        self.assertFalse(
            get_user_model().objects.filter(username="stock-failure-customer").exists()
        )
        self.assertEqual(Order.objects.count(), 0)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 0)