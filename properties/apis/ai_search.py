from rest_framework import serializers, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from properties.models.property import Property
from properties.serializers.property import PropertySerializer  # check the class name in your file
from properties.services.ai_search import AISearchError, AISearchService


class AISearchInputSerializer(serializers.Serializer):
    query = serializers.CharField(min_length=3, max_length=200)


class AISearchViewSet(viewsets.ViewSet):
    """POST /ai-search/ with {"query": "2 bhk in Baner under 25k"}"""

    permission_classes = [IsAuthenticated]  # protects your API quota

    def create(self, request):
        serializer = AISearchInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            filters, ignored, queryset = AISearchService.search(
                Property.objects.filter(is_available=True),
                serializer.validated_data["query"],
            )
        except AISearchError as exc:
            return Response({"success": False, "message": str(exc)}, status=exc.status_code)

        return Response(
            {
                "success": True,
                "filters": filters.model_dump(exclude_none=True),
                "ignored_filters": ignored,
                "count": queryset.count(),
                "results": PropertySerializer(queryset[:20], many=True, context={"request": request}).data,
            }
        )