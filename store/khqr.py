import hashlib
import json
import logging
import os
import subprocess
import uuid
from datetime import timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from django.conf import settings
from django.db import IntegrityError, connection, transaction
from django.db.models import Q
from django.utils import timezone

from .models import KHQRPayment, Order

logger = logging.getLogger(__name__)
API_HOSTS = {
    "api-bakong.nbc.gov.kh", "sit-api-bakong.nbc.gov.kh",
    "api-bakong.nbc.org.kh", "sit-api-bakong.nbc.org.kh",
}


class PaymentError(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def urlopen(request, timeout):
    return build_opener(NoRedirect()).open(request, timeout=timeout)


def api_settings():
    parsed = urlparse(settings.KHQR_API_BASE_URL)
    if (
        parsed.scheme != "https"
        or parsed.netloc not in API_HOSTS
        or parsed.path not in ("", "/")
        or parsed.params or parsed.query or parsed.fragment
    ):
        raise PaymentError("Configure an approved Bakong API base URL.")
    if not settings.KHQR_API_TOKEN:
        raise PaymentError("KHQR API token is not configured.")


def payment_settings(currency):
    if not settings.KHQR_ENABLED:
        raise PaymentError("KHQR payments are not enabled.")
    if connection.vendor == "sqlite" and not settings.KHQR_ALLOW_SQLITE_FOR_TESTING:
        raise PaymentError("KHQR requires a production database; SQLite is for testing only.")
    api_settings()
    if not all((settings.KHQR_ACCOUNT_ID, settings.KHQR_ACCOUNT_NAME, settings.KHQR_ACCOUNT_CITY)):
        raise PaymentError("KHQR account and API configuration is incomplete.")
    if currency == KHQRPayment.Currency.USD:
        return None
    if currency != KHQRPayment.Currency.KHR:
        raise PaymentError("Unsupported KHQR currency.")
    try:
        rate = Decimal(settings.KHQR_USD_TO_KHR_RATE)
        if not rate.is_finite() or rate <= 0 or rate >= Decimal("1000000000000") or rate.as_tuple().exponent < -4:
            raise ValueError
    except (InvalidOperation, ValueError):
        raise PaymentError("Configure a positive USD-to-KHR exchange rate with at most four decimals.")
    return rate


def create_payment(order, currency):
    rate = payment_settings(currency)
    if currency == KHQRPayment.Currency.KHR:
        amount = (order.total_cost * rate).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        amount_text = str(amount)
    else:
        amount = order.total_cost
        amount_text = format(amount, ".2f")
    if amount <= 0 or len(amount_text) > 13:
        raise PaymentError("The KHQR amount is outside the supported range.")
    expires_at = timezone.now() + timedelta(minutes=15)
    request = {
        "account": settings.KHQR_ACCOUNT_ID,
        "name": settings.KHQR_ACCOUNT_NAME,
        "city": settings.KHQR_ACCOUNT_CITY,
        "currency": currency,
        "amount": amount_text,
        "reference": uuid.uuid4().hex[:20],
        "expires_at_ms": int(expires_at.timestamp() * 1000),
    }
    try:
        result = subprocess.run(
            [settings.KHQR_NODE_EXECUTABLE, str(settings.BASE_DIR / "store" / "generate_khqr.js")],
            input=json.dumps(request), text=True, capture_output=True, timeout=10, check=True,
            env={"PATH": os.environ.get("PATH", os.defpath)},
        )
        data = json.loads(result.stdout)
        qr = data["qr"]
        md5 = data["md5"]
        if not isinstance(qr, str) or not isinstance(md5, str) or hashlib.md5(qr.encode()).hexdigest() != md5:
            raise ValueError("Invalid QR generation result")
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        logger.exception("KHQR generation failed for order %s", order.pk)
        raise PaymentError("Unable to generate a payment QR. Please try again later.")
    return KHQRPayment.objects.create(
        order=order, currency=currency,
        amount_khr=int(amount) if currency == KHQRPayment.Currency.KHR else None,
        amount_usd=amount if currency == KHQRPayment.Currency.USD else None,
        exchange_rate=rate,
        recipient=settings.KHQR_ACCOUNT_ID, qr_payload=qr, qr_md5=md5,
        expires_at=expires_at,
    )


def merchant_name_from_payload(payment):
    try:
        # The JavaScript SDK counts TLV lengths in UTF-16 code units.
        payload = payment.qr_payload.encode("utf-16-le")
        offset = 0
        while offset < len(payload):
            header = payload[offset:offset + 8].decode("utf-16-le")
            if len(header) != 4 or not header.isascii() or not header.isdigit():
                raise ValueError("Invalid KHQR field header")
            offset += 8
            end = offset + int(header[2:]) * 2
            if end > len(payload):
                raise ValueError("Truncated KHQR field")
            if header[:2] == "59":
                name = payload[offset:end].decode("utf-16-le")
                if not name:
                    raise ValueError("Empty KHQR merchant name")
                return name
            offset = end
        raise ValueError("Missing KHQR merchant name")
    except (UnicodeError, ValueError):
        logger.warning("Cannot read the merchant name for KHQR payment %s", payment.pk)
        return None


def verify_payment(payment):
    if payment.status == KHQRPayment.Status.PAID:
        return "paid"
    if payment.status == KHQRPayment.Status.REVIEW:
        return "review"
    api_settings()
    now = timezone.now()
    claimed = KHQRPayment.objects.filter(pk=payment.pk).filter(
        Q(last_checked_at__isnull=True) | Q(last_checked_at__lte=now - timedelta(seconds=5))
    ).update(last_checked_at=now)
    if not claimed:
        raise PaymentError("Please wait a few seconds before checking again.")
    request = Request(
        settings.KHQR_API_BASE_URL.rstrip("/") + "/v1/check_transaction_by_md5",
        data=json.dumps({"md5": payment.qr_md5}).encode(),
        headers={"Authorization": f"Bearer {settings.KHQR_API_TOKEN}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=8) as response:
            data = json.loads(response.read(65537), parse_float=Decimal)
        if not isinstance(data, dict):
            raise ValueError("Invalid API response")
    except (HTTPError, URLError, TimeoutError, OSError, ValueError):
        logger.warning("Bakong status request failed for payment %s", payment.pk)
        raise PaymentError("Payment status is temporarily unavailable; please check again.")

    if data.get("responseCode") == 1 and data.get("errorCode") == 1:
        return "pending"
    if data.get("responseCode") != 0 or not isinstance(data.get("data"), dict):
        raise PaymentError("Bakong could not confirm the payment; please check again.")
    details = data["data"]
    transaction_hash = details.get("hash")
    if not isinstance(transaction_hash, str) or not transaction_hash or len(transaction_hash) > 128:
        raise PaymentError("Bakong returned incomplete payment details; contact the store.")
    try:
        amount = Decimal(str(details["amount"]))
    except (KeyError, InvalidOperation, ValueError):
        raise PaymentError("Bakong returned an invalid payment amount; contact the store.")
    mismatch = (
        details.get("toAccountId") != payment.recipient
        or details.get("currency") != payment.currency
        or not amount.is_finite()
        or amount != payment.amount
    )
    try:
        with transaction.atomic():
            order = Order.objects.select_for_update().get(pk=payment.order_id)
            current = KHQRPayment.objects.select_for_update().get(pk=payment.pk)
            if current.status == KHQRPayment.Status.PAID:
                return "paid"
            if current.status == KHQRPayment.Status.REVIEW:
                return "review"
            current.transaction_hash = transaction_hash
            if mismatch or order.status != Order.Status.PENDING:
                current.status = KHQRPayment.Status.REVIEW
                current.review_reason = (
                    "Recipient, amount, or currency mismatch." if mismatch
                    else "Payment received after the order status changed; review and refund if needed."
                )
                current.save(update_fields=["transaction_hash", "status", "review_reason"])
                return "review"
            current.status = KHQRPayment.Status.PAID
            current.save(update_fields=["transaction_hash", "status"])
            order.status = Order.Status.PAID
            order.save(update_fields=["status", "updated_at"])
            return "paid"
    except IntegrityError:
        if not KHQRPayment.objects.filter(transaction_hash=transaction_hash).exclude(pk=payment.pk).exists():
            logger.exception("Could not save Bakong verification for payment %s", payment.pk)
            raise PaymentError("Payment status could not be saved; contact the store.")
        logger.error("Duplicate Bakong transaction for payment %s", payment.pk)
        KHQRPayment.objects.filter(pk=payment.pk, status=KHQRPayment.Status.PENDING).update(
            status=KHQRPayment.Status.REVIEW,
            review_reason="Transaction was already recorded for another payment.",
        )
        return "review"
