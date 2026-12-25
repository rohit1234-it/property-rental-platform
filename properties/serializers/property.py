from rest_framework import serializers
from properties.models.property import Property

class PropertySerializer(serializers.ModelSerializer):
    class Meta:
        model = Property
        exclude = ("embedding", "embedding_hash")
        read_only_fields = ("owner", "created_at", "updated_at")