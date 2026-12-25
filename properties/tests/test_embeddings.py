from types import SimpleNamespace

from properties.services.embeddings import property_to_text


def make_property(**overrides):
    data = dict(
        property_name="Sunny flat",
        bedrooms=2,
        bathrooms=1,
        property_type="flat",
        address="Baner, Pune",
        city="Pune",
        state="Maharashtra",
        description="Quiet and green, near a park.",
        rent=22000,
        deposit=10000,
    )
    data.update(overrides)
    return SimpleNamespace(**data)


def test_property_text_contains_meaning_fields():
    text = property_to_text(make_property())
    assert "Baner" in text
    assert "2 bedroom flat" in text
    assert "Quiet and green" in text


def test_property_text_excludes_numbers_filters_handle():
    text = property_to_text(make_property())
    assert "22000" not in text
    assert "10000" not in text


def test_property_text_skips_empty_description():
    text = property_to_text(make_property(description=""))
    assert text.endswith("Maharashtra.")