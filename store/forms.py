from django import forms
from django.conf import settings
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import ValidationError
from django.utils.text import slugify
from .models import Category, KHQRPayment, Order, Product


class RegistrationForm(UserCreationForm):
    full_name = forms.CharField(max_length=150)
    email = forms.EmailField(
        widget=forms.EmailInput(
            attrs={
                "autocomplete": "email",
                "class": "w-full rounded-lg border border-border-hairline bg-white px-3 py-2 text-sm",
            }
        )
    )
    phone = forms.CharField(max_length=30)
    address = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}))

    class Meta(UserCreationForm.Meta):
        fields = ("username", "full_name", "email", "phone", "address")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in ("full_name", "phone", "address"):
            self.fields[field_name].widget.attrs["class"] = (
                "w-full rounded-lg border border-border-hairline bg-white px-3 py-2 text-sm"
            )
        self.fields["full_name"].widget.attrs["autocomplete"] = "name"
        self.fields["phone"].widget.attrs["autocomplete"] = "tel"
        self.fields["address"].widget.attrs["autocomplete"] = "street-address"
        self.fields["username"].widget.attrs.update(
            {
                "autocomplete": "username",
                "class": "w-full rounded-lg border border-border-hairline bg-white px-3 py-2 text-sm",
            }
        )
        self.fields["password1"].widget.attrs.update(
            {
                "autocomplete": "new-password",
                "class": "w-full rounded-lg border border-border-hairline bg-white px-3 py-2 text-sm",
            }
        )
        self.fields["password2"].widget.attrs.update(
            {
                "autocomplete": "new-password",
                "class": "w-full rounded-lg border border-border-hairline bg-white px-3 py-2 text-sm",
            }
        )

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        if commit:
            user.save()
        return user


class CheckoutAccountForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        fields = ("username",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs.update(
            {
                "autocomplete": "username",
                "class": "w-full rounded-lg border border-border-hairline bg-white px-3 py-2 text-sm",
            }
        )
        self.fields["password1"].widget.attrs.update(
            {
                "autocomplete": "new-password",
                "class": "w-full rounded-lg border border-border-hairline bg-white px-3 py-2 text-sm",
            }
        )
        self.fields["password2"].widget.attrs.update(
            {
                "autocomplete": "new-password",
                "class": "w-full rounded-lg border border-border-hairline bg-white px-3 py-2 text-sm",
            }
        )


class CatalogFilterForm(forms.Form):
    availability = forms.ChoiceField(
        choices=[
            ("all", "All products"),
            ("in_stock", "In stock only"),
        ],
        required=False,
        label="Availability",
        widget=forms.Select(
            attrs={
                "class": "mt-1 h-10 w-full rounded-lg border border-border-hairline bg-surface-canvas px-3 text-sm text-text-primary focus:border-primary-container focus:outline-none focus:ring-2 focus:ring-primary-container/20"
            }
        ),
    )
    price_max = forms.DecimalField(
        required=False,
        min_value=0,
        max_digits=12,
        decimal_places=2,
        label="Maximum price",
    )
    sort = forms.ChoiceField(
        choices=[
            ("featured", "Featured"),
            ("price-asc", "Price: low to high"),
            ("price-desc", "Price: high to low"),
            ("stock-desc", "Available stock"),
        ],
        required=False,
        label="Sort by",
        widget=forms.Select(
            attrs={
                "class": "h-10 w-full rounded-lg border border-border-hairline bg-surface-subtle px-3 text-sm text-text-primary focus:border-primary-container focus:outline-none focus:ring-2 focus:ring-primary-container/20"
            }
        ),
    )


class OrderCreateForm(forms.ModelForm):
    khqr_currency = forms.ChoiceField(
        choices=KHQRPayment.Currency.choices,
        required=False,
        initial=KHQRPayment.Currency.KHR,
        label="KHQR currency",
        widget=forms.RadioSelect(),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not settings.KHQR_ENABLED:
            self.fields.pop("khqr_currency")
            self.fields["payment_method"].choices = [
                choice for choice in Order.PaymentMethod.choices
                if choice[0] != Order.PaymentMethod.KHQR
            ]

    def clean(self):
        cleaned_data = super().clean()
        if (
            cleaned_data.get("payment_method") == Order.PaymentMethod.KHQR
            and not cleaned_data.get("khqr_currency")
            and "khqr_currency" not in self.errors
        ):
            self.add_error("khqr_currency", "Choose a currency for KHQR payment.")
        return cleaned_data

    class Meta:
        model = Order
        fields = ["full_name", "email", "phone", "address", "payment_method"]
        widgets = {
            "full_name": forms.TextInput(attrs={"class": "w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"}),
            "email": forms.EmailInput(attrs={"class": "w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"}),
            "phone": forms.TextInput(attrs={"class": "w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"}),
            "address": forms.Textarea(attrs={"rows": 3, "class": "w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"}),
            "payment_method": forms.RadioSelect(),
        }


class ProductManagementForm(forms.ModelForm):
    slug = forms.SlugField(required=False)
    price = forms.DecimalField(
        min_value=0.01,
        max_digits=10,
        decimal_places=2,
        widget=forms.NumberInput(
            attrs={
                "class": "w-full rounded-lg border border-border-hairline bg-white px-3 py-2 text-sm",
                "step": "0.01",
            }
        ),
    )

    class Meta:
        model = Product
        fields = [
            "name",
            "slug",
            "category",
            "description",
            "price",
            "stock",
            "image",
            "is_active",
        ]
        widgets = {
            "name": forms.TextInput(
                attrs={
                    "class": "w-full rounded-lg border border-border-hairline bg-white px-3 py-2 text-sm"
                }
            ),
            "category": forms.Select(
                attrs={
                    "class": "w-full rounded-lg border border-border-hairline bg-white px-3 py-2 text-sm"
                }
            ),
            "description": forms.Textarea(
                attrs={
                    "rows": 5,
                    "class": "w-full rounded-lg border border-border-hairline bg-white px-3 py-2 text-sm",
                }
            ),
            "stock": forms.NumberInput(
                attrs={
                    "min": "0",
                    "class": "w-full rounded-lg border border-border-hairline bg-white px-3 py-2 text-sm",
                }
            ),
            "image": forms.ClearableFileInput(
                attrs={
                    "class": "block w-full text-sm text-text-muted file:mr-3 file:rounded-md file:border-0 file:bg-surface-subtle file:px-3 file:py-2"
                }
            ),
            "is_active": forms.CheckboxInput(
                attrs={"class": "h-4 w-4 rounded border-border-hairline text-primary"}
            ),
        }

    def clean_slug(self):
        slug = self.cleaned_data.get("slug") or slugify(
            self.cleaned_data.get("name", "")
        )
        if not slug:
            raise ValidationError("Enter a product name that can form a URL slug.")
        return slug


class ProductManagementFilterForm(forms.Form):
    q = forms.CharField(
        required=False,
        label="Search",
        widget=forms.SearchInput(
            attrs={
                "placeholder": "Search name or description",
                "class": "h-10 w-full rounded-lg border border-border-hairline bg-white px-3 text-sm",
            }
        ),
    )
    category = forms.ModelChoiceField(
        queryset=Category.objects.order_by("name"),
        required=False,
        empty_label="All categories",
        widget=forms.Select(
            attrs={
                "class": "h-10 w-full rounded-lg border border-border-hairline bg-white px-3 text-sm"
            }
        ),
    )
    visibility = forms.ChoiceField(
        required=False,
        choices=[
            ("", "All products"),
            ("active", "Published"),
            ("archived", "Archived"),
        ],
        widget=forms.Select(
            attrs={
                "class": "h-10 w-full rounded-lg border border-border-hairline bg-white px-3 text-sm"
            }
        ),
    )


class OrderManagementFilterForm(forms.Form):
    q = forms.CharField(
        required=False,
        label="Search",
        widget=forms.SearchInput(
            attrs={
                "placeholder": "Search order, customer, email, or phone",
                "class": "h-10 w-full rounded-lg border border-border-hairline bg-white px-3 text-sm",
            }
        ),
    )
    status = forms.ChoiceField(
        required=False,
        choices=[("", "All statuses"), *Order.Status.choices],
        widget=forms.Select(
            attrs={
                "class": "h-10 w-full rounded-lg border border-border-hairline bg-white px-3 text-sm"
            }
        ),
    )


class OrderStatusForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = ["status"]
        widgets = {
            "status": forms.Select(
                attrs={
                    "class": "h-10 rounded-lg border border-border-hairline bg-white px-3 text-sm"
                }
            )
        }

    def clean_status(self):
        new_status = self.cleaned_data["status"]
        current_status = self.instance.status
        if (
            self.instance.payment_method == Order.PaymentMethod.KHQR
            and new_status == Order.Status.PENDING
            and KHQRPayment.objects.filter(
                order=self.instance, status=KHQRPayment.Status.PAID
            ).exists()
        ):
            raise ValidationError("A verified KHQR payment cannot be changed back to pending.")
        if (
            self.instance.payment_method == Order.PaymentMethod.KHQR
            and new_status in (Order.Status.PAID, Order.Status.SHIPPED, Order.Status.DELIVERED)
            and not KHQRPayment.objects.filter(
                order=self.instance, status=KHQRPayment.Status.PAID
            ).exists()
        ):
            raise ValidationError("KHQR payment must be verified before fulfillment.")
        if current_status == Order.Status.CANCELLED and new_status != current_status:
            raise ValidationError("Cancelled orders cannot be reopened.")
        if (
            new_status == Order.Status.CANCELLED
            and current_status
            not in (Order.Status.PENDING, Order.Status.PAID)
        ):
            raise ValidationError(
                "Only pending or paid orders can be cancelled and returned to stock."
            )
        return new_status