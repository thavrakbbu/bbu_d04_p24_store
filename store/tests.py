from decimal import Decimal
from io import BytesIO
import json
import subprocess
from unittest.mock import patch
from urllib.error import URLError
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from .models import Category, CustomerContact, KHQRPayment, Product, Order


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

        session = self.client.session
        session["placed_order_ids"] = [order.pk]
        session.save()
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
                "full_name": "New Customer",
                "email": "new@example.com",
                "phone": "555-0101",
                "address": "1 Market Street",
                "password1": self.password,
                "password2": self.password,
            },
        )
        self.assertRedirects(response, reverse("store:product_list"))

        user = get_user_model().objects.get(username="new-customer")
        self.assertEqual(user.email, "new@example.com")
        self.add_product_to_cart()
        checkout = self.client.get(reverse("store:checkout"))
        self.assertEqual(
            {key: checkout.context["form"].initial[key] for key in ("full_name", "email", "phone", "address")},
            {
                "full_name": "New Customer",
                "email": "new@example.com",
                "phone": "555-0101",
                "address": "1 Market Street",
            },
        )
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
        self.assertEqual(user.customer_contact.full_name, "Checkout Customer")
        self.assertEqual(user.customer_contact.phone, "555-0155")
        self.assertEqual(user.customer_contact.address, "55 Market Street")
        self.assertEqual(order.user, user)
        self.assertEqual(
            self.client.session["_auth_user_id"],
            str(user.pk),
        )
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 2)
        self.assertEqual(self.client.session.get("cart", {}), {})
        self.add_product_to_cart()
        checkout = self.client.get(reverse("store:checkout"))
        self.assertEqual(checkout.context["form"].initial["full_name"], "Checkout Customer")
        self.assertEqual(checkout.context["form"].initial["phone"], "555-0155")
        self.assertEqual(checkout.context["form"].initial["address"], "55 Market Street")

    def test_returning_customer_changes_are_saved_without_changing_past_order(self):
        user = get_user_model().objects.create_user(
            username="returning", email="old@example.com", password=self.password,
        )
        CustomerContact.objects.create(
            user=user, full_name="Old Name", phone="555-0000", address="Old Address",
        )
        old_order = Order.objects.create(
            user=user, full_name="Old Name", email="old@example.com",
            phone="555-0000", address="Old Address",
        )
        self.client.force_login(user)
        self.add_product_to_cart()
        response = self.client.get(reverse("store:checkout"))
        self.assertEqual(response.context["form"].initial["address"], "Old Address")

        response = self.client.post(
            reverse("store:checkout"),
            {
                "full_name": "New Name", "email": "new@example.com",
                "phone": "555-0100", "address": "New Address",
                "payment_method": Order.PaymentMethod.COD,
            },
        )
        self.assertEqual(response.status_code, 302)
        user.refresh_from_db()
        old_order.refresh_from_db()
        self.assertEqual(user.email, "new@example.com")
        self.assertEqual(old_order.address, "Old Address")
        self.add_product_to_cart()
        response = self.client.get(reverse("store:checkout"))
        self.assertEqual(
            {key: response.context["form"].initial[key] for key in ("full_name", "email", "phone", "address")},
            {
                "full_name": "New Name", "email": "new@example.com",
                "phone": "555-0100", "address": "New Address",
            },
        )

    def test_existing_user_without_contact_uses_most_recent_order(self):
        user = get_user_model().objects.create_user(
            username="legacy", email="account@example.com", password=self.password,
        )
        Order.objects.create(
            user=user, full_name="First Name", email="first@example.com",
            phone="555-0001", address="First Address",
        )
        Order.objects.create(
            user=user, full_name="Recent Name", email="recent@example.com",
            phone="555-0002", address="Recent Address",
        )
        self.client.force_login(user)
        self.add_product_to_cart()
        response = self.client.get(reverse("store:checkout"))
        self.assertEqual(
            {key: response.context["form"].initial[key] for key in ("full_name", "email", "phone", "address")},
            {
                "full_name": "Recent Name", "email": "recent@example.com",
                "phone": "555-0002", "address": "Recent Address",
            },
        )

    def test_failed_checkout_does_not_change_saved_contact(self):
        user = get_user_model().objects.create_user(
            username="customer", email="old@example.com", password=self.password,
        )
        CustomerContact.objects.create(
            user=user, full_name="Old Name", phone="555-0000", address="Old Address",
        )
        self.client.force_login(user)
        self.add_product_to_cart()
        self.product.stock = 0
        self.product.save(update_fields=["stock"])
        response = self.client.post(
            reverse("store:checkout"),
            {
                "full_name": "New Name", "email": "new@example.com",
                "phone": "555-0100", "address": "New Address",
                "payment_method": Order.PaymentMethod.COD,
            },
        )
        self.assertRedirects(response, reverse("store:cart_detail"))
        user.refresh_from_db()
        self.assertEqual(user.email, "old@example.com")
        self.assertEqual(user.customer_contact.address, "Old Address")
        self.assertFalse(Order.objects.filter(user=user).exists())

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


