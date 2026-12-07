from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from .models import Resource

# Thứ tự nhóm trên trang: phòng trước, rồi thiết bị, rồi xe.
GROUP_ORDER = [Resource.Type.ROOM, Resource.Type.EQUIPMENT, Resource.Type.VEHICLE]


@login_required
def resource_list(request):
    """Danh sách tài nguyên đang nhận đặt, chia nhóm theo loại; từ đây vào lịch tuần của từng tài nguyên."""
    resources = list(Resource.objects.filter(is_active=True).prefetch_related("opening_hours"))
    groups = []
    for kind in GROUP_ORDER:
        items = [r for r in resources if r.type == kind]
        if items:
            groups.append({"label": kind.label, "items": items})
    return render(request, "resources/list.html", {"resources": resources, "groups": groups})
