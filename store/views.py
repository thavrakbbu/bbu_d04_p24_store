from decimal import Decimal

from django.conf import settings
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import login as auth_login
from django.contrib.auth.decorators import login_required, permission_required
from django.core.paginator import Paginator
from django.db import transaction
from django.contrib import messages
from django.db.models import Max, Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.decorators.cache import never_cache
from .cart import Cart
from .khqr import PaymentError, create_payment, merchant_name_from_payload, verify_payment
from .forms import (
    CatalogFilterForm,
    CheckoutAccountForm,
    OrderCreateForm,
    OrderManagementFilterForm,
    OrderStatusForm,
    ProductManagementFilterForm,
    ProductManagementForm,
    RegistrationForm,
)
from .models import Category, CustomerContact, KHQRPayment, Order, OrderItem, Product


def product_list(request, category_slug=None):
    category = None
    categories = Category.objects.all()
    products = Product.objects.filter(is_active=True).select_related("category")

    if category_slug:
        category = get_object_or_404(Category, slug=category_slug)
        products = products.filter(category=category)

    query = request.GET.get("q", "").strip()
    if query:
        products = products.filter(
            Q(name__icontains=query) | Q(description__icontains=query)
        )

    max_price = products.aggregate(max_price=Max("price"))["max_price"] or Decimal("0.00")
    price_range_max = max_price if max_price > 0 else Decimal("1.00")

    filter_data = request.GET.copy()
    if "availability" not in filter_data:
        filter_data["availability"] = "all"
    if "price_max" not in filter_data:
        filter_data["price_max"] = str(max_price)
    if "sort" not in filter_data:
        filter_data["sort"] = "featured"

    filter_form = CatalogFilterForm(filter_data)
    selected_price_max = max_price
    if filter_form.is_valid():
        availability = filter_form.cleaned_data["availability"] or "all"
        requested_price_max = filter_form.cleaned_data["price_max"]
        selected_price_max = (
            min(requested_price_max, max_price)
            if requested_price_max is not None
            else max_price
        )
        sort = filter_form.cleaned_data["sort"] or "featured"

        if availability == "in_stock":
            products = products.filter(stock__gt=0)
        if requested_price_max is not None:
            products = products.filter(price__lte=selected_price_max)

        if sort == "price-asc":
            products = products.order_by("price", "name")
        elif sort == "price-desc":
            products = products.order_by("-price", "name")
        elif sort == "stock-desc":
            products = products.order_by("-stock", "-created_at")
    else:
        selected_price_max = max_price

    return render(
        request,
        "store/product_list.html",
        {
            "category": category,
            "categories": categories,
            "products": products,
            "query": query,
            "filter_form": filter_form,
            "max_price": price_range_max,
            "selected_price_max": selected_price_max,
        },
    )


def product_detail(request, slug):
    product = get_object_or_404(Product, slug=slug, is_active=True)
    return render(request, "store/product_detail.html", {"product": product})

@require_POST
def cart_add(request, product_id):
    cart = Cart(request)
    product = get_object_or_404(Product, id=product_id, is_active=True)

    if product.stock < 1:
        messages.error(request, f"Sorry, {product.name} is out of stock.")
        return redirect(product.get_absolute_url())

    try:
        quantity = int(request.POST.get("quantity", 1))
    except (TypeError, ValueError):
        quantity = 1

    override = request.POST.get("override") == "True"
    cart.add(product=product, quantity=quantity, override_quantity=override)
    messages.success(request, f"Updated {product.name} in your cart.")
    return redirect("store:cart_detail")


@require_POST
def cart_remove(request, product_id):
    cart = Cart(request)
    product = get_object_or_404(Product, id=product_id)
    cart.remove(product)
    messages.info(request, f"Removed {product.name} from your cart.")
    return redirect("store:cart_detail")


@require_POST
def cart_clear(request):
    Cart(request).clear()
    messages.info(request, "Your cart has been emptied.")
    return redirect("store:cart_detail")


def cart_detail(request):
    cart = Cart(request)
    return render(request, "store/cart_detail.html", {"cart": cart})


