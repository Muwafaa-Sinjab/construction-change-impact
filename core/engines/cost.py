"""
محرك التكلفة (Cost engine) - SCRUM-10 / US-03

يحسب:
  1) تكلفة كل نشاط = مجموع (الوحدات × المدة × السعر اليومي) + تكلفة المواد
  2) BAC = مجموع تكلفة كل الأنشطة
  3) تكلفة التأخير = عدد أيام التأخير × المصاريف اليومية

مهم: هذا الملف لا يغيّر الـ snapshot أبداً، فقط يقرأ منه.
"""


def compute_costs(snapshot):
    """يرجع تكلفة كل نشاط + الـ BAC الكلي."""

    # نسوي قاموس سريع: رقم المورد -> سعره اليومي
    # مثال: {"R1": 1200, "R2": 1800, ...}
    daily_rates = {}
    for resource in snapshot["resources"]:
        daily_rates[resource["id"]] = resource["daily_rate"]

    activities_result = {}  # هنا نحط نتيجة كل نشاط
    bac = 0.0               # المجموع الكلي للمشروع

    for activity in snapshot["activities"]:
        duration = activity["duration"]

        # تكلفة العمال والمعدات لهذا النشاط
        labour_equipment = 0.0
        for assignment in activity["assignments"]:
            resource_id = assignment["resource_id"]
            if resource_id not in daily_rates:
                raise ValueError(
                    f"Activity {activity['id']} uses unknown resource {resource_id}"
                )
            # الوحدات × المدة × السعر اليومي
            labour_equipment += assignment["units"] * duration * daily_rates[resource_id]

        material = float(activity["material_cost"])
        total = labour_equipment + material

        activities_result[activity["id"]] = {
            "labour_equipment": float(labour_equipment),
            "material": material,
            "total": float(total),
        }
        bac += total

    return {"activities": activities_result, "bac": float(bac)}


def delay_cost(finish_before, finish_after, daily_overhead):
    """تكلفة التأخير. إذا ما فيه تأخير (أو فيه تبكير) تكون صفر."""
    delay_days = max(0, finish_after - finish_before)
    return float(delay_days * daily_overhead)