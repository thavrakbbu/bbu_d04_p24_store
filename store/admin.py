from django.contrib import admin
from .models import Category, Product, Order, OrderItem


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "slug"]
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["name", "category", "price", "stock", "is_active", "updated_at"]
    list_filter = ["is_active", "category", "created_at"]
    list_editable = ["price", "stock", "is_active"]
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ["name", "description"]


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    raw_id_fields = ["product"]
    extra = 0
    readonly_fields = ["price", "subtotal"]


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ["id", "full_name", "phone", "payment_method", "status", "total_cost", "created_at"]
    list_filter = ["status", "payment_method", "created_at"]
    search_fields = ["id", "full_name", "email", "phone"]
    inlines = [OrderItemInline]

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        if obj:
            fields.append("payment_method")
        if obj and obj.payment_method == Order.PaymentMethod.KHQR:
            fields.append("status")
        return fields

    def formfield_for_choice_field(self, db_field, request, **kwargs):
        if db_field.name == "payment_method":
            kwargs["choices"] = [
                choice for choice in Order.PaymentMethod.choices
                if choice[0] != Order.PaymentMethod.KHQR
            ]
        return super().formfield_for_choice_field(db_field, request, **kwargs)

    def get_inline_instances(self, request, obj=None):
        if obj and obj.payment_method == Order.PaymentMethod.KHQR:
            return []
        return super().get_inline_instances(request, obj)