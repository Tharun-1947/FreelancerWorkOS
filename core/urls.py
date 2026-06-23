from django.urls import path
from . import views
urlpatterns = [
    path('', views.root_redirect, name='root'),
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),
    path('logout/confirm/', views.logout_confirm, name='logout_confirm'),
    path('dashboard/', views.dashboard, name='dashboard'),
    # Clients
    path('clients/', views.clients, name='clients'),
    path('clients/add/', views.client_add, name='client_add'),
    path('clients/<int:pk>/edit/', views.client_edit, name='client_edit'),
    path('clients/<int:pk>/delete/', views.client_delete, name='client_delete'),
    # Projects
    path('projects/', views.projects, name='projects'),
    path('projects/add/', views.project_add, name='project_add'),
    path('projects/<int:pk>/edit/', views.project_edit, name='project_edit'),
    path('projects/<int:pk>/delete/', views.project_delete, name='project_delete'),
    path('projects/<int:pk>/milestone/<int:mid>/toggle/', views.milestone_toggle, name='milestone_toggle'),
    # Tasks
    path('tasks/', views.tasks, name='tasks'),
    path('tasks/add/', views.task_add, name='task_add'),
    path('tasks/<int:pk>/toggle/', views.task_toggle, name='task_toggle'),
    path('tasks/<int:pk>/delete/', views.task_delete, name='task_delete'),
    # Time
    path('time/', views.time_tracking, name='time'),
    path('time/add/', views.time_add, name='time_add'),
    path('time/<int:pk>/delete/', views.time_delete, name='time_delete'),
    # Invoices
    path('invoices/', views.invoices, name='invoices'),
    path('invoices/add/', views.invoice_add, name='invoice_add'),
    path('invoices/<int:pk>/', views.invoice_detail, name='invoice_detail'),
    path('invoices/<int:pk>/edit/', views.invoice_edit, name='invoice_edit'),
    path('invoices/<int:pk>/delete/', views.invoice_delete, name='invoice_delete'),
    path('invoices/<int:pk>/mark-paid/', views.invoice_mark_paid, name='invoice_mark_paid'),
    # Workpad
    path('workpad/', views.workpad, name='workpad'),
    path('workpad/add/', views.workpad_add, name='workpad_add'),
    path('workpad/<int:pk>/', views.workpad_detail, name='workpad_detail'),
    path('workpad/<int:pk>/edit/', views.workpad_edit, name='workpad_edit'),
    path('workpad/<int:pk>/delete/', views.workpad_delete, name='workpad_delete'),
    path('workpad/<int:pk>/toggle-pin/', views.workpad_toggle_pin, name='workpad_toggle_pin'),
    path('workpad/<int:pk>/toggle-done/', views.workpad_toggle_done, name='workpad_toggle_done'),
    # Settings & Profile
    path('settings/', views.settings_view, name='settings'),
    path('settings/password/', views.change_password, name='change_password'),
    # APIs
    path('api/tasks/<int:pk>/toggle/', views.api_task_toggle, name='api_task_toggle'),
]