def checkout(request):
    cart = Cart(request)
    if len(cart) == 0:
        messages.warning(request, "Your cart is empty.")
        return redirect("store:product_list")

    if request.method == "POST":
        form = OrderCreateForm(request.POST)
        create_account = (
            not request.user.is_authenticated
            and request.POST.get("create_account") == "on"
        )
        account_form = None
        if not request.user.is_authenticated:
            account_form = CheckoutAccountForm(
                request.POST if create_account else None,
                prefix="account",
            )
        order_form_valid = form.is_valid()
        account_form_valid = not create_account or account_form.is_valid()

        if order_form_valid and account_form_valid:
            new_user = None
            try:
                with transaction.atomic():
                    if create_account:
                        new_user = account_form.save(commit=False)
                        new_user.email = form.cleaned_data["email"]
                        new_user.save()

                    order = form.save(commit=False)
                    if request.user.is_authenticated:
                        order.user = request.user
                    elif new_user is not None:
                        order.user = new_user
                    order.save()

                    for item in cart:
                        # Lock product row until transaction finishes
                        product = Product.objects.select_for_update().get(id=item["product"].id)
                        if product.stock < item["quantity"]:
                            raise ValueError(
                                f"Insufficient stock for {product.name}. Only {product.stock} left."
                            )

                        OrderItem.objects.create(
                            order=order,
                            product=product,
                            price=product.price,  # Price snapshot
                            quantity=item["quantity"],
                        )
                        product.stock -= item["quantity"]
                        product.save(update_fields=["stock"])

                    if order.user_id:
                        CustomerContact.objects.update_or_create(
                            user=order.user,
                            defaults={
                                "full_name": order.full_name,
                                "phone": order.phone,
                                "address": order.address,
                            },
                        )
                        if order.user.email != order.email:
                            order.user.email = order.email
                            order.user.save(update_fields=["email"])

                    if order.payment_method == Order.PaymentMethod.KHQR:
                        create_payment(order, form.cleaned_data["khqr_currency"])

                    cart.clear()
                    order_id = order.id

            except (ValueError, PaymentError) as err:
                messages.error(request, str(err))
                return redirect("store:cart_detail")
            order_ids = request.session.get("placed_order_ids", [])
            request.session["placed_order_ids"] = (order_ids + [order_id])[-20:]
            if new_user is not None:
                auth_login(request, new_user)
            if order.payment_method == Order.PaymentMethod.KHQR:
                return redirect("store:khqr_payment", order_id=order_id)
            return redirect("store:order_success", order_id=order_id)
    else:
        initial = {}
        if request.user.is_authenticated:
            contact = CustomerContact.objects.filter(user=request.user).first()
            last_order = None
            if contact is None:
                last_order = request.user.orders.order_by("-created_at", "-pk").first()
            initial = {
                "full_name": (
                    contact.full_name if contact else
                    last_order.full_name if last_order else
                    request.user.get_full_name() or request.user.username
                ),
                "email": last_order.email if last_order else request.user.email,
                "phone": contact.phone if contact else last_order.phone if last_order else "",
                "address": contact.address if contact else last_order.address if last_order else "",
            }
        form = OrderCreateForm(initial=initial)
        account_form = (
            None
            if request.user.is_authenticated
            else CheckoutAccountForm(prefix="account")
        )
        create_account = False

    return render(
        request,
        "store/checkout.html",
        {
            "cart": cart,
            "form": form,
            "account_form": account_form,
            "create_account_requested": create_account,
            "khqr_enabled": settings.KHQR_ENABLED,
        },
    )


def register(request):
    if request.user.is_authenticated:
        return redirect("store:product_list")

    form = RegistrationForm(
        request.POST if request.method == "POST" else None
    )
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            user = form.save()
            CustomerContact.objects.create(
                user=user,
                full_name=form.cleaned_data["full_name"],
                phone=form.cleaned_data["phone"],
                address=form.cleaned_data["address"],
            )
        auth_login(request, user)
        messages.success(request, "Your account has been created.")
        return redirect("store:product_list")
    return render(request, "registration/register.html", {"form": form})


def customer_order(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    if not (
        (request.user.is_authenticated and order.user_id == request.user.pk)
        or (order.user_id is None and order.id in request.session.get("placed_order_ids", []))
    ):
        raise Http404
    return order


@never_cache
@login_required(login_url="store:login")
def my_orders(request):
    orders = request.user.orders.prefetch_related("items").order_by("-created_at", "-pk")
    page = Paginator(orders, 20).get_page(request.GET.get("page"))
    return render(request, "store/my_orders.html", {"page_obj": page})


@require_POST
def confirm_delivery(request, order_id):
    order = customer_order(request, order_id)
    updated = Order.objects.filter(pk=order.pk, status=Order.Status.SHIPPED).update(
        status=Order.Status.DELIVERED, updated_at=timezone.now()
    )
    if updated:
        messages.success(request, "Thank you for confirming delivery.")
    else:
        order.refresh_from_db(fields=["status"])
        if order.status == Order.Status.DELIVERED:
            messages.info(request, "This order is already marked delivered.")
        else:
            messages.error(request, "Delivery can only be confirmed after the order is shipped.")
    return redirect("store:order_success", order_id=order.pk)


@never_cache
def order_success(request, order_id):
    order = customer_order(request, order_id)
    return render(request, "store/order_success.html", {"order": order})


@never_cache
def receipt(request, order_id):
    """Generate a premium receipt for printing."""
    order = customer_order(request, order_id)
    return render(request, "store/receipt.html", {"order": order})


@never_cache
def khqr_payment(request, order_id):
    order = customer_order(request, order_id)
    payment = get_object_or_404(KHQRPayment, order=order)
    if payment.status == KHQRPayment.Status.PAID:
        return redirect("store:order_success", order_id=order.pk)
    return render(request, "store/khqr_payment.html", {
        "order": order, "payment": payment, "merchant_name": merchant_name_from_payload(payment),
        "expired": timezone.now() >= payment.expires_at,
    })


def khqr_image(request, order_id):
    import io
    import qrcode
    from django.http import HttpResponse

    order = customer_order(request, order_id)
    payment = get_object_or_404(KHQRPayment, order=order)
    if (
        payment.status != KHQRPayment.Status.PENDING
        or order.status != Order.Status.PENDING
        or timezone.now() >= payment.expires_at
    ):
        raise Http404
    image = qrcode.make(payment.qr_payload)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    response = HttpResponse(buffer.getvalue(), content_type="image/png")
    response["Cache-Control"] = "no-store"
    return response


@require_POST
def khqr_check(request, order_id):
    order = customer_order(request, order_id)
    payment = get_object_or_404(KHQRPayment, order=order)
    if payment.status != KHQRPayment.Status.PENDING:
        return JsonResponse({"status": payment.status.lower()})
    try:
        status = verify_payment(payment)
    except PaymentError as error:
        return JsonResponse({"status": "unavailable", "message": str(error)}, status=503)
    return JsonResponse({"status": status})


@staff_member_required(login_url="admin:login")
@permission_required(("store.view_order", "store.change_order"), raise_exception=True)
@require_POST
def admin_khqr_check(request, order_id):
    order = get_object_or_404(Order, pk=order_id)
    payment = get_object_or_404(KHQRPayment, order=order)
    try:
        status = verify_payment(payment)
    except PaymentError as error:
        messages.error(request, str(error))
    else:
        messages.info(request, f"KHQR payment verification: {status}.")
    return redirect("store:admin_order_detail", order_id=order.pk)


@staff_member_required(login_url="admin:login")
def admin_dashboard(request):
    context = {
        "active_section": "dashboard",
        "product_count": None,
        "low_stock_count": None,
        "order_count": None,
        "pending_order_count": None,
        "recent_orders": [],
    }
    if request.user.has_perm("store.view_product"):
        context["product_count"] = Product.objects.count()
        context["low_stock_count"] = Product.objects.filter(
            is_active=True,
            stock__lt=5,
        ).count()
    if request.user.has_perm("store.view_order"):
        context["order_count"] = Order.objects.count()
        context["pending_order_count"] = Order.objects.filter(
            status=Order.Status.PENDING
        ).count()
        context["recent_orders"] = Order.objects.prefetch_related("items")[:5]
    return render(request, "store/management/dashboard.html", context)


@staff_member_required(login_url="admin:login")
@permission_required("store.view_product", raise_exception=True)
def admin_product_list(request):
    filters = ProductManagementFilterForm(request.GET)
    products = Product.objects.select_related("category").order_by("-updated_at", "name")
    if filters.is_valid():
        query = filters.cleaned_data["q"].strip()
        if query:
            products = products.filter(
                Q(name__icontains=query)
                | Q(description__icontains=query)
                | Q(slug__icontains=query)
                | Q(category__name__icontains=query)
            )
        category = filters.cleaned_data["category"]
        if category:
            products = products.filter(category=category)
        visibility = filters.cleaned_data["visibility"]
        if visibility == "active":
            products = products.filter(is_active=True)
        elif visibility == "archived":
            products = products.filter(is_active=False)

    product_count = products.count()
    page_obj = Paginator(products, 20).get_page(request.GET.get("page"))
    return render(
        request,
        "store/management/product_list.html",
        {
            "active_section": "products",
            "filters": filters,
            "page_obj": page_obj,
            "products": page_obj.object_list,
            "product_count": product_count,
        },
    )


@staff_member_required(login_url="admin:login")
@permission_required("store.add_product", raise_exception=True)
def admin_product_create(request):
    form = ProductManagementForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
    )
    if request.method == "POST" and form.is_valid():
        product = form.save()
        messages.success(request, f"{product.name} was added to the catalog.")
        return redirect("store:admin_product_list")
    return render(
        request,
        "store/management/product_form.html",
        {
            "active_section": "products",
            "form": form,
            "page_title": "Add product",
            "submit_label": "Create product",
        },
    )


@staff_member_required(login_url="admin:login")
@permission_required("store.change_product", raise_exception=True)
def admin_product_edit(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    form = ProductManagementForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
        instance=product,
    )
    if request.method == "POST" and form.is_valid():
        product = form.save()
        messages.success(request, f"{product.name} was updated.")
        return redirect("store:admin_product_list")
    return render(
        request,
        "store/management/product_form.html",
        {
            "active_section": "products",
            "form": form,
            "product": product,
            "page_title": f"Edit {product.name}",
            "submit_label": "Save changes",
        },
    )


@staff_member_required(login_url="admin:login")
@permission_required("store.change_product", raise_exception=True)
@require_POST
def admin_product_toggle_active(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    product.is_active = not product.is_active
    product.save(update_fields=["is_active", "updated_at"])
    action = "published" if product.is_active else "archived"
    messages.success(request, f"{product.name} was {action}.")
    return redirect("store:admin_product_list")


@staff_member_required(login_url="admin:login")
@permission_required("store.view_order", raise_exception=True)
def admin_order_list(request):
    filters = OrderManagementFilterForm(request.GET)
    orders = Order.objects.prefetch_related("items__product")
    if filters.is_valid():
        query = filters.cleaned_data["q"].strip()
        if query:
            search = (
                Q(full_name__icontains=query)
                | Q(email__icontains=query)
                | Q(phone__icontains=query)
            )
            if query.isdecimal():
                search |= Q(pk=int(query))
            orders = orders.filter(search)
        status = filters.cleaned_data["status"]
        if status:
            orders = orders.filter(status=status)

    order_count = orders.count()
    page_obj = Paginator(orders, 20).get_page(request.GET.get("page"))
    return render(
        request,
        "store/management/order_list.html",
        {
            "active_section": "orders",
            "filters": filters,
            "page_obj": page_obj,
            "orders": page_obj.object_list,
            "order_count": order_count,
        },
    )


@staff_member_required(login_url="admin:login")
@permission_required("store.view_order", raise_exception=True)
def admin_order_detail(request, order_id, status_form=None):
    order = get_object_or_404(
        Order.objects.prefetch_related("items__product"),
        pk=order_id,
    )
    if status_form is None:
        status_form = OrderStatusForm(instance=order)
    return render(
        request,
        "store/management/order_detail.html",
        {
            "active_section": "orders",
            "order": order,
            "status_form": status_form,
        },
    )


@staff_member_required(login_url="admin:login")
@permission_required(
    ("store.view_order", "store.change_order"),
    raise_exception=True,
)
@require_POST
def admin_order_status_update(request, order_id):
    with transaction.atomic():
        order = get_object_or_404(
            Order.objects.select_for_update().prefetch_related("items__product"),
            pk=order_id,
        )
        previous_status = order.status
        form = OrderStatusForm(request.POST, instance=order)
        if not form.is_valid():
            return admin_order_detail(request, order_id, status_form=form)

        new_status = form.cleaned_data["status"]
        if (
            new_status == Order.Status.CANCELLED
            and previous_status != Order.Status.CANCELLED
        ):
            for item in order.items.order_by("product_id"):
                product = Product.objects.select_for_update().get(
                    pk=item.product_id
                )
                product.stock += item.quantity
                product.save(update_fields=["stock", "updated_at"])

        order = form.save()

    if (
        order.status == Order.Status.CANCELLED
        and previous_status != Order.Status.CANCELLED
    ):
        messages.success(
            request,
            f"Order #{order.pk} was cancelled and its items were returned to stock.",
        )
    else:
        messages.success(request, f"Order #{order.pk} status was updated.")
    return redirect("store:admin_order_detail", order_id=order.pk)