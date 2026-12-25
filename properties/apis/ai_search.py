from rest_framework import serializers, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from properties.models.property import Property
from properties.serializers.property import PropertySerializer
from properties.services.ai_search import AISearchError, AISearchService


class AISearchInputSerializer(serializers.Serializer):
    query = serializers.CharField(min_length=3, max_length=200)


class AISearchViewSet(viewsets.ViewSet):
    """POST /ai-search/ with {"query": "peaceful 2 bhk in Baner under 25k"}"""

    permission_classes = [IsAuthenticated]  # protects your API quota

    def create(self, request):
        serializer = AISearchInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            filters, ignored, ranked, mode = AISearchService.hybrid_search(
                Property.objects.filter(is_available=True),
                serializer.validated_data["query"],
            )
        except AISearchError as exc:
            return Response({"success": False, "message": str(exc)}, status=exc.status_code)

        results = []
        for score, prop in ranked:
            item = dict(PropertySerializer(prop).data)
            item["match_score"] = None if score is None else round(score, 3)
            results.append(item)

        return Response(
            {
                "success": True,
                "mode": mode,
                "filters": filters.model_dump(exclude_none=True),
                "ignored_filters": ignored,
                "count": len(results),
                "results": results,
            }
        )