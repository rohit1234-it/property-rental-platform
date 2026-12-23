from properties.apis.property import PropertyViewSet
from rest_framework.routers import DefaultRouter
from properties.apis.ai_search import AISearchViewSet  # EDIT path if different

r=DefaultRouter()
r.register('property',PropertyViewSet,basename='property')
r.register('ai-search',AISearchViewSet,basename='ai-search')
urlpatterns =r.urls
