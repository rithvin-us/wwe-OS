from __future__ import annotations

from datetime import date

from rest_framework import serializers

from purchase.backend.models import PurchaseBill, Vendor


class IngestBillSerializer(serializers.Serializer):
    """What an ingestion channel (Telegram bot, WhatsApp, email, web upload) posts."""

    seller_name = serializers.CharField(
        max_length=200, required=False, default="Pending OCR Processing"
    )
    purchase_date = serializers.DateField(required=False, default=date.today)
    total_rate = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=0, required=False, default=0.00
    )
    currency = serializers.CharField(max_length=3, min_length=3, required=False, default="INR")
    telegram_user_id = serializers.IntegerField(required=False, allow_null=True)
    telegram_username = serializers.CharField(
        max_length=150, required=False, allow_blank=True, default=""
    )
    document_url = serializers.URLField(
        max_length=500, required=False, allow_blank=True, default=""
    )
    external_ref = serializers.CharField(
        max_length=128,
        required=False,
        allow_blank=True,
        default="",
        help_text="Stable source-document id (e.g. Telegram file_unique_id) used for dedupe.",
    )
    gst_number = serializers.CharField(max_length=50, required=False, allow_blank=True, default="")
    invoice_number = serializers.CharField(
        max_length=100, required=False, allow_blank=True, default=""
    )
    tax_amount = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=0, required=False, default=0.00
    )
    cgst = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=0, required=False, default=0.00
    )
    sgst = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=0, required=False, default=0.00
    )
    igst = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=0, required=False, default=0.00
    )
    items = serializers.ListField(child=serializers.DictField(), required=False, default=list)
    due_date = serializers.DateField(required=False, allow_null=True)
    source_channel = serializers.CharField(max_length=50, required=False, default="telegram")
    caption = serializers.CharField(required=False, allow_blank=True, default="")
    document_base64 = serializers.CharField(required=False, allow_blank=True, default="")
    tags = serializers.ListField(
        child=serializers.CharField(max_length=50), required=False, default=list
    )

    def validate_currency(self, value: str) -> str:
        return value.upper()

    def validate_document_url(self, value: str) -> str:
        if not value:
            return value
        if not value.lower().startswith("https://") and not value.lower().startswith("http://"):
            raise serializers.ValidationError("Document URL must use http or https.")
        return value

    def validate_purchase_date(self, value: date) -> date:
        if value > date.today():
            raise serializers.ValidationError("Purchase date cannot be in the future.")
        return value


class VendorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Vendor
        fields = ("id", "name", "is_active", "gst_number")
        read_only_fields = ("id",)
        extra_kwargs = {"name": {"allow_blank": False}}


class PurchaseBillListSerializer(serializers.ListSerializer):
    """Loads the tags of every bill in the list with one query, instead of one
    query per bill."""

    def to_representation(self, data):
        from tagging.services import TagService

        bills = list(data.all() if hasattr(data, "all") else data)
        ids_by_tenant: dict = {}
        for bill in bills:
            ids_by_tenant.setdefault(bill.tenant_id, []).append(bill.id)
        tags_by_id: dict = {}
        try:
            for tenant_id, ids in ids_by_tenant.items():
                tags_by_id.update(
                    TagService().tags_for_objects(
                        tenant=tenant_id,
                        module="purchase",
                        object_type="PurchaseBill",
                        object_ids=ids,
                    )
                )
        except Exception:
            tags_by_id = {}
        self.child._tags_by_id = tags_by_id
        try:
            return super().to_representation(bills)
        finally:
            del self.child._tags_by_id


class PurchaseBillSerializer(serializers.ModelSerializer):
    vendor = VendorSerializer(read_only=True)
    tags = serializers.SerializerMethodField()

    class Meta:
        model = PurchaseBill
        fields = (
            "id",
            "vendor",
            "seller_name",
            "purchase_date",
            "due_date",
            "invoice_number",
            "invoice_date",
            "gst_number",
            "total_rate",
            "currency",
            "items",
            "total_quantity",
            "tax_amount",
            "cgst",
            "sgst",
            "igst",
            "itc_eligible",
            "payment_method",
            "payment_reference",
            "confidence_score",
            "document_url",
            "storage_key",
            "source_channel",
            "telegram_user_id",
            "telegram_username",
            "is_duplicate",
            "status",
            "verification",
            "field_regions",
            "approval_status",
            "approved_by_label",
            "approved_at",
            "approval_note",
            "payment_status",
            "paid_at",
            "tags",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields
        list_serializer_class = PurchaseBillListSerializer

    def get_tags(self, obj: PurchaseBill) -> list[dict]:
        try:
            from tagging.services import TagService

            # A list loads every bill's tags in one query first
            # (PurchaseBillListSerializer); a single bill looks up its own.
            batch = getattr(self, "_tags_by_id", None)
            if batch is not None:
                tags = batch.get(str(obj.id), [])
            else:
                tags = TagService().tags_for_object(
                    tenant=obj.tenant,
                    module="purchase",
                    object_type="PurchaseBill",
                    object_id=str(obj.id),
                )
            return [{"id": str(t.id), "name": t.name, "color": t.color} for t in tags]
        except Exception:
            return []


class UpdatePurchaseBillSerializer(serializers.Serializer):
    seller_name = serializers.CharField(max_length=200, required=False)
    vendor_name = serializers.CharField(max_length=200, required=False, allow_blank=True)
    invoice_number = serializers.CharField(max_length=100, required=False, allow_blank=True)
    invoice_date = serializers.DateField(required=False, allow_null=True)
    purchase_date = serializers.DateField(required=False)
    due_date = serializers.DateField(required=False, allow_null=True)
    total_rate = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    tax_amount = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    cgst = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    sgst = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    igst = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    itc_eligible = serializers.BooleanField(required=False)
    items = serializers.ListField(child=serializers.DictField(), required=False)
    currency = serializers.CharField(max_length=3, required=False)
    gst_number = serializers.CharField(max_length=50, required=False, allow_blank=True)
    payment_method = serializers.CharField(max_length=50, required=False, allow_blank=True)


class BillApprovalDecisionSerializer(serializers.Serializer):
    note = serializers.CharField(required=False, allow_blank=True, default="", max_length=500)


class MarkPaidSerializer(serializers.Serializer):
    payment_reference = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=120
    )
