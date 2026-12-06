
from rest_framework.routers import DefaultRouter
from .views import ClientViewSet, ClientJoinRequestViewSet

router = DefaultRouter()

router.register(
    'clients',
    ClientViewSet,
    basename='clients'
)

router.register(
    'join-requests',
    ClientJoinRequestViewSet,
    basename='join-requests'
)

urlpatterns = router.urls
