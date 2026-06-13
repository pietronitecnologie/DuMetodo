from django.contrib import admin
from django.urls import path, include
from django.contrib.auth import views as auth_views 
from Permission import views as permission_views
from django.contrib.staticfiles.urls import staticfiles_urlpatterns
from django.conf.urls.static import static
from django.conf import settings

urlpatterns = [
    path('login/', auth_views.LoginView.as_view(template_name='registration/login.html'), name='login'),
    path('logout/REPORTS', auth_views.LogoutView.as_view(template_name='registration/logoutREPORTS.html'), name='logout'),
    path('logout/PLAN', auth_views.LogoutView.as_view(template_name='registration/logoutPLAN.html'), name='logout'),
    path('logout/TIMBRATURA', auth_views.LogoutView.as_view(template_name='registration/logoutTIMBRATURA.html'), name='logout'),
    path('logout/PRODUZIONE', auth_views.LogoutView.as_view(template_name='registration/logoutPRODUZIONE.html'), name='logout'),

    path('accounts/', include('django.contrib.auth.urls')),
    path('PLAN/', include("Plan.urls")),
    path('REPORTS/', include("Reports.urls")),
    path('PERMISSION/', include("Permission.urls")),
    path('TIMBRATURA/', include("Timbratura.urls")),
    path('PRODUZIONE/', include("Prod.urls")),
    path('TICKETS/', include("Tickets.urls")),
    path('', permission_views.home , name="home"),
    path('admin/', admin.site.urls),
]

urlpatterns += staticfiles_urlpatterns()
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)