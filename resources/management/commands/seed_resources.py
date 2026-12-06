"""Tạo tài nguyên mẫu và giờ mở cửa (NFR-06). Dữ liệu giả, chạy lại nhiều lần vẫn an toàn.

    python manage.py seed_resources

Nên chạy `seed_users` trước để người duyệt mẫu `duyet1` được gán phụ trách các tài nguyên cần duyệt.
"""

from datetime import time

from django.core.management.base import BaseCommand

from accounts.models import User
from resources.models import OpeningHours, Resource

# (tên, loại, sức chứa, vị trí, cần duyệt)
SAMPLE_RESOURCES = [
    ("Phòng họp A", Resource.Type.ROOM, 10, "Tầng 2", True),
    ("Phòng họp B", Resource.Type.ROOM, 6, "Tầng 2", True),
    ("Phòng đào tạo", Resource.Type.ROOM, 30, "Tầng 3", True),
    ("Máy chiếu di động", Resource.Type.EQUIPMENT, None, "Kho tầng 1", False),
    ("Xe 7 chỗ", Resource.Type.VEHICLE, 7, "Bãi xe", True),
]

OPEN, CLOSE = time(8, 0), time(18, 0)  # BR-04: 08:00–18:00
WEEKDAYS = range(0, 5)  # thứ Hai đến thứ Sáu


class Command(BaseCommand):
    help = "Tạo hoặc cập nhật tài nguyên mẫu, giờ mở cửa thứ Hai–thứ Sáu 08:00–18:00."

    def handle(self, *args, **options):
        approver = User.objects.filter(username="duyet1").first()
        for name, kind, capacity, location, requires_approval in SAMPLE_RESOURCES:
            resource, created = Resource.objects.update_or_create(
                name=name,
                defaults={
                    "type": kind,
                    "capacity": capacity,
                    "location": location,
                    "requires_approval": requires_approval,
                    "is_active": True,
                },
            )
            for weekday in WEEKDAYS:
                OpeningHours.objects.update_or_create(
                    resource=resource, weekday=weekday, defaults={"open_time": OPEN, "close_time": CLOSE}
                )
            if approver and requires_approval:
                resource.approvers.add(approver)
            self.stdout.write(f"{'Đã tạo' if created else 'Đã cập nhật'}: {name}")
        if approver is None:
            self.stdout.write("Lưu ý: chưa có người dùng 'duyet1', hãy chạy seed_users rồi chạy lại để gán người duyệt.")
