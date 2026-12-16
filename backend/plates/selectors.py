from django.db.models import F, Q, Value
from django.db.models.functions import Replace
from django.shortcuts import get_object_or_404

from .models import PlateScan

ORDERINGS = {
    "newest": ["-created_at"],
    "oldest": ["created_at"],
    
}


def scan_list(
    *,
    search=None,
    corrected=None,
    
    date_from=None,
    date_to=None,
    ordering="newest",
):
    qs = PlateScan.objects.all()

    if search:
        # "RAB123C" should find "RAB 123 C", so compare with spaces removed
        compact = search.replace(" ", "").upper()
        qs = qs.annotate(
            plate_compact=Replace("plate_number", Value(" "), Value("")),
            raw_compact=Replace("raw_text", Value(" "), Value("")),
        ).filter(Q(plate_compact__icontains=compact) | Q(raw_compact__icontains=compact))

    if corrected is not None:
        qs = qs.filter(is_corrected=corrected)    
    if date_from:
        qs = qs.filter(created_at__date__gte=date_from)
    if date_to:
        qs = qs.filter(created_at__date__lte=date_to)

    return qs.order_by(*ORDERINGS[ordering])


def scan_get(*, scan_id: int) -> PlateScan:
    return get_object_or_404(PlateScan, pk=scan_id)

