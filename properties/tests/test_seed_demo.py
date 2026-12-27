from django.core.management import call_command

from properties.models.property import Property


def test_seed_demo_properties_creates_once(db, builder):
    call_command("seed_demo_properties")
    first = Property.objects.count()
    assert first > 0

    call_command("seed_demo_properties")
    assert Property.objects.count() == first