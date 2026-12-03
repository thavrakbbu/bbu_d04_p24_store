from django.urls import path
from django.contrib.auth.views import LoginView, LogoutView
from . import views

app_name = "store"

urlpatterns = [
    path("", views.product_list, name="product_list"),
    path("category/<slug:category_slug>/", views.product_list, name="product_list_by_category"),
    path("product/<slug:slug>/", views.product_detail, name="product_detail"),
    path("cart/", views.cart_detail, name="cart_detail"),
    path("cart/add/<int:product_id>/", views.cart_add, name="cart_add"),
    path("cart/remove/<int:product_id>/", views.cart_remove, name="cart_remove"),
    path("cart/clear/", views.cart_clear, name="cart_clear"),
    path(
        "accounts/login/",
        LoginView.as_view(template_name="registration/login.html"),
        name="login",
    ),
    path("accounts/logout/", LogoutView.as_view(), name="logout"),
    path("accounts/register/", views.register, name="register"),
    path("accounts/orders/", views.my_orders, name="my_orders"),
    path("checkout/", views.checkout, name="checkout"),
    path("order/success/<int:order_id>/", views.order_success, name="order_success"),
    path("order/<int:order_id>/receipt/", views.receipt, name="receipt"),
    path("order/<int:order_id>/confirm-delivery/", views.confirm_delivery, name="confirm_delivery"),
    path("order/<int:order_id>/payment/", views.khqr_payment, name="khqr_payment"),
    path("order/<int:order_id>/payment/qr.png", views.khqr_image, name="khqr_image"),
    path("order/<int:order_id>/payment/check/", views.khqr_check, name="khqr_check"),
    path("manage/", views.admin_dashboard, name="admin_dashboard"),
    path("manage/products/", views.admin_product_list, name="admin_product_list"),
    path("manage/products/add/", views.admin_product_create, name="admin_product_create"),
    path(
        "manage/products/<int:product_id>/edit/",
        views.admin_product_edit,
        name="admin_product_edit",
    ),
    path(
        "manage/products/<int:product_id>/visibility/",
        views.admin_product_toggle_active,
        name="admin_product_toggle_active",
    ),
    path("manage/orders/", views.admin_order_list, name="admin_order_list"),
    path(
        "manage/orders/<int:order_id>/",
        views.admin_order_detail,
        name="admin_order_detail",
    ),
    path(
        "manage/orders/<int:order_id>/status/",
        views.admin_order_status_update,
        name="admin_order_status_update",
    ),
    path(
        "manage/orders/<int:order_id>/check-payment/",
        views.admin_khqr_check,
        name="admin_khqr_check",
    ),
]