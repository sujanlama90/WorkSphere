from rest_framework.routers import DefaultRouter
from .views import ProjectViewSet,ProjectRequestViewSet
from .deliverables import ProjectDeliverableViewSet

router = DefaultRouter()
router.register('requests',ProjectRequestViewSet,basename='project-requests')
router.register('deliverables', ProjectDeliverableViewSet, basename='project-deliverables')
router.register('', ProjectViewSet, basename='projects')

urlpatterns = router.urls