@override_settings(
    KHQR_ENABLED=True,
    KHQR_ALLOW_SQLITE_FOR_TESTING=True,
    KHQR_ACCOUNT_ID="example@devb",
    KHQR_ACCOUNT_NAME="Example Store",
    KHQR_ACCOUNT_CITY="PHNOM PENH",
    KHQR_API_TOKEN="test-token",
    KHQR_API_BASE_URL="https://sit-api-bakong.nbc.org.kh",
    KHQR_USD_TO_KHR_RATE="4000.0000",
)
class KHQRPaymentTests(TestCase):
    def setUp(self):
        category = Category.objects.create(name="Test", slug="test")
        self.product = Product.objects.create(
            category=category, name="Test product", slug="test-product",
            price=Decimal("10.13"), stock=5,
        )
        self.data = {
            "full_name": "Test Customer", "email": "test@example.com",
            "phone": "123", "address": "Test Address",
            "payment_method": Order.PaymentMethod.KHQR,
            "khqr_currency": KHQRPayment.Currency.KHR,
        }

    def place_order(self):
        self.client.post(reverse("store:cart_add", args=[self.product.pk]), {"quantity": 1})
        response = self.client.post(reverse("store:checkout"), self.data)
        order = Order.objects.latest("pk")
        self.assertRedirects(response, reverse("store:khqr_payment", args=[order.pk]))
        return order, order.khqr_payment

    def api_response(self, payment, **changes):
        transaction = {
            "hash": "transaction-test-001", "toAccountId": payment.recipient,
            "currency": payment.currency, "amount": str(payment.amount),
        }
        transaction.update(changes)
        return BytesIO(json.dumps({"responseCode": 0, "data": transaction}).encode())

    def test_dynamic_qr_checkout_and_verified_payment(self):
        order, payment = self.place_order()
        self.assertEqual(payment.amount_khr, 40520)
        self.assertEqual(order.status, Order.Status.PENDING)
        image = self.client.get(reverse("store:khqr_image", args=[order.pk]))
        self.assertEqual(image.status_code, 200)
        self.assertEqual(image["Content-Type"], "image/png")
        page = self.client.get(reverse("store:khqr_payment", args=[order.pk]))
        self.assertContains(page, "40520 KHR")
        self.assertContains(page, "4000.0000 KHR per USD")
        self.assertContains(page, "Example Store")
        self.assertNotContains(page, "example@devb")
        script = (
            "const {BakongKHQR}=require('bakong-khqr');"
            "process.stdout.write(JSON.stringify(BakongKHQR.decode(process.argv[1])));"
        )
        decoded = json.loads(subprocess.check_output(
            [settings.KHQR_NODE_EXECUTABLE, "-e", script, payment.qr_payload], text=True,
        ))["data"]
        self.assertEqual(decoded["pointofInitiationMethod"], "12")
        self.assertEqual(decoded["bakongAccountID"], payment.recipient)
        self.assertEqual(decoded["merchantName"], "Example Store")
        self.assertEqual(decoded["transactionAmount"], str(payment.amount_khr))
        self.assertEqual(decoded["transactionCurrency"], "116")
        self.assertEqual(int(decoded["expirationTimestamp"]), int(payment.expires_at.timestamp() * 1000))

        with patch("store.khqr.urlopen", return_value=self.api_response(payment)) as call:
            response = self.client.post(reverse("store:khqr_check", args=[order.pk]))
        self.assertEqual(response.json()["status"], "paid")
        self.assertEqual(call.call_args.args[0].get_header("Authorization"), "Bearer test-token")
        payment.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(payment.transaction_hash, "transaction-test-001")
        self.assertEqual(order.status, Order.Status.PAID)
        self.assertEqual(self.client.post(reverse("store:khqr_check", args=[order.pk])).json()["status"], "paid")

    def test_frame_uses_the_name_encoded_in_the_payment_not_current_settings(self):
        with self.settings(KHQR_ACCOUNT_NAME="Shop 😀"):
            order, payment = self.place_order()
        with self.settings(KHQR_ACCOUNT_NAME="Different Store"):
            page = self.client.get(reverse("store:khqr_payment", args=[order.pk]))
        self.assertContains(page, "Shop 😀")
        self.assertNotContains(page, "Different Store")
        self.assertEqual(payment.recipient, "example@devb")

    def test_invalid_payload_shows_warning_instead_of_wrong_recipient(self):
        order, payment = self.place_order()
        KHQRPayment.objects.filter(pk=payment.pk).update(qr_payload="invalid")
        with self.assertLogs("store.khqr", level="WARNING"):
            page = self.client.get(reverse("store:khqr_payment", args=[order.pk]))
        self.assertContains(page, "Merchant name unavailable.")
        self.assertNotContains(page, "example@devb")

    @override_settings(KHQR_USD_TO_KHR_RATE="")
    def test_usd_qr_preserves_exact_amount_and_verifies_stored_values(self):
        self.data["khqr_currency"] = KHQRPayment.Currency.USD
        order, payment = self.place_order()
        self.assertEqual(payment.amount_usd, Decimal("10.13"))
        self.assertIsNone(payment.amount_khr)
        self.assertIsNone(payment.exchange_rate)
        script = (
            "const {BakongKHQR}=require('bakong-khqr');"
            "process.stdout.write(JSON.stringify(BakongKHQR.decode(process.argv[1])));"
        )
        decoded = json.loads(subprocess.check_output(
            [settings.KHQR_NODE_EXECUTABLE, "-e", script, payment.qr_payload], text=True,
        ))["data"]
        self.assertEqual(decoded["transactionAmount"], "10.13")
        self.assertEqual(decoded["transactionCurrency"], "840")
        page = self.client.get(reverse("store:khqr_payment", args=[order.pk]))
        self.assertContains(page, "10.13 USD")
        self.assertContains(page, "Scan with a participating banking app")
        self.assertNotContains(page, "Exchange rate:")
        with self.settings(KHQR_USD_TO_KHR_RATE="9999"), patch(
            "store.khqr.urlopen", return_value=self.api_response(payment),
        ):
            response = self.client.post(reverse("store:khqr_check", args=[order.pk]))
        self.assertEqual(response.json()["status"], "paid")
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)

    def test_usd_mismatched_amount_or_currency_requires_review(self):
        self.data["khqr_currency"] = KHQRPayment.Currency.USD
        for changes in ({"amount": "10.12"}, {"currency": "KHR"}):
            with self.subTest(changes=changes):
                order, payment = self.place_order()
                with patch("store.khqr.urlopen", return_value=self.api_response(
                    payment, hash=f"usd-transaction-{order.pk}", **changes,
                )):
                    response = self.client.post(reverse("store:khqr_check", args=[order.pk]))
                self.assertEqual(response.json()["status"], "review")
                order.refresh_from_db()
                self.assertEqual(order.status, Order.Status.PENDING)

    def test_currency_is_required_and_valid_for_khqr_only(self):
        self.client.post(reverse("store:cart_add", args=[self.product.pk]), {"quantity": 1})
        for currency in ("", "EUR"):
            with self.subTest(currency=currency):
                response = self.client.post(reverse("store:checkout"), {**self.data, "khqr_currency": currency})
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context["form"].errors["khqr_currency"])
                self.assertFalse(Order.objects.exists())
        response = self.client.post(reverse("store:checkout"), {
            **self.data, "payment_method": Order.PaymentMethod.COD, "khqr_currency": "",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Order.objects.get().payment_method, Order.PaymentMethod.COD)

    def test_usd_amount_is_shown_to_staff(self):
        self.data["khqr_currency"] = KHQRPayment.Currency.USD
        order, payment = self.place_order()
        staff = get_user_model().objects.create_superuser(username="manager", password="ExamplePassword#482")
        self.client.force_login(staff)
        response = self.client.get(reverse("store:admin_order_detail", args=[order.pk]))
        self.assertContains(response, "10.13 USD")

    @override_settings(KHQR_ENABLED=False)
    def test_disabled_payment_cannot_be_submitted(self):
        self.client.post(reverse("store:cart_add", args=[self.product.pk]), {"quantity": 1})
        response = self.client.post(reverse("store:checkout"), self.data)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Order.objects.exists())

    def test_order_and_payment_access_require_owner_session(self):
        order, payment = self.place_order()
        stranger = Client()
        for route in ("order_success", "khqr_payment", "khqr_image"):
            self.assertEqual(stranger.get(reverse(f"store:{route}", args=[order.pk])).status_code, 404)
        self.assertEqual(stranger.post(reverse("store:khqr_check", args=[order.pk])).status_code, 404)

    def test_not_found_and_network_errors_never_mark_paid(self):
        order, payment = self.place_order()
        missing = BytesIO(b'{"responseCode":1,"errorCode":1,"data":null}')
        with patch("store.khqr.urlopen", return_value=missing):
            self.assertEqual(self.client.post(reverse("store:khqr_check", args=[order.pk])).json()["status"], "pending")
        KHQRPayment.objects.filter(pk=payment.pk).update(last_checked_at=None)
        with patch("store.khqr.urlopen", side_effect=URLError("test failure")):
            response = self.client.post(reverse("store:khqr_check", args=[order.pk]))
        self.assertEqual(response.status_code, 503)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PENDING)

    def test_mismatched_payment_and_cancelled_order_require_review(self):
        order, payment = self.place_order()
        with patch("store.khqr.urlopen", return_value=self.api_response(payment, amount=1)):
            self.assertEqual(self.client.post(reverse("store:khqr_check", args=[order.pk])).json()["status"], "review")
        payment.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(payment.status, KHQRPayment.Status.REVIEW)
        self.assertEqual(order.status, Order.Status.PENDING)

        order2, payment2 = self.place_order()
        order2.status = Order.Status.CANCELLED
        order2.save(update_fields=["status"])
        with patch("store.khqr.urlopen", return_value=self.api_response(payment2, hash="transaction-test-002")):
            self.assertEqual(self.client.post(reverse("store:khqr_check", args=[order2.pk])).json()["status"], "review")
        order2.refresh_from_db()
        self.assertEqual(order2.status, Order.Status.CANCELLED)

    def test_wrong_recipient_or_currency_never_marks_paid(self):
        for changes in ({"toAccountId": "other@devb"}, {"currency": "USD"}):
            with self.subTest(changes=changes):
                order, payment = self.place_order()
                with patch("store.khqr.urlopen", return_value=self.api_response(
                    payment, hash=f"transaction-{order.pk}", **changes,
                )):
                    response = self.client.post(reverse("store:khqr_check", args=[order.pk]))
                self.assertEqual(response.json()["status"], "review")
                order.refresh_from_db()
                self.assertEqual(order.status, Order.Status.PENDING)

    def test_unrecognized_api_error_is_not_treated_as_unpaid_or_paid(self):
        order, payment = self.place_order()
        result = BytesIO(b'{"responseCode":1,"errorCode":99,"data":null}')
        with patch("store.khqr.urlopen", return_value=result):
            response = self.client.post(reverse("store:khqr_check", args=[order.pk]))
        self.assertEqual(response.status_code, 503)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PENDING)

    def test_existing_payment_can_be_checked_after_disabling_new_checkouts(self):
        order, payment = self.place_order()
        with self.settings(KHQR_ENABLED=False), patch(
            "store.khqr.urlopen", return_value=self.api_response(payment),
        ):
            response = self.client.post(reverse("store:khqr_check", args=[order.pk]))
        self.assertEqual(response.json()["status"], "paid")

    def test_expired_qr_is_hidden_but_payment_can_still_be_checked(self):
        order, payment = self.place_order()
        payment.expires_at = timezone.now() - timedelta(seconds=1)
        payment.save(update_fields=["expires_at"])
        self.assertEqual(self.client.get(reverse("store:khqr_image", args=[order.pk])).status_code, 404)
        self.assertContains(self.client.get(reverse("store:khqr_payment", args=[order.pk])), "The QR has expired")
        with patch("store.khqr.urlopen", return_value=self.api_response(payment)):
            self.assertEqual(self.client.post(reverse("store:khqr_check", args=[order.pk])).json()["status"], "paid")

    def test_duplicate_transaction_requires_review(self):
        order, payment = self.place_order()
        with patch("store.khqr.urlopen", return_value=self.api_response(payment)):
            self.assertEqual(self.client.post(reverse("store:khqr_check", args=[order.pk])).json()["status"], "paid")
        other_order, other_payment = self.place_order()
        with patch("store.khqr.urlopen", return_value=self.api_response(other_payment)):
            self.assertEqual(self.client.post(reverse("store:khqr_check", args=[other_order.pk])).json()["status"], "review")
        other_order.refresh_from_db()
        other_payment.refresh_from_db()
        self.assertEqual(other_order.status, Order.Status.PENDING)
        self.assertEqual(other_payment.status, KHQRPayment.Status.REVIEW)

    def test_unverified_payment_cannot_be_fulfilled_by_staff(self):
        order, payment = self.place_order()
        staff = get_user_model().objects.create_superuser(
            username="staff", password="ExamplePassword#482",
        )
        self.client.force_login(staff)
        response = self.client.post(
            reverse("store:admin_order_status_update", args=[order.pk]),
            {"status": Order.Status.PAID},
        )
        self.assertContains(response, "KHQR payment must be verified before fulfillment.")
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PENDING)

    def test_staff_can_reconcile_when_customer_leaves(self):
        order, payment = self.place_order()
        self.client.logout()
        staff = get_user_model().objects.create_superuser(
            username="staff", password="ExamplePassword#482",
        )
        self.client.force_login(staff)
        with patch("store.khqr.urlopen", return_value=self.api_response(payment)):
            response = self.client.post(reverse("store:admin_khqr_check", args=[order.pk]))
        self.assertRedirects(response, reverse("store:admin_order_detail", args=[order.pk]))
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)

    def test_payment_status_check_requires_csrf(self):
        order, payment = self.place_order()
        self.client.handler.enforce_csrf_checks = True
        response = self.client.post(reverse("store:khqr_check", args=[order.pk]))
        self.assertEqual(response.status_code, 403)

    def test_failed_configuration_does_not_create_order_or_decrement_stock(self):
        with self.settings(KHQR_API_BASE_URL="https://untrusted.example"):
            self.client.post(reverse("store:cart_add", args=[self.product.pk]), {"quantity": 1})
            response = self.client.post(reverse("store:checkout"), self.data)
        self.assertRedirects(response, reverse("store:cart_detail"))
        self.assertFalse(Order.objects.exists())
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 5)

    @override_settings(KHQR_USD_TO_KHR_RATE="4050")
    def test_khr_half_riel_rounds_up(self):
        self.product.price = Decimal("0.01")
        self.product.save(update_fields=["price"])
        order, payment = self.place_order()
        self.assertEqual(payment.amount_khr, 41)


class CustomerOrderTrackingTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="customer", password="ExamplePassword#482")
        self.other_user = get_user_model().objects.create_user(username="other", password="ExamplePassword#482")

    def make_order(self, user=None, status=Order.Status.SHIPPED):
        return Order.objects.create(
            user=user, full_name="Customer", email="customer@example.com",
            phone="123", address="Address", status=status,
        )

    def test_my_orders_requires_login_and_only_lists_account_orders(self):
        mine = self.make_order(self.user)
        other = self.make_order(self.other_user)
        self.make_order()
        url = reverse("store:my_orders")
        self.assertRedirects(self.client.get(url), f'{reverse("store:login")}?next={url}')
        self.client.force_login(self.user)
        response = self.client.get(url)
        self.assertContains(response, f"Track order #{mine.pk}")
        self.assertNotContains(response, f"Track order #{other.pk}")
        self.assertEqual(len(response.context["page_obj"]), 1)
        self.assertContains(self.client.get(reverse("store:order_success", args=[mine.pk])), "Confirm delivery")
        self.assertEqual(self.client.get(reverse("store:order_success", args=[other.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("store:confirm_delivery", args=[other.pk])).status_code, 404)
        session = self.client.session
        session["placed_order_ids"] = [other.pk]
        session.save()
        self.assertEqual(self.client.get(reverse("store:order_success", args=[other.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("store:confirm_delivery", args=[other.pk])).status_code, 404)
        other.refresh_from_db()
        self.assertEqual(other.status, Order.Status.SHIPPED)

    def test_owner_confirms_shipped_order_and_repeat_is_safe(self):
        order = self.make_order(self.user)
        self.client.force_login(self.user)
        url = reverse("store:confirm_delivery", args=[order.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        response = self.client.post(url, follow=True)
        self.assertContains(response, "Thank you for confirming delivery.")
        self.assertContains(response, "delivery confirmation does not verify payment")
        self.assertNotContains(response, "Payment has been marked paid.")
        self.assertNotContains(response, 'type="submit" class="rounded-lg bg-primary-container px-4 py-2 text-sm font-semibold text-on-primary hover:bg-primary">Confirm delivery')
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.DELIVERED)
        updated_at = order.updated_at
        response = self.client.post(url, follow=True)
        self.assertContains(response, "already marked delivered")
        order.refresh_from_db()
        self.assertEqual(order.updated_at, updated_at)

    def test_only_shipped_orders_can_be_confirmed_and_csrf_is_required(self):
        self.client.force_login(self.user)
        for status in (Order.Status.PENDING, Order.Status.PAID, Order.Status.CANCELLED):
            with self.subTest(status=status):
                order = self.make_order(self.user, status)
                response = self.client.post(reverse("store:confirm_delivery", args=[order.pk]), follow=True)
                self.assertContains(response, "Delivery can only be confirmed after the order is shipped.")
                order.refresh_from_db()
                self.assertEqual(order.status, status)
        order = self.make_order(self.user)
        self.client.handler.enforce_csrf_checks = True
        self.assertEqual(self.client.post(reverse("store:confirm_delivery", args=[order.pk])).status_code, 403)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.SHIPPED)

    def test_guest_confirmation_is_limited_to_placing_session(self):
        order = self.make_order()
        stranger = Client()
        url = reverse("store:confirm_delivery", args=[order.pk])
        self.assertEqual(stranger.post(url).status_code, 404)
        session = self.client.session
        session["placed_order_ids"] = [order.pk]
        session.save()
        self.assertContains(self.client.get(reverse("store:order_success", args=[order.pk])), "Confirm delivery")
        self.assertRedirects(self.client.post(url), reverse("store:order_success", args=[order.pk]))
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.DELIVERED)


class KHQRCurrencyMigrationTests(TransactionTestCase):
    migrate_from = ("store", "0003_alter_order_payment_method_khqrpayment")
    migrate_to = ("store", "0004_khqrpayment_amount_usd_khqrpayment_currency_and_more")

    def test_existing_khr_payments_are_preserved(self):
        executor = MigrationExecutor(connection)
        executor.migrate([self.migrate_from])
        self.addCleanup(lambda: MigrationExecutor(connection).migrate([self.migrate_to]))
        old_apps = executor.loader.project_state([self.migrate_from]).apps
        old_order = old_apps.get_model("store", "Order")
        old_payment = old_apps.get_model("store", "KHQRPayment")
        for index, status in enumerate(("PENDING", "PAID", "REVIEW"), start=1):
            order = old_order.objects.create(
                full_name="Customer", email="test@example.com", phone="123", address="Address",
                payment_method="KHQR",
            )
            old_payment.objects.create(
                order=order, amount_khr=40520, exchange_rate=Decimal("4000.0000"),
                recipient="example@devb", qr_payload="synthetic", qr_md5=f"{index:032x}",
                status=status, expires_at=timezone.now(),
            )
        executor = MigrationExecutor(connection)
        executor.migrate([self.migrate_to])
        payments = list(KHQRPayment.objects.order_by("pk"))
        self.assertEqual([payment.status for payment in payments], ["PENDING", "PAID", "REVIEW"])
        for payment in payments:
            self.assertEqual(payment.currency, "KHR")
            self.assertEqual(payment.amount, 40520)
            self.assertEqual(payment.exchange_rate, Decimal("4000.0000"))
            self.assertIsNone(payment.amount_usd)
        with override_settings(
            KHQR_API_BASE_URL="https://sit-api-bakong.nbc.org.kh",
            KHQR_API_TOKEN="test-token",
            KHQR_USD_TO_KHR_RATE="9999",
        ), patch("store.khqr.urlopen", return_value=BytesIO(json.dumps({
            "responseCode": 0,
            "data": {
                "hash": "old-payment-transaction",
                "toAccountId": "example@devb",
                "currency": "KHR",
                "amount": 40520,
            },
        }).encode())):
            from .khqr import verify_payment
            self.assertEqual(verify_payment(payments[0]), "paid")