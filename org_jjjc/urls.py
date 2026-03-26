"""simpleserver URL Configuration

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/3.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.contrib import admin
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import *


app_name = "org_jjjc"
urlpatterns = [
    # path('register/', UserViewSet.as_view(), name='token_register'),
    path("api/exposure/process/", ExposurePlatformProcessorAPIView.as_view(), name="exposure-process"),
    # path("api/introduction_text/", IntroductionTextAPIView.as_view(), name="introduction-text"),
    path('month_pie/', MonthPieChartView.as_view(), name='month-pie'),
    path('classification/', ClassificationChartView.as_view(), name='classification'),
    path('chat/', ChatAPIView.as_view(), name='chat'),
    
]
router = DefaultRouter()
router.register(r"org", OrgViewSet, basename='org')
router.register(r"information", InformationViewSet, basename='information')
# router.register(r"wordscore", viewset=WordScoreViewSet, basename='wordscore')

urlpatterns += router.urls